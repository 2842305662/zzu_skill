#!/usr/bin/env python3
"""Extract multi-column PDF reading order with page-level evidence."""

from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import sys
from pathlib import Path
from typing import Any

try:
    import fitz  # PyMuPDF
except ImportError:
    fitz = None


PDF_HINT = re.compile(r"([^\s\"'<>|:]+\.pdf)", re.IGNORECASE)


def load_json(path: str | None) -> dict[str, Any]:
    if not path:
        return {}
    p = Path(path)
    if not p.exists():
        return {}
    with p.open("r", encoding="utf-8") as fh:
        try:
            data = json.load(fh)
        except json.JSONDecodeError:
            return {}
    return data if isinstance(data, dict) else {}


def find_pdf_in_obj(obj: Any) -> str | None:
    if isinstance(obj, str) and obj.lower().endswith(".pdf"):
        return obj
    if isinstance(obj, dict):
        for key, value in obj.items():
            if "pdf" in key.lower() or "file" in key.lower() or "path" in key.lower():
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
        text = Path(task_path).read_text(encoding="utf-8", errors="ignore")
        match = PDF_HINT.search(text)
        if match:
            return match.group(1)
    return None


def block_sort_key(block: dict[str, Any]) -> tuple[float, float]:
    return (round(block["bbox"][1], 1), round(block["bbox"][0], 1))


def extract_blocks(pdf_path: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]], str]:
    if fitz is None:
        return [], [], "PyMuPDF is not installed"

    doc = fitz.open(pdf_path)
    if doc.is_encrypted:
        doc.close()
        return [], [], "encrypted PDF"

    all_blocks: list[dict[str, Any]] = []
    dropped: list[dict[str, Any]] = []
    font_sizes: list[float] = []

    for page_no, page in enumerate(doc, start=1):
        width, height = page.rect.width, page.rect.height
        data = page.get_text("dict")
        page_blocks: list[dict[str, Any]] = []

        for block_index, block in enumerate(data.get("blocks", [])):
            if block.get("type") != 0:
                continue
            lines = block.get("lines", [])
            text = "\n".join(
                "".join(span.get("text", "") for span in line.get("spans", []))
                for line in lines
            ).strip()
            if not text:
                continue

            bbox = [round(float(v), 2) for v in block.get("bbox", [0, 0, 0, 0])]
            spans = [span for line in lines for span in line.get("spans", [])]
            sizes = [float(span.get("size", 0)) for span in spans if span.get("size")]
            font_sizes.extend(sizes)
            median_size = statistics.median(sizes) if sizes else 10.0

            item = {
                "block_id": f"p{page_no}-b{block_index}",
                "text": text,
                "page": page_no,
                "bbox": bbox,
                "font_size": round(median_size, 2),
                "line_count": len(lines),
            }

            top_zone = bbox[1] < height * 0.08
            bottom_zone = bbox[3] > height * 0.92
            if top_zone or bottom_zone:
                item["zone"] = "header" if top_zone else "footer"
                dropped.append(item)
                continue

            page_blocks.append(item)

        if not page_blocks:
            continue

        centers = [(b["bbox"][0] + b["bbox"][2]) / 2 for b in page_blocks]
        mid = width / 2
        left = [b for b, c in zip(page_blocks, centers) if c < mid]
        right = [b for b, c in zip(page_blocks, centers) if c >= mid]

        if len(left) >= 2 and len(right) >= 2:
            for b in left:
                b["column"] = "left"
            for b in right:
                b["column"] = "right"
            ordered = sorted(left, key=block_sort_key) + sorted(right, key=block_sort_key)
        else:
            for b in page_blocks:
                b["column"] = "single"
            ordered = sorted(page_blocks, key=block_sort_key)

        all_blocks.extend(ordered)

    doc.close()
    reason = "no_text_layer" if not all_blocks else ""
    return all_blocks, dropped, reason


def build_headings(blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not blocks:
        return []
    sizes = [b.get("font_size", 10.0) for b in blocks]
    baseline = statistics.median(sizes) if sizes else 10.0
    headings: list[dict[str, Any]] = []

    for block in blocks:
        text = block["text"]
        first = text.splitlines()[0].strip() if text else ""
        is_numbered = bool(re.match(r"^(\d+(\.\d+)*|[A-Z]\.)\s+\S", first))
        is_large = block.get("font_size", 0) >= baseline * 1.18
        short_enough = len(first) <= 120
        if (is_numbered or is_large) and short_enough:
            level = 1 if re.match(r"^\d+\s+\S", first) else 2
            headings.append(
                {
                    "text": first,
                    "page": block["page"],
                    "bbox": block["bbox"],
                    "level": level,
                    "block_id": block["block_id"],
                }
            )
    return headings


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", default="/input/case.json")
    parser.add_argument("--task", default="/input/task.md")
    parser.add_argument("--pdf")
    parser.add_argument("--case-id")
    parser.add_argument("--out", default="/app/output/result.json")
    args = parser.parse_args()

    case_data = load_json(args.case)
    case_id = args.case_id or case_data.get("case_id") or case_data.get("id") or "unknown"
    pdf_path = resolve_pdf(case_data, args.task, args.pdf)

    uncertainty: list[str] = []
    changes: list[str] = []
    status = "ok"

    if not pdf_path or not Path(pdf_path).exists():
        blocks: list[dict[str, Any]] = []
        dropped: list[dict[str, Any]] = []
        uncertainty.append("pdf_not_found")
        status = "unable"
    else:
        blocks, dropped, reason = extract_blocks(pdf_path)
        if reason:
            uncertainty.append(reason)
            status = "partial"
        if any(b.get("column") != "single" for b in blocks):
            changes.append("read_order: left-column-before-right-column")
        if dropped:
            changes.append(f"dropped_header_footer_blocks: {len(dropped)}")

    result: dict[str, Any] = {
        "case_id": case_id,
        "input_id": case_data.get("input_id") or case_id,
        "status": status,
        "result": {
            "blocks": blocks,
            "headings": build_headings(blocks),
            "dropped": dropped,
        },
        "evidence": [
            {
                "block_id": b["block_id"],
                "page": b["page"],
                "bbox": b["bbox"],
                "region": b.get("column", "single"),
            }
            for b in blocks
        ],
        "uncertainty": uncertainty,
        "changes": changes,
    }

    contract = case_data.get("output_contract")
    if isinstance(contract, dict):
        for key in contract:
            if key not in result:
                result[key] = case_data.get(key)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)

    print(json.dumps({"status": status, "blocks": len(blocks), "out": str(out_path)}, ensure_ascii=False))
    return 0 if status in ("ok", "partial") else 1


if __name__ == "__main__":
    sys.exit(main())
