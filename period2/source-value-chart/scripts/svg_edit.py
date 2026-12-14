#!/usr/bin/env python3
"""Apply allowlisted text/attribute edits while preserving the source SVG.

The input is never modified. Every operation addresses an existing unique ID and
is recorded with before/after values. Use figure_tools.py diff-svg afterwards.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from typing import Any

VERSION = "1.0.0"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(value: dict[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def parse_preserving_comments(path: Path) -> ET.ElementTree:
    parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
    return ET.parse(path, parser=parser)


def edit(original: Path, output: Path, operations_path: Path, report_path: Path) -> int:
    original = original.resolve()
    output = output.resolve()
    if original == output:
        raise ValueError("Refusing in-place editing; choose a separate output path")
    payload = json.loads(operations_path.read_text(encoding="utf-8"))
    operations = payload.get("operations") if isinstance(payload, dict) else payload
    if not isinstance(operations, list) or not operations:
        raise ValueError("Edit operations must be a nonempty array or an object containing operations")
    # Preserve source namespace prefixes where ElementTree permits it.
    namespaces: list[tuple[str, str]] = []
    for event, item in ET.iterparse(original, events=("start-ns",)):
        namespaces.append(item)
    for prefix, uri in namespaces:
        if not prefix.startswith("ns"):
            try:
                ET.register_namespace(prefix, uri)
            except ValueError:
                pass
    tree = parse_preserving_comments(original)
    root = tree.getroot()
    elements = [element for element in root.iter() if element.attrib.get("id")]
    ids = [element.attrib["id"] for element in elements]
    duplicates = sorted(key for key, count in Counter(ids).items() if count > 1)
    if duplicates:
        raise ValueError(f"Source contains duplicate IDs; targeted editing is unsafe: {duplicates}")
    by_id = {element.attrib["id"]: element for element in elements}
    changes: list[dict[str, Any]] = []
    for index, operation in enumerate(operations, 1):
        if not isinstance(operation, dict):
            raise ValueError(f"Operation {index} is not an object")
        element_id, action = operation.get("element_id"), operation.get("action")
        if not isinstance(element_id, str) or element_id not in by_id:
            raise ValueError(f"Operation {index} targets a missing/unknown element ID: {element_id!r}")
        element = by_id[element_id]
        record: dict[str, Any] = {"operation_index": index, "element_id": element_id, "action": action,
                                  "reason": operation.get("reason"), "evidence_locator": operation.get("evidence_locator")}
        if action == "set_text":
            if list(element):
                raise ValueError(f"Operation {index}: set_text on a parent with children could destroy tspans; target an existing leaf or use a reviewed structural edit")
            value = operation.get("value")
            if not isinstance(value, str):
                raise ValueError(f"Operation {index}: set_text requires a string value")
            before = element.text or ""
            if before == value:
                raise ValueError(f"Operation {index} is a no-op")
            element.text = value
            record.update({"before": before, "after": value})
        elif action in {"set_attr", "remove_attr"}:
            name = operation.get("name")
            if not isinstance(name, str) or not name or name in {"id", "xmlns"} or name.startswith("xmlns:"):
                raise ValueError(f"Operation {index}: invalid or protected attribute name {name!r}")
            before = element.attrib.get(name)
            if action == "set_attr":
                value = operation.get("value")
                if not isinstance(value, (str, int, float)) or isinstance(value, bool):
                    raise ValueError(f"Operation {index}: set_attr requires a scalar value")
                after = str(value)
                element.set(name, after)
            else:
                after = None
                if name in element.attrib:
                    del element.attrib[name]
            if before == after:
                raise ValueError(f"Operation {index} is a no-op")
            record.update({"attribute": name, "before": before, "after": after})
        else:
            raise ValueError(f"Operation {index}: unsupported action {action!r}")
        changes.append(record)
    output.parent.mkdir(parents=True, exist_ok=True)
    tree.write(output, encoding="utf-8", xml_declaration=True, short_empty_elements=True)
    # Reparse the actual output before reporting success.
    parse_preserving_comments(output)
    report = {"schema_version": VERSION, "success": True, "mode": "targeted-svg-edit",
              "original": {"path": str(original), "sha256": sha256(original)},
              "operations_file": {"path": str(operations_path.resolve()), "sha256": sha256(operations_path.resolve())},
              "edited": {"path": str(output), "sha256": sha256(output)},
              "original_modified": False, "allowed_ids": sorted({change["element_id"] for change in changes}),
              "changes": changes,
              "note": "XML serialization may change formatting/prefix declarations; run structural diff-svg with allowed_ids. This tool does not validate scientific correctness or rendered appearance."}
    write_json(report, report_path)
    print(json.dumps({"success": True, "output": str(output), "changes": len(changes), "report": str(report_path)}, ensure_ascii=False))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original")
    parser.add_argument("operations")
    parser.add_argument("--output", required=True)
    parser.add_argument("--report", required=True)
    args = parser.parse_args()
    try:
        return edit(Path(args.original), Path(args.output), Path(args.operations), Path(args.report))
    except Exception as exc:
        failure = {"schema_version": VERSION, "success": False, "errors": [f"{type(exc).__name__}: {exc}"], "original_modified": False}
        write_json(failure, Path(args.report))
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
