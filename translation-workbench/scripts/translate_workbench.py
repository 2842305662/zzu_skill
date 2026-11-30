#!/usr/bin/env python3
"""Translation workbench: build a verifiable, term-locked bilingual skeleton.

This tool does NOT machine-translate (it never invents a translation). It
prepares everything that makes an Agent's translation consistent and checkable:

  1. Term table: extract candidate terms (acronyms, capitalized phrases,
     repeated noun phrases) with meaning hints; translations are locked to one
     choice per term across the whole document.
  2. Semantic segmentation: split text into translatable segments at sentence
     boundaries, carry cross-page / cross-column continuation, assign stable
     segment IDs that map 1:1 to source anchors.
  3. Bilingual skeleton: every segment carries source text + source anchor +
     empty translation slot + term hits + protected tokens.
  4. Protected tokens: numbers, units, formulas, citations, figure/table refs
     that must be preserved verbatim in translation.
  5. Self-check list: negation / qualifier / number / citation points needing
     human confirmation.

The Agent fills translation slots guided by SKILL.md. Honest status:
``needs_translation`` for the skeleton, never a fabricated finished译文.
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from collections import Counter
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
REF_HEAD_RE = re.compile(r"^\s*(references?|bibliography|参考文献)\s*$", re.I)
SENT_END_RE = re.compile(r"[.!?。！？;；:：]\s*$")
# Latin sentence end needs whitespace; CJK punctuation can split without it.
SENT_SPLIT = re.compile(r"(?<=[.!?])\s+|(?<=[。！？；;：:])|\n+")

# Protected tokens that must survive translation unchanged.
PROTECT_PATTERNS = {
    "number": re.compile(r"(?<![\w])\d+(?:[.,]\d+)*(?:\s*[×xX]\s*10\^?\d+)?(?:%|％)?(?![\w])"),
    "unit": re.compile(r"\b(?:kg|mg|g|mL|ml|L|nm|µm|um|mm|cm|m|s|min|h|K|°C|kPa|MPa|Pa|W|J|eV|mol|mM|µM|nM|wt%|vol%)\b"),
    "citation": re.compile(r"(?:\[\s*\d+(?:\s*[,;]\s*\d+)*\s*\]|\(\s*[A-Z][A-Za-z-]+\s+et\s+al\.?\s*,?\s*\d{4}\s*\))"),
    "figure_table": re.compile(r"\b(?:Fig(?:ure)?\.?|Table|Tab\.?|图|表)\s*\.?\s*\d+[a-z]?(?:\([a-z]\))?", re.I),
    "equation_ref": re.compile(r"\(\s*\d+\s*\)"),
    "formula": re.compile(r"(?:=|≡|≈|≤|≥|∑|∫|±|α|β|γ|δ|θ|λ|µ|μ|σ|π|→)"),
}
ACRONYM_RE = re.compile(r"\b([A-Z]{2,10})(?=\s|[,.;:(]|$)")
CAP_PHRASE_RE = re.compile(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,4})\b")
STOP_CAPS = {"The", "This", "We", "In", "For", "However", "Then", "Our", "These", "Those", "A", "An", "It", "As", "At", "By", "On", "Of", "To", "And", "But", "Result", "Results", "Method", "Methods", "Conclusion", "Figure", "Table"}
# Two orders: "GNN (Graph Neural Networks)" and "Graph Neural Networks (GNN)".
CUE_ABBREV = re.compile(r"\b([A-Z]{2,10})\s*[（(]\s*([^)）]{2,60})\s*[)）]")
CUE_ABBREV_REV = re.compile(r"\b([A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+){1,6})\s*[（(]\s*([A-Z]{2,10})\s*[)）]")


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


def classify_role(text: str, size: float, body: float, bbox: list[float],
                  height: float, in_refs: bool) -> str:
    first = text.splitlines()[0].strip() if text else ""
    if in_refs:
        return "reference"
    if CAPTION_RE.match(first):
        return "caption"
    if len(first) <= 120 and (size >= body * 1.18 or re.match(r"^(\d+(\.\d+)*|[A-Z]\.)\s+\S", first)):
        return "heading"
    if size < body * 0.9 and bbox[1] > height * 0.75:
        return "footnote"
    return "body"


def extract_blocks(pdf_path: str) -> dict[str, Any]:
    """Structure-aware reading-order extraction (shared core)."""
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
                "font_size": round(size, 2), "_w": width, "_h": height,
            })
        pages_raw.append(items)
    page_count = doc.page_count
    doc.close()
    if not all_sizes:
        return {"fatal": "no_text_layer", "page_count": page_count}
    body_size = statistics.median(all_sizes)

    blocks: list[dict[str, Any]] = []
    dropped: list[dict[str, Any]] = []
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
            # 页面块很少时不剔除页眉页脚，避免短页/中文页误删正文。
            sparse_page = len(items) <= 3
            is_header_footer = (top or bottom) and b["font_size"] <= body_size * 1.05
            if is_header_footer and not sparse_page:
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
            if REF_HEAD_RE.match(first_line):
                in_refs = True
            blocks.append({k: v for k, v in b.items() if not k.startswith("_")})

    for i, b in enumerate(blocks, start=1):
        b["cite_id"] = f"p{b['page']:02d}-B{i:03d}"
    return {"fatal": "", "blocks": blocks, "dropped": dropped,
            "page_count": page_count, "body_font_size": body_size}


def protected_tokens(text: str) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    for kind, pat in PROTECT_PATTERNS.items():
        for m in pat.finditer(text):
            found.append({"kind": kind, "text": m.group(0)})
    # de-duplicate keeping order
    seen: set[tuple[str, str]] = set()
    out = []
    for f in found:
        key = (f["kind"], f["text"])
        if key not in seen:
            seen.add(key)
            out.append(f)
    return out


def build_glossary(blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    text_all = " ".join(b["text"] for b in blocks)
    counts: Counter[str] = Counter()
    meanings: dict[str, str] = {}
    # Explicit "ABBR (full meaning)" patterns first.
    for m in CUE_ABBREV.finditer(text_all):
        abbr, meaning = m.group(1), m.group(2).strip()
        meanings[abbr] = meaning
        counts[abbr] += 1
    # Reverse order: "Full Meaning (ABBR)" -> map abbr to the full phrase.
    for m in CUE_ABBREV_REV.finditer(text_all):
        meaning, abbr = m.group(1).strip(), m.group(2)
        if abbr not in meanings:
            meanings[abbr] = meaning
        counts[abbr] += 1
    # Acronyms.
    for m in ACRONYM_RE.finditer(text_all):
        w = m.group(1)
        if w not in STOP_CAPS and len(w) >= 2:
            counts[w] += 1
    # Capitalized multiword phrases (candidate domain terms).
    for m in CAP_PHRASE_RE.finditer(text_all):
        phrase = m.group(1)
        if not any(w in STOP_CAPS for w in phrase.split()[:1]):
            counts[phrase] += 1
    glossary: list[dict[str, Any]] = []
    for term, cnt in counts.most_common(40):
        if cnt < 2 and term not in meanings:
            continue
        glossary.append({
            "term": term,
            "occurrence": cnt,
            "meaning_hint": meanings.get(term, ""),
            "suggested_translation": "",  # Agent fills; then LOCK for whole doc.
            "locked": False,
        })
    return glossary


NEG_RE = re.compile(r"\b(no|not|never|without|however|but|although|though|unless|except|limited|only|fail(?:ed|ure)?)\b|不|未|无|然而|但是|尽管|仅|局限", re.I)


def build_segments(blocks: list[dict[str, Any]], glossary: list[dict[str, Any]]) -> list[dict[str, Any]]:
    term_names = [g["term"] for g in glossary]
    segments: list[dict[str, Any]] = []
    seg_no = 0
    for b in blocks:
        role = b.get("role", "body")
        if role in ("header", "footer", "reference"):
            continue
        sents = [s.strip() for s in SENT_SPLIT.split(b["text"]) if len(s.strip()) >= 8]
        if not sents:
            sents = [b["text"].strip()]
        # Group sentences into segments of <= ~320 chars.
        buf: list[str] = []
        for s in sents:
            buf.append(s)
            if sum(len(x) for x in buf) >= 320:
                seg_no += 1
                segments.append(_make_segment(seg_no, " ".join(buf), b, role, term_names))
                buf = []
        if buf:
            seg_no += 1
            segments.append(_make_segment(seg_no, " ".join(buf), b, role, term_names))
    # Mark cross-segment continuation inside the same source block.
    prev_block = None
    for i, seg in enumerate(segments):
        if prev_block is not None and seg["source_anchor"]["block_id"] == prev_block:
            seg["continues_from"] = segments[i - 1]["seg_id"]
        prev_block = seg["source_anchor"]["block_id"]
    return segments


def _make_segment(seg_no: int, text: str, b: dict[str, Any], role: str,
                  term_names: list[str]) -> dict[str, Any]:
    hits = sorted({t for t in term_names if re.search(r"(?<![A-Za-z])" + re.escape(t) + r"(?![A-Za-z])", text)},
                  key=len, reverse=True)
    checks: list[str] = []
    prot = protected_tokens(text)
    kinds = {p["kind"] for p in prot}
    if "number" in kinds or "unit" in kinds:
        checks.append("核对所有数字与单位逐字保留")
    if "citation" in kinds:
        checks.append("核对文献引用编号/作者年不变")
    if "figure_table" in kinds or "equation_ref" in kinds or "formula" in kinds:
        checks.append("核对图表号/公式编号/符号不变")
    if NEG_RE.search(text):
        checks.append("含否定或限定词，核对否定/让步/条件关系")
    return {
        "seg_id": f"S{seg_no:03d}",
        "role": role,
        "source": text,
        "source_anchor": {
            "cite_id": b["cite_id"], "page": b["page"],
            "bbox": b["bbox"], "block_id": b["block_id"], "column": b.get("column", "single"),
        },
        "translation": "",          # Agent fills; never pre-filled by this tool.
        "translation_status": "pending",
        "term_hits": hits,
        "protected_tokens": prot,
        "self_check": checks,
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
    status = "needs_translation"

    if fitz is None:
        info = {"fatal": "unable:PyMuPDF is not installed"}
    elif not pdf_path or not Path(pdf_path).exists():
        info = {"fatal": "pdf_not_found"}
    else:
        info = extract_blocks(pdf_path)

    fatal = info.get("fatal", "")
    glossary: list[dict[str, Any]] = []
    segments: list[dict[str, Any]] = []
    dropped: list[dict[str, Any]] = []
    changes: list[str] = []
    if fatal:
        status = "unable" if fatal.startswith("unable:") else "partial"
        uncertainty.append(fatal)
    else:
        blocks = info["blocks"]
        dropped = info["dropped"]
        glossary = build_glossary(blocks)
        segments = build_segments(blocks, glossary)
        changes.append("segmentation: sentence-boundary split with stable seg_ids")
        changes.append("term_table: candidate terms with occurrence counts; translations to be locked by Agent")
        changes.append("protection: numbers/units/formulas/citations/figure-tables marked verbatim")
        changes.append("alignment: each segment maps to cite_id+page+bbox")
        if not segments:
            status = "partial"
            uncertainty.append("no_translatable_segments")
        if any(s.get("continues_from") for s in segments):
            changes.append("cross_block_continuation_marked")

    result: dict[str, Any] = {
        "case_id": case_id,
        "input_id": case_data.get("input_id") or case_id,
        "status": status,
        "engine": {"name": "translation-workbench", "version": VERSION,
                   "pymupdf": getattr(fitz, "__version__", None) if fitz else None},
        "result": {
            "glossary": glossary,
            "segments": segments,
            "dropped": dropped,
        },
        "evidence": [
            {"seg_id": s["seg_id"], "cite_id": s["source_anchor"]["cite_id"],
             "page": s["source_anchor"]["page"], "bbox": s["source_anchor"]["bbox"]}
            for s in segments
        ],
        "uncertainty": uncertainty,
        "changes": changes,
        "note": "This is a translation SKELETON. Agent must fill translation/translation_status and lock glossary translations; do not treat empty translations as finished work.",
    }
    contract = case_data.get("output_contract")
    if isinstance(contract, dict):
        result.update(contract)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "status": status, "segments": len(segments),
        "terms": len(glossary),
        "protected_total": sum(len(s["protected_tokens"]) for s in segments),
        "out": str(out),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
