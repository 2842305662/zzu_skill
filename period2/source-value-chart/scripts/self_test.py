#!/usr/bin/env python3
"""Synthetic end-to-end tests; never reads or writes formal evaluation cases."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CHART = ROOT / "scripts" / "chart_svg.py"
TOOLS = ROOT / "scripts" / "figure_tools.py"
EDITOR = ROOT / "scripts" / "svg_edit.py"
RELATION = ROOT / "scripts" / "relationship_svg.py"
EXAMPLE = ROOT / "examples" / "synthetic"
RESULTS: list[dict[str, Any]] = []


def record(name: str, passed: bool, detail: str = "") -> None:
    RESULTS.append({"test": name, "passed": bool(passed), "detail": detail})
    print(f"{'PASS' if passed else 'FAIL'}: {name}" + (f" — {detail}" if detail else ""))


def run(script: Path, arguments: list[str], timeout: int = 60) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, "-B", str(script), *arguments], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout, check=False)


def expect(name: str, completed: subprocess.CompletedProcess[str], code: int = 0) -> subprocess.CompletedProcess[str]:
    record(name, completed.returncode == code, f"exit={completed.returncode}, expected={code}; {completed.stderr.strip()[-300:]}")
    return completed


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def chart_args(root: Path, data: Path | None = None) -> list[str]:
    return ["--spec", str(EXAMPLE / "chart_spec.json"), "--data", str(data or EXAMPLE / "source_data.csv"),
            "--style", str(EXAMPLE / "style.json")]


def render(root: Path, data: Path | None = None, stem: str = "figure") -> subprocess.CompletedProcess[str]:
    return run(CHART, ["render", *chart_args(root, data), "--output", str(root / f"{stem}.svg"),
                       "--mapping", str(root / f"{stem}_mapping.json"), "--style-output", str(root / f"{stem}_style.json")])


def audit(root: Path, data: Path | None = None, stem: str = "figure", report: str = "chart_validation.json") -> subprocess.CompletedProcess[str]:
    return run(CHART, ["audit", *chart_args(root, data), "--svg", str(root / f"{stem}.svg"),
                       "--mapping", str(root / f"{stem}_mapping.json"), "--report", str(root / report)])


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="source-value-chart-selftest-") as temporary:
        root = Path(temporary)
        completed = expect("synthetic grouped bar renders", render(root))
        if completed.returncode != 0:
            print(json.dumps({"success": False, "passed": 0, "total": 1}))
            return 1
        expect("exact redraw and bidirectional mapping audit", audit(root))
        mapping = json.loads((root / "figure_mapping.json").read_text(encoding="utf-8"))
        svg_path = root / "figure.svg"
        tree = ET.parse(svg_path)
        svg_root = tree.getroot()
        ns = {"s": "http://www.w3.org/2000/svg"}
        forward = mapping["forward_mappings"]
        reverse = mapping["reverse_mappings"]
        record("four real rows map to four unique marks", len(forward) == 4 and len({item["svg"]["mark_id"] for item in forward}) == 4)
        record("source fields, CSV lines and original rows retained",
               forward[0]["source"]["fields"]["y"] == {"column": "response", "raw": "1.2"} and
               forward[0]["source"]["csv_line_start"] == 2 and forward[0]["source"]["original_row"] == "7" and
               mapping["source_row_index"]["original-row:7"] == ["map-0001"])
        record("SVG-to-source reverse lookup closes the loop",
               reverse["mark-0001"] == "map-0001" and reverse["error-0001"] == "map-0001" and reverse["value-0001"] == "map-0001")
        domain_lo, domain_hi = mapping["axes"]["y"]["domain"]
        box = mapping["axes"]["plot_box"]
        expected_height = (1.2 - 0) / (domain_hi - domain_lo) * (box["bottom"] - box["top"])
        mark1 = svg_root.find(".//s:rect[@id='mark-0001']", ns)
        record("bar height independently matches source value and linear axis",
               mark1 is not None and math.isclose(float(mark1.attrib["height"]), expected_height, abs_tol=1e-9))
        error1 = svg_root.find(".//s:g[@id='error-0001']/s:line", ns)
        expected_low = box["bottom"] - (1.1 - domain_lo) / (domain_hi - domain_lo) * (box["bottom"] - box["top"])
        record("error-bar endpoint independently matches y-SD",
               error1 is not None and math.isclose(float(error1.attrib["y1"]), expected_low, abs_tol=1e-9))
        record("axis unit, error meaning and sample sizes visible",
               "Response (a.u.)" in svg_path.read_text(encoding="utf-8") and "Error bars: SD" in svg_path.read_text(encoding="utf-8") and "n=6" in svg_path.read_text(encoding="utf-8"))
        texts = svg_root.findall(".//s:text", ns)
        record("SVG retains editable text and layers, not a raster", len(texts) >= 10 and not svg_root.findall(".//s:image", ns) and len(svg_root.findall(".//s:g", ns)) >= 7)
        series = mapping["series"]
        record("legend and mark series share exact colors and labels",
               series[0]["label"] == "Set A" and series[0]["color"] == "#0072B2" and series[0]["mark_ids"] == ["mark-0001", "mark-0003"] and
               series[1]["color"] == "#D55E00" and mapping["legend_check"]["pass"] is True)

        changed_data = root / "changed.csv"
        changed_data.write_text((EXAMPLE / "source_data.csv").read_text(encoding="utf-8").replace("Baseline,Set A,1.2", "Baseline,Set A,1.5"), encoding="utf-8")
        expect("disposable one-value change redraws", render(root, changed_data, "changed"))
        changed_svg = (root / "changed.svg").read_text(encoding="utf-8")
        changed_mark = ET.fromstring(changed_svg).find(".//s:rect[@id='mark-0001']", ns)
        record("one-value change propagates to bar geometry", changed_mark is not None and float(changed_mark.attrib["height"]) > expected_height)
        expect("changed data redraw audit passes", audit(root, changed_data, "changed", "changed_validation.json"))
        expect("stale original SVG rejected against changed data", audit(root, changed_data, "figure", "stale_validation.json"), 2)

        tampered = root / "tampered.svg"
        original_text = svg_path.read_text(encoding="utf-8")
        old = '<g id="legend-series-0" data-series="Set A"><rect x="125" y="614" width="20" height="14" fill="#0072B2"'
        tampered.write_text(original_text.replace(old, old.replace("#0072B2", "#000000")), encoding="utf-8")
        shutil.copy2(root / "figure_mapping.json", root / "tampered_mapping.json")
        expect("legend/series tampering rejected", audit(root, stem="tampered", report="tampered_validation.json"), 2)

        missing_data = root / "missing.csv"
        missing_data.write_text((EXAMPLE / "source_data.csv").read_text(encoding="utf-8").replace(",sd,n,source_row", ",n,source_row").replace(",0.1,6,7", ",6,7").replace(",0.2,6,8", ",6,8").replace(",0.3,5,9", ",5,9").replace(",0.2,5,10", ",5,10"), encoding="utf-8")
        expect("missing error column fails explicitly", render(root, missing_data, "missing"), 2)
        missing_report = json.loads((root / "missing_mapping.json").read_text(encoding="utf-8"))
        record("failed render leaves honest mapping failure", missing_report.get("success") is False and missing_report.get("errors"))

        # Numeric x, line geometry, asymmetric errors and no-series legend.
        numeric_csv = root / "numeric.csv"
        numeric_csv.write_text("time,signal,low,high\n0,1.0,0.1,0.2\n2,2.0,0.2,0.1\n4,1.5,0.1,0.1\n", encoding="utf-8")
        numeric_spec = {"case_id": "synthetic-line", "chart_type": "line", "title": "Synthetic time course",
                        "data": {"x_column": "time", "y_column": "signal", "error_low_column": "low", "error_high_column": "high"},
                        "x_axis": {"label": "Time", "unit": "min", "type": "number"}, "y_axis": {"label": "Signal", "unit": "a.u."},
                        "series_label": "Observed", "error": {"kind": "95% CI", "description": "synthetic supplied interval"}, "show_values": False}
        numeric_json = root / "numeric.json"
        numeric_json.write_text(json.dumps(numeric_spec), encoding="utf-8")
        numeric_render = run(CHART, ["render", "--spec", str(numeric_json), "--data", str(numeric_csv), "--output", str(root / "numeric.svg"), "--mapping", str(root / "numeric_mapping.json")])
        expect("numeric x line with asymmetric errors renders", numeric_render)
        numeric_audit = run(CHART, ["audit", "--spec", str(numeric_json), "--data", str(numeric_csv), "--svg", str(root / "numeric.svg"), "--mapping", str(root / "numeric_mapping.json"), "--report", str(root / "numeric_audit.json")])
        expect("numeric line audit passes", numeric_audit)

        # Source-preserving edit: the input remains byte-identical and only allowlisted IDs differ.
        original_hash = sha(svg_path)
        operations = root / "operations.json"
        operations.write_text(json.dumps({"operations": [
            {"element_id": "chart-title", "action": "set_text", "value": "Synthetic response — edited", "reason": "requested title edit", "evidence_locator": "synthetic request"},
            {"element_id": "mark-0001", "action": "set_attr", "name": "fill", "value": "#009E73", "reason": "requested highlight"}
        ]}), encoding="utf-8")
        edit = run(EDITOR, [str(svg_path), str(operations), "--output", str(root / "edited.svg"), "--report", str(root / "changes.json")])
        expect("allowlisted source-preserving SVG edit", edit)
        record("original editable source unchanged", sha(svg_path) == original_hash)
        diff = run(TOOLS, ["diff-svg", str(svg_path), str(root / "edited.svg"), "--allow-id", "chart-title", "--allow-id", "mark-0001", "--json", str(root / "preservation_diff.json")])
        expect("only requested SVG IDs changed", diff)
        bad_diff = run(TOOLS, ["diff-svg", str(svg_path), str(root / "edited.svg"), "--allow-id", "chart-title", "--json", str(root / "bad_diff.json")])
        expect("unallowlisted mark edit rejected", bad_diff, 2)
        bad_operations = root / "bad_operations.json"
        bad_operations.write_text(json.dumps([{"element_id": "absent", "action": "set_text", "value": "bad"}]), encoding="utf-8")
        expect("unknown SVG element edit fails", run(EDITOR, [str(svg_path), str(bad_operations), "--output", str(root / "bad_edit.svg"), "--report", str(root / "bad_edit_report.json")]), 2)

        # Retain and exercise the tested relationship-schematic core for Figure 3 workorders.
        relation_spec = {"case_id": "synthetic-relation", "title": "Synthetic relation", "canvas": {"width": 400, "height": 200},
                         "entities": [{"id": "entity-A", "label": "A", "x": 20, "y": 60, "width": 100, "height": 60, "evidence_locator": "synthetic"},
                                      {"id": "entity-B", "label": "B", "x": 280, "y": 60, "width": 100, "height": 60, "evidence_locator": "synthetic"}],
                         "relations": [{"id": "rel-1", "source_id": "entity-A", "target_id": "entity-B", "type": "activation", "svg_element_id": "edge-rel-1", "evidence_locator": "synthetic"}]}
        relation_json = root / "relation.json"
        relation_json.write_text(json.dumps(relation_spec), encoding="utf-8")
        relation_build = run(RELATION, [str(relation_json), "--output", str(root / "relation.svg"), "--report", str(root / "relation_layout.json")])
        expect("tested relationship core remains runnable", relation_build)
        expect("relationship evidence/SVG IDs cross-check", run(TOOLS, ["check-spec", "--spec", str(relation_json), "--svg", str(root / "relation.svg"), "--json", str(root / "relation_check.json")]))

        # Fresh genuine export and final result contract closure.
        renderer_available = importlib.util.find_spec("cairosvg") is not None or bool(shutil.which("inkscape") or shutil.which("rsvg-convert"))
        export = run(TOOLS, ["export", str(svg_path), "--output-dir", str(root), "--width-px", "1000", "--height-px", "650", "--dpi", "300", "--max-seconds", "60", "--timeout-per-backend", "20", "--report", str(root / "export_report.json")], 90)
        export_report = json.loads((root / "export_report.json").read_text(encoding="utf-8"))
        record("fresh real PNG/PDF export or honest renderer failure",
               (export.returncode == 0 and export_report.get("success") is True) or (not renderer_available and export.returncode == 2 and export_report.get("success") is False),
               f"exit={export.returncode}; backend={export_report.get('backend')}")
        if export_report.get("success"):
            expect("independent SVG/PNG/PDF integrity audit", run(TOOLS, ["audit", str(svg_path), str(root / "figure.png"), str(root / "figure.pdf"), "--json", str(root / "export_audit.json")]))
            record("PNG dimensions and DPI verified", export_report.get("dimensions_pass") is True and export_report.get("dpi_pass") is True)
        expect("contract-derived result initialization", run(TOOLS, ["init-result", "--case", str(EXAMPLE / "case.json"), "--output", str(root / "result.json")]))
        result = {"case_id": "synthetic-chart-001", "editable_source": "figure.svg", "exports": ["figure.png", "figure.pdf"] if export_report.get("success") else [],
                  "sources": [{"path": "source_data.csv", "sha256": mapping["source_data"]["sha256"], "rows": "2-5"}],
                  "status": "completed" if export_report.get("success") else "partial", "uncertainty": "Synthetic interface test only; no scientific claim.",
                  "changes": ["Created deterministic grouped bars from four supplied rows; no source edit."]}
        (root / "result.json").write_text(json.dumps(result), encoding="utf-8")
        expect("contract-complete result and existing artifacts validate", run(TOOLS, ["validate-result", "--case", str(EXAMPLE / "case.json"), "--result", str(root / "result.json"), "--output-dir", str(root), "--json", str(root / "result_validation.json")]))

    # Submission itself stays within text-resource constraints and has valid simple YAML frontmatter.
    files = [path for path in ROOT.rglob("*") if path.is_file()]
    record("resource count and UTF-8 text size budget", len(files) <= 50 and all(path.stat().st_size < 500_000 for path in files) and sum(path.stat().st_size for path in files) < 2_000_000,
           f"files={len(files)}, bytes={sum(path.stat().st_size for path in files)}")
    skill_text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    frontmatter = skill_text.split("---", 2)[1] if skill_text.startswith("---\n") and skill_text.count("---") >= 2 else ""
    record("SKILL.md has name/description YAML frontmatter", "\nname: source-value-chart" in "\n" + frontmatter and "\ndescription:" in "\n" + frontmatter)
    passed = sum(bool(item["passed"]) for item in RESULTS)
    summary = {"synthetic_selftests": True, "passed": passed, "total": len(RESULTS), "success": passed == len(RESULTS)}
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if summary["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
