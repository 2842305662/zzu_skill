#!/usr/bin/env python3
"""Structure-aware PDF reading-order extraction with cite-able evidence.

Focus: multi-column reading order, full document structure, cross-page
continuation, table structure, and stable evidence IDs for every result.
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from pathlib import Path
from typing import Any

try:
    import pymupdf as fitz
except ImportError:
    try:
        import fitz  # type: ignore
    except ImportError:
        fitz = None

VERSION = "2.0.0"
PDF_HINT = re.compile(r"([^\s\"'<>|:]+\.pdf)", re.IGNORECASE)
CAPTION_RE = re.compile(r"^\s*(fig(?:ure)?\.?|table|tab\.?|图|表)\s*[:：]?\s*\d", re.I)
EQ_RE = re.compile(r"(?:=|≡|≈|≤|≥|∑|∫|α|β|γ|δ|θ|λ|μ|σ|π)")
EQ_NUM_RE = re.compile(r"\(\s*\d+\s*\)\s*$")
REF_HEAD_RE = re.compile(r"^\s*(references?|bibliography|参考文献)\s*$", re.I)
SENT_END_RE = re.compile(r"[.!?。！？;；:：]\s*$")


def load_json(path: str | None) -> dict[str, Any]:
    if not path:
        return {}
    p = Path(path)
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def find_pdf_in_obj(obj: Any) -> str | None:
    if isinstance(obj, str) and obj.lower().endswith(".pdf"):
        return obj
    if isinstance(obj, dict):
        for key, value in obj.items():
            if any(k in key.lower() for k in ("pdf", "file", "path")):
                found = find_pdf_in_obj(value)
                if found:
                    return found
        for value in obj.values():
            found = find_pdf_in_obj(value)
            if found:
                return found
    if isinstance(obj, list):
        for value in obj:
            found = find_pdf_in_obj(value)
            if found:
                return found
    return None


def resolve_pdf(case: dict[str, Any], task_path: str | None, cli_pdf: str | None) -> str | None:
    if cli_pdf:
        return cli_pdf
    found = find_pdf_in_obj(case)
    if found:
        return found
    if task_path and Path(task_path).exists():
        match = PDF_HINT.search(Path(task_path).read_text(encoding="utf-8", errors="ignore"))
        if match:
            return match.group(1)
    return None


def sort_key(block: dict[str, Any]) -> tuple[float, float]:
    return (round(block["bbox"][1], 1), round(block["bbox"][0], 1))


def detect_gutter(page_blocks: list[dict[str, Any]], width: float) -> float:
    """Detect column gutter by finding the widest empty band near page center."""
    if len(page_blocks) < 4:
        return width / 2
    # Build occupancy intervals from block x-ranges.
    intervals = sorted((b["bbox"][0], b["bbox"][2]) for b in page_blocks)
    best_gap, best_center = 0.0, width / 2
    lo, hi = width * 0.30, width * 0.70
    for i in range(len(intervals) - 1):
        left_edge = intervals[i][1]
        right_edge = intervals[i + 1][0]
        center = (left_edge + right_edge) / 2
        if lo <= center <= hi and right_edge > left_edge:
            gap = right_edge - left_edge
            if gap > best_gap:
                best_gap, best_center = gap, center
    return best_center


def heading_level(first: str) -> int:
    m = re.match(r"^(\d+(?:\.\d+)*)", first)
    if m:
        return m.group(1).count(".") + 1
    if re.match(r"^[A-Z]\.", first):
        return 1
    return 2


def classify_role(text: str, size: float, body: float, bbox: list[float],
                  height: float, in_refs: bool) -> str:
    first = text.splitlines()[0].strip() if text else ""
    if in_refs:
        return "reference"
    if CAPTION_RE.match(first):
        return "caption"
    if EQ_NUM_RE.search(first) or (EQ_RE.search(first) and len(first) < 160):
        return "equation"
    if len(first) <= 120 and (size >= body * 1.18 or re.match(r"^(\d+(\.\d+)*|[A-Z]\.)\s+\S", first)):
        return "heading"
    # Footnote: small text near page bottom but above the footer band.
    if size < body * 0.9 and bbox[1] > height * 0.75:
        return "footnote"
    return "body"


def table_markdown(rows: list[list[str]]) -> str:
    if not rows:
        return ""
    width = max(len(r) for r in rows)
    norm = [(r + [""] * width)[:width] for r in rows]
    head = norm[0]
    lines = ["| " + " | ".join(c.replace("|", "\\|").replace("\n", " ") for c in head) + " |",
             "| " + " | ".join("---" for _ in head) + " |"]
    for r in norm[1:]:
        lines.append("| " + " | ".join(c.replace("|", "\\|").replace("\n", " ") for c in r) + " |")
    return "\n".join(lines)


def extract(pdf_path: str) -> dict[str, Any]:
    doc = fitz.open(pdf_path)
    if doc.is_encrypted:
        doc.close()
        return {"fatal": "unable:encrypted PDF"}

    pages_raw: list[list[dict[str, Any]]] = []
    all_sizes: list[float] = []
    for page_no, page in enumerate(doc, start=1):
        width, height = page.rect.width, page.rect.height
        items: list[dict[str, Any]] = []
        for idx, block in enumerate(page.get_text("dict").get("blocks", [])):
            if block.get("type") != 0:
                continue
            lines = block.get("lines", [])
            text = "\n".join(
                "".join(span.get("text", "") for span in line.get("spans", []))
                for line in lines
            ).strip()
            if not text:
                continue
            spans = [s for ln in lines for s in ln.get("spans", [])]
            sizes = [float(s.get("size", 0)) for s in spans if s.get("size")]
            size = statistics.median(sizes) if sizes else 10.0
            all_sizes.append(size)
            items.append({
                "block_id": f"p{page_no}-b{idx}",
                "text": text,
                "page": page_no,
                "bbox": [round(float(v), 2) for v in block.get("bbox", [0, 0, 0, 0])],
                "font_size": round(size, 2),
                "line_count": len(lines),
                "_w": width,
                "_h": height,
            })
        pages_raw.append(items)

    # Tables via PyMuPDF (version-tolerant).
    tables: list[dict[str, Any]] = []
    for page_no, page in enumerate(doc, start=1):
        try:
            found = page.find_tables()
            for i, tab in enumerate(found.tables):
                rows = tab.extract() or []
                tables.append({
                    "table_id": f"p{page_no}-t{i+1}",
                    "page": page_no,
                    "bbox": [round(float(v), 2) for v in tab.bbox],
                    "rows": len(rows),
                    "cols": max((len(r) for r in rows), default=0),
                    "markdown": table_markdown(rows),
                })
        except Exception:
            pass
    page_count = doc.page_count
    doc.close()

    if not all_sizes:
        return {"fatal": "no_text_layer", "page_count": page_count}
    body_size = statistics.median(all_sizes)

    blocks: list[dict[str, Any]] = []
    dropped: list[dict[str, Any]] = []
    section_marks: list[dict[str, Any]] = []
    in_refs = False

    for items in pages_raw:
        if not items:
            continue
        # 参考文献区按页重置：跨页后遇到新章节标题即退出参考区，
        # 避免把后续正文、表格全部误标为 reference。
        in_refs = False
        width, height = items[0]["_w"], items[0]["_h"]
        gutter = detect_gutter(items, width)
        kept: list[dict[str, Any]] = []
        spanning: list[dict[str, Any]] = []

        for b in items:
            box = b["bbox"]
            top = box[1] < height * 0.08
            bottom = box[3] > height * 0.92
            if (top or bottom) and b["font_size"] <= body_size * 1.05:
                item = {k: v for k, v in b.items() if not k.startswith("_")}
                item["zone"] = "header" if top else "footer"
                dropped.append(item)
                continue
            if (box[2] - box[0]) > width * 0.6:
                spanning.append(b)
                continue
            kept.append(b)

        centers = [(b["bbox"][0] + b["bbox"][2]) / 2 for b in kept]
        left = [b for b, c in zip(kept, centers) if c < gutter]
        right = [b for b, c in zip(kept, centers) if c >= gutter]
        two_col = len(left) >= 2 and len(right) >= 2
        for b in left:
            b["column"] = "left" if two_col else "single"
        for b in right:
            b["column"] = "right" if two_col else "single"
        ordered = sorted(left, key=sort_key) + sorted(right, key=sort_key) if two_col else sorted(kept, key=sort_key)

        for b in spanning:
            b["column"] = "spanning"
            pos = len(ordered)
            for i, ob in enumerate(ordered):
                if ob["bbox"][1] > b["bbox"][1]:
                    pos = i
                    break
            ordered.insert(pos, b)

        for b in ordered:
            first_line = b["text"].splitlines()[0].strip() if b["text"] else ""
            # 先识别章节标题；一级编号标题意味着离开参考文献区。
            is_heading = len(first_line) <= 120 and (
                b["font_size"] >= body_size * 1.18 or re.match(r"^(\d+(\.\d+)*|[A-Z]\.)\s+\S", first_line)
            )
            if is_heading and not REF_HEAD_RE.match(first_line):
                in_refs = False
            role = classify_role(b["text"], b["font_size"], body_size, b["bbox"], height, in_refs)
            b["role"] = role
            if role == "heading":
                b["level"] = heading_level(first_line)
                section_marks.append({"page": b["page"], "text": first_line,
                                      "level": b["level"], "block_id": b["block_id"]})
            if REF_HEAD_RE.match(first_line):
                in_refs = True
            blocks.append({k: v for k, v in b.items() if not k.startswith("_")})

    # Stable cite IDs in reading order.
    for i, b in enumerate(blocks, start=1):
        b["cite_id"] = f"p{b['page']:02d}-B{i:03d}"
        # 标记落在表格框内的文本块，避免与结构化表格重复计入正文。
        for t in tables:
            if t["page"] == b["page"]:
                x0, y0, x1, y1 = t["bbox"]
                bx0, by0, bx1, by1 = b["bbox"]
                if bx0 >= x0 - 10 and bx1 <= x1 + 10 and by0 >= y0 - 10 and by1 <= y1 + 10:
                    b["role"] = "table_cell"
                    b["table_id"] = t["table_id"]
                    break

    # Cross-page continuation heuristic.
    by_page: dict[int, list[dict[str, Any]]] = {}
    for b in blocks:
        by_page.setdefault(b["page"], []).append(b)
    pages = sorted(by_page)
    for prev_p, curr_p in zip(pages, pages[1:]):
        prev_body = [b for b in by_page[prev_p] if b["role"] == "body"]
        curr_body = [b for b in by_page[curr_p] if b["role"] == "body"]
        if not prev_body or not curr_body:
            continue
        a, c = prev_body[-1], curr_body[0]
        ax = (a["bbox"][0] + a["bbox"][2]) / 2
        cx = (c["bbox"][0] + c["bbox"][2]) / 2
        if abs(ax - cx) < 60 and not SENT_END_RE.search(a["text"]):
            c["continued_from"] = a["cite_id"]

    # Document front matter.
    doc_info: dict[str, Any] = {"page_count": page_count, "title": None,
                                "authors": [], "abstract": None, "language_hint": "unknown"}
    if blocks:
        first_page = [b for b in blocks if b["page"] == 1]
        if first_page:
            largest = max(first_page, key=lambda b: b["font_size"])
            if largest["font_size"] >= body_size * 1.4:
                doc_info["title"] = largest["text"].splitlines()[0].strip()
        for b in first_page:
            if re.search(r"[@]| university| institute| college|大学|学院", b["text"], re.I) and len(b["text"]) < 300:
                doc_info["authors"].append(b["text"][:200])
            if re.match(r"^\s*(abstract|摘要)\b", b["text"], re.I):
                doc_info["abstract"] = b["text"]
        chinese = sum(1 for b in blocks[:40] if re.search(r"[\u4e00-\u9fff]", b["text"]))
        doc_info["language_hint"] = "zh" if chinese > 10 else "en"

    sections: list[dict[str, Any]] = []
    for i, mark in enumerate(section_marks):
        end = section_marks[i + 1]["block_id"] if i + 1 < len(section_marks) else (blocks[-1]["cite_id"] if blocks else None)
        sections.append({**mark, "end_cite": end})

    figures = [{"cite_id": b["cite_id"], "caption": b["text"], "page": b["page"], "bbox": b["bbox"]}
               for b in blocks if b["role"] == "caption" and re.match(r"\s*(fig|图)", b["text"], re.I)]
    equations = [{"cite_id": b["cite_id"], "text": b["text"], "page": b["page"], "bbox": b["bbox"]}
                 for b in blocks if b["role"] == "equation"]
    references = [{"cite_id": b["cite_id"], "text": b["text"], "page": b["page"]}
                  for b in blocks if b["role"] == "reference"]
    footnotes = [{"cite_id": b["cite_id"], "text": b["text"], "page": b["page"]}
                 for b in blocks if b["role"] == "footnote"]

    changes = ["read_order: detected-gutter column sort"]
    if any(b["column"] == "spanning" for b in blocks):
        changes.append("spanning_blocks_placed_by_vertical_position")
    if any("continued_from" in b for b in blocks):
        changes.append("cross_page_paragraph_continuation_marked")
    if dropped:
        changes.append(f"dropped_header_footer_blocks: {len(dropped)}")
    if tables:
        changes.append(f"tables_reconstructed: {len(tables)}")

    return {
        "fatal": "",
        "body_font_size": round(body_size, 2),
        "page_count": page_count,
        "blocks": blocks,
        "dropped": dropped,
        "sections": sections,
        "figures": figures,
        "tables": tables,
        "equations": equations,
        "references": references,
        "footnotes": footnotes,
        "document": doc_info,
        "changes": changes,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", default="/input/case.json")
    ap.add_argument("--task", default="/input/task.md")
    ap.add_argument("--pdf")
    ap.add_argument("--case-id")
    ap.add_argument("--out", default="/app/output/result.json")
    args = ap.parse_args()

    case_data = load_json(args.case)
    case_id = args.case_id or case_data.get("case_id") or case_data.get("id") or "unknown"
    pdf_path = resolve_pdf(case_data, args.task, args.pdf)
    uncertainty: list[str] = []
    status = "ok"

    if fitz is None:
        info = {"fatal": "unable:PyMuPDF is not installed"}
    elif not pdf_path or not Path(pdf_path).exists():
        info = {"fatal": "pdf_not_found"}
    else:
        info = extract(pdf_path)

    fatal = info.get("fatal", "")
    if fatal:
        status = "unable" if fatal.startswith("unable:") else "partial"
        uncertainty.append(fatal)
        blocks, dropped, sections = [], [], []
        tables, figures, equations, references, footnotes = [], [], [], [], []
        document = {"page_count": info.get("page_count", 0)}
        changes: list[str] = []
        body_size = 0
    else:
        blocks = info["blocks"]
        dropped = info["dropped"]
        sections = info["sections"]
        tables = info["tables"]
        figures = info["figures"]
        equations = info["equations"]
        references = info["references"]
        footnotes = info["footnotes"]
        document = info["document"]
        changes = info["changes"]
        body_size = info["body_font_size"]
        if not blocks:
            status = "partial"
            uncertainty.append("no_text_blocks_extracted")

    result: dict[str, Any] = {
        "case_id": case_id,
        "input_id": case_data.get("input_id") or case_id,
        "status": status,
        "engine": {"name": "pdf-readorder-evidence", "version": VERSION,
                   "pymupdf": getattr(fitz, "__version__", None) if fitz else None},
        "document": document,
        "result": {
            "blocks": blocks,
            "sections": sections,
            "headings": sections,  # 兼容别名
            "figures": figures,
            "tables": tables,
            "equations": equations,
            "references": references,
            "footnotes": footnotes,
            "dropped": dropped,
        },
        "evidence": [{"cite_id": b["cite_id"], "page": b["page"], "bbox": b["bbox"],
                      "region": b.get("column", "single"), "role": b.get("role", "unknown")}
                     for b in blocks],
        "body_font_size": body_size,
        "uncertainty": uncertainty,
        "changes": changes,
    }
    contract = case_data.get("output_contract")
    if isinstance(contract, dict):
        result.update(contract)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"status": status, "blocks": len(blocks), "tables": len(tables),
                      "sections": len(sections), "out": str(out)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
