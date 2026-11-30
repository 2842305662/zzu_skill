#!/usr/bin/env python3
"""Structure-aligned, evidence-linked reading notes from a research PDF.

Turns a real paper into reusable structured notes: a paper card with unified
fields, section-by-section summaries that follow the paper's own structure,
a searchable knowledge-point list, and an anchor for every note back to the
exact page/block (cite_id). Nothing is invented: fields not found in the text
are explicitly marked ``not_reported`` with the reason.

This script reuses the structure-aware extraction (column reading order,
section tree, tables, figures, references) from the pdf-readorder-evidence
engine, then adds the note layer on top.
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

VERSION = "1.0.0"
PDF_HINT = re.compile(r"([^\s\"'<>|:]+\.pdf)", re.IGNORECASE)
CAPTION_RE = re.compile(r"^\s*(fig(?:ure)?\.?|table|tab\.?|图|表)\s*[:：]?\s*\d", re.I)
EQ_RE = re.compile(r"(?:=|≡|≈|≤|≥|∑|∫|α|β|γ|δ|θ|λ|μ|σ|π)")
EQ_NUM_RE = re.compile(r"\(\s*\d+\s*\)\s*$")
REF_HEAD_RE = re.compile(r"^\s*(references?|bibliography|参考文献)\s*$", re.I)
SENT_END_RE = re.compile(r"[.!?。！？;；:：]\s*$")

# Field-defining cues. Chinese and English; deliberately conservative.
CUE = {
    "research_question": re.compile(
        r"(research question|aim(s|ed)? to|objective|purpose|we (propose|present|investigate|study|develop)|"
        r"this (paper|study) (proposes|presents|investigates|aims)|研究问题|本文(提出|研究|旨在)|目的)", re.I),
    "data": re.compile(
        r"(dataset|data set|sample|participants|cohort|corpus|we (collected|used) .{0,40}data|"
        r"数据集|样本|受试|语料|采集|数据来源)", re.I),
    "method": re.compile(
        r"(method|approach|algorithm|framework|pipeline|we (use|apply|adopt|train)|"
        r"方法|算法|框架|流程|采用|模型)", re.I),
    "findings": re.compile(
        r"(result|we find|we show|achiev|outperform|accuracy|improvement|significant|"
        r"结果|发现|表明|准确|提升|显著|优于)", re.I),
    "limitation": re.compile(
        r"(limitation|however|remains|future work|caveat|not (address|consider)|"
        r"局限|不足|然而|尚未|未来工作|有待)", re.I),
    "conclusion": re.compile(
        r"(conclusion|in conclusion|we conclude|overall|总结|结论|综上)", re.I),
}
NUM_RE = re.compile(r"\d+(?:\.\d+)?\s*%|\b\d+(?:\.\d+)?\b")
ABBREV_RE = re.compile(r"\b([A-Z]{2,8})\s*[（(]\s*([^)）]{2,60})\s*[)）]")
SENT_SPLIT = re.compile(r"(?<=[.!?。！？])\s+|\n+")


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
    if len(page_blocks) < 4:
        return width / 2
    intervals = sorted((b["bbox"][0], b["bbox"][2]) for b in page_blocks)
    best_gap, best_center = 0.0, width / 2
    lo, hi = width * 0.30, width * 0.70
    for i in range(len(intervals) - 1):
        left_edge, right_edge = intervals[i][1], intervals[i + 1][0]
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
    if size < body * 0.9 and bbox[1] > height * 0.75:
        return "footnote"
    return "body"


def table_markdown(rows: list[list[str]]) -> str:
    if not rows:
        return ""
    width = max(len(r) for r in rows)
    norm = [(r + [""] * width)[:width] for r in rows]
    lines = ["| " + " | ".join(c.replace("|", "\\|").replace("\n", " ") for c in norm[0]) + " |",
             "| " + " | ".join("---" for _ in norm[0]) + " |"]
    for r in norm[1:]:
        lines.append("| " + " | ".join(c.replace("|", "\\|").replace("\n", " ") for c in r) + " |")
    return "\n".join(lines)


def extract_structure(pdf_path: str) -> dict[str, Any]:
    """Same structure-aware core as the evidence engine."""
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
                "block_id": f"p{page_no}-b{idx}", "text": text, "page": page_no,
                "bbox": [round(float(v), 2) for v in block.get("bbox", [0, 0, 0, 0])],
                "font_size": round(size, 2), "line_count": len(lines),
                "_w": width, "_h": height,
            })
        pages_raw.append(items)

    tables: list[dict[str, Any]] = []
    for page_no, page in enumerate(doc, start=1):
        try:
            for i, tab in enumerate(page.find_tables().tables):
                rows = tab.extract() or []
                tables.append({
                    "table_id": f"p{page_no}-t{i+1}", "page": page_no,
                    "bbox": [round(float(v), 2) for v in tab.bbox],
                    "rows": len(rows), "cols": max((len(r) for r in rows), default=0),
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
        in_refs = False
        width, height = items[0]["_w"], items[0]["_h"]
        gutter = detect_gutter(items, width)
        kept: list[dict[str, Any]] = []
        spanning: list[dict[str, Any]] = []
        for b in items:
            box = b["bbox"]
            top, bottom = box[1] < height * 0.08, box[3] > height * 0.92
            if (top or bottom) and b["font_size"] <= body_size * 1.05:
                item = {k: v for k, v in b.items() if not k.startswith("_")}
                item["zone"] = "header" if top else "footer"
                dropped.append(item)
                continue
            (spanning if (box[2] - box[0]) > width * 0.6 else kept).append(b)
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
            is_heading = len(first_line) <= 120 and (
                b["font_size"] >= body_size * 1.18 or re.match(r"^(\d+(\.\d+)*|[A-Z]\.)\s+\S", first_line))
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

    for i, b in enumerate(blocks, start=1):
        b["cite_id"] = f"p{b['page']:02d}-B{i:03d}"
        for t in tables:
            if t["page"] == b["page"]:
                x0, y0, x1, y1 = t["bbox"]
                bx0, by0, bx1, by1 = b["bbox"]
                if bx0 >= x0 - 10 and bx1 <= x1 + 10 and by0 >= y0 - 10 and by1 <= y1 + 10:
                    b["role"] = "table_cell"
                    b["table_id"] = t["table_id"]
                    break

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

    return {"fatal": "", "body_font_size": round(body_size, 2), "page_count": page_count,
            "blocks": blocks, "dropped": dropped, "section_marks": section_marks,
            "tables": tables, "document": doc_info}


def anchor(block: dict[str, Any], quote: str = "") -> dict[str, Any]:
    a = {"cite_id": block["cite_id"], "page": block["page"],
         "bbox": block["bbox"], "role": block.get("role", "body")}
    if quote:
        a["quote"] = quote[:300]
    return a


def sentences(text: str) -> list[str]:
    return [s.strip() for s in SENT_SPLIT.split(text) if len(s.strip()) >= 12]


def build_paper_card(info: dict[str, Any]) -> dict[str, Any]:
    """Unified fields with evidence; unmatched fields explicitly not_reported."""
    blocks = info["blocks"]
    document = info["document"]
    body = [b for b in blocks if b.get("role") == "body"]
    # Search pool: abstract first, then body, capped to keep anchors meaningful.
    pool = [b for b in blocks if b.get("role") in ("body", "heading")]
    field_defs = {
        "research_question": "研究问题 / 论文目标",
        "data": "数据 / 样本 / 语料",
        "method": "方法 / 模型 / 算法",
        "findings": "主要发现 / 结果",
        "limitation": "局限 / 前提条件",
        "conclusion": "结论",
    }
    card: dict[str, Any] = {}
    for key, label in field_defs.items():
        hits: list[dict[str, Any]] = []
        for b in pool:
            for s in sentences(b["text"]):
                if CUE[key].search(s):
                    # Prefer sentences carrying a number for findings/data.
                    score = (1 if NUM_RE.search(s) else 0) + (1 if key in ("findings", "data") and NUM_RE.search(s) else 0)
                    hits.append({"sentence": s[:400], "score": score, "block": b})
                    break
        hits.sort(key=lambda h: (-h["score"], h["block"]["page"]))
        chosen = hits[:3] if hits else []
        if chosen:
            card[key] = {
                "label": label,
                "value": " ".join(h["sentence"] for h in chosen),
                "anchors": [anchor(h["block"], h["sentence"]) for h in chosen],
                "status": "found",
            }
        else:
            card[key] = {
                "label": label, "value": None, "anchors": [],
                "status": "not_reported",
                "reason": "no_sentence_matching_field_cues_in_extracted_text",
            }
    # Hard facts that come straight from structure, not heuristics.
    card["bibliography"] = {
        "label": "参考文献条目数",
        "value": sum(1 for b in blocks if b.get("role") == "reference"),
        "status": "found" if any(b.get("role") == "reference" for b in blocks) else "not_reported",
        "anchors": [anchor(b) for b in blocks if b.get("role") == "reference"][:3],
    }
    return card


def build_section_notes(info: dict[str, Any]) -> list[dict[str, Any]]:
    """Section-by-section notes following the paper's OWN section tree."""
    blocks = info["blocks"]
    marks = info["section_marks"]
    if not marks:
        # Fall back to one pseudo-section over all body text.
        body = [b for b in blocks if b.get("role") == "body"]
        if not body:
            return []
        text = " ".join(b["text"] for b in body)
        return [{"section": "(no explicit sections)", "level": 0,
                 "summary": sentences(text)[0] if sentences(text) else text[:300],
                 "anchors": [anchor(body[0])], "status": "partial"}]

    mark_ids = [m["block_id"] for m in marks]
    id_to_pos = {b["block_id"]: i for i, b in enumerate(blocks)}
    notes: list[dict[str, Any]] = []
    for i, m in enumerate(marks):
        start = id_to_pos.get(m["block_id"], 0)
        end = id_to_pos.get(mark_ids[i + 1], len(blocks)) if i + 1 < len(marks) else len(blocks)
        seg = [b for b in blocks[start:end] if b.get("role") in ("body", "table_cell")]
        text = " ".join(b["text"] for b in seg)
        sents = sentences(text)
        # Objective / method / result / conclusion cues within this section.
        picks: list[str] = []
        for cue_key in ("method", "findings", "conclusion", "limitation"):
            for s in sents:
                if CUE[cue_key].search(s) and s not in picks:
                    picks.append(s)
                    break
        if not picks:
            picks = sents[:2]
        summary = " ".join(picks)[:800] if picks else None
        heading_block = next((b for b in blocks if b["block_id"] == m["block_id"]), None)
        self_anchor = anchor(heading_block) if heading_block else {
            "cite_id": None, "page": m["page"], "bbox": [], "role": "heading",
        }
        anchors = [anchor(b) for b in seg[:3]] or [self_anchor]
        notes.append({
            "section": m["text"], "level": m["level"], "page": m["page"],
            "summary": summary,
            "anchor": self_anchor,
            "evidence_anchors": anchors,
            "status": "found" if picks else "not_reported",
        })
    return notes


def build_knowledge_points(info: dict[str, Any]) -> list[dict[str, Any]]:
    """Searchable, de-duplicated knowledge points with term normalization."""
    blocks = info["blocks"]
    tables = info.get("tables", [])
    points: list[dict[str, Any]] = []
    seen_terms: set[str] = set()

    def add(term: str, kind: str, blk: dict[str, Any], detail: str = "") -> None:
        norm = re.sub(r"\s+", " ", term).strip().lower()
        if not norm or norm in seen_terms:
            return
        seen_terms.add(norm)
        points.append({
            "term": term.strip()[:120], "kind": kind,
            "detail": detail[:300],
            "anchor": anchor(blk, detail or term),
        })

    for b in blocks:
        text = b["text"]
        if b.get("role") == "heading":
            add(text.splitlines()[0], "section", b)
        if b.get("role") == "caption":
            add(text.splitlines()[0], "figure_or_table_caption", b)
        if b.get("role") == "equation":
            add(text.splitlines()[0], "equation", b)
        for m in ABBREV_RE.finditer(text):
            add(f"{m.group(1)} = {m.group(2)}", "abbreviation", b, m.group(0))
    for t in tables:
        head = t.get("markdown", "").splitlines()[0] if t.get("markdown") else t["table_id"]
        points.append({
            "term": head[:120], "kind": "table",
            "detail": f"{t['rows']} rows x {t['cols']} cols, {t['table_id']}",
            "anchor": {"table_id": t["table_id"], "page": t["page"], "bbox": t["bbox"]},
        })
    return points


def build_notes(info: dict[str, Any]) -> dict[str, Any]:
    return {
        "paper_card": build_paper_card(info),
        "section_notes": build_section_notes(info),
        "knowledge_points": build_knowledge_points(info),
        "document": info["document"],
        "tables": info.get("tables", []),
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
        info = extract_structure(pdf_path)

    fatal = info.get("fatal", "")
    notes: dict[str, Any] = {
        "paper_card": {}, "section_notes": [], "knowledge_points": [],
        "document": {}, "tables": [],
    }
    evidence: list[dict[str, Any]] = []
    changes: list[str] = []
    if fatal:
        status = "unable" if fatal.startswith("unable:") else "partial"
        uncertainty.append(fatal)
    else:
        notes = build_notes(info)
        evidence = [anchor(b) for b in info["blocks"]]
        changes.append("section_alignment: followed_paper_own_section_tree")
        changes.append("anchors: every_note_links_to_cite_id_page_bbox")
        changes.append("field_extraction: cue_based_never_invented")
        if info.get("dropped"):
            changes.append(f"dropped_header_footer: {len(info['dropped'])}")
        if not notes["section_notes"]:
            status = "partial"
            uncertainty.append("no_section_tree_found")
        not_reported = [k for k, v in notes["paper_card"].items()
                        if isinstance(v, dict) and v.get("status") == "not_reported"]
        if not_reported:
            uncertainty.append("fields_not_reported: " + ",".join(not_reported))

    result: dict[str, Any] = {
        "case_id": case_id,
        "input_id": case_data.get("input_id") or case_id,
        "status": status,
        "engine": {"name": "paper-notes-evidence", "version": VERSION,
                   "pymupdf": getattr(fitz, "__version__", None) if fitz else None},
        "result": notes,
        "evidence": evidence,
        "uncertainty": uncertainty,
        "changes": changes,
    }
    contract = case_data.get("output_contract")
    if isinstance(contract, dict):
        result.update(contract)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "status": status,
        "card_fields": sum(1 for v in notes["paper_card"].values()
                           if isinstance(v, dict) and v.get("status") == "found"),
        "section_notes": len(notes["section_notes"]),
        "knowledge_points": len(notes["knowledge_points"]),
        "out": str(out),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
