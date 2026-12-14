#!/usr/bin/env python3
"""Synthetic positive/negative tests; contains no official cases or answers."""
from __future__ import annotations

import importlib.util
import json
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE / "figure_tools.py"
BUILDER = HERE / "relationship_svg.py"
LINTER = HERE / "check_route.py"
EXAMPLE = HERE.parent / "examples" / "minimal_spec.json"
RESULTS: list[dict[str, object]] = []


def record(name: str, passed: bool, detail: str = "") -> None:
    RESULTS.append({"test": name, "passed": passed, "detail": detail})
    print(f"{'PASS' if passed else 'FAIL'}: {name}" + (f" — {detail}" if detail else ""))


def run_tool(arguments: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, "-B", str(TOOL), *arguments], capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=45, check=False)


def expect_code(name: str, arguments: list[str], expected: int) -> subprocess.CompletedProcess[str]:
    completed = run_tool(arguments)
    record(name, completed.returncode == expected,
           f"exit={completed.returncode}, expected={expected}; {completed.stderr.strip()}")
    return completed


def run_script(script: Path, arguments: list[str], timeout: int = 30) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, "-B", str(script), *arguments], capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=timeout, check=False)


def chunk(kind: bytes, payload: bytes) -> bytes:
    return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)


def png_1x1() -> bytes:
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(b"\x00\xff\x00\x00\xff")) + chunk(b"IEND", b"")


SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="400" height="200" viewBox="0 0 400 200">
<defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto"><path d="M0 0L7 3L0 6Z"/></marker></defs>
<g id="layer-nodes"><rect id="entity-A" x="20" y="60" width="100" height="60"/><rect id="entity-B" x="280" y="60" width="100" height="60"/></g>
<g id="layer-edges"><path id="edge-rel-1" d="M120 90H280" fill="none" stroke="black" marker-end="url(#arrow)"/></g>
<g id="layer-labels"><text id="text-A" x="70" y="95">A</text><text id="text-B" x="330" y="95">B</text></g>
</svg>"""


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="route-figure-selftest-") as temporary:
        root = Path(temporary)
        svg = root / "figure.svg"
        svg.write_text(SVG, encoding="utf-8")
        png = root / "valid.png"
        png.write_bytes(png_1x1())
        truncated = root / "truncated.png"
        truncated.write_bytes(png_1x1()[:25])
        expect_code("valid SVG and PNG integrity", ["audit", str(svg), str(png)], 0)
        expect_code("truncated PNG rejected", ["audit", str(truncated)], 2)
        unknown = root / "unknown.txt"
        unknown.write_text("not an audited figure", encoding="utf-8")
        expect_code("unknown file type not silently passed", ["audit", str(unknown)], 2)
        invalid_svg = root / "invalid.svg"
        invalid_svg.write_text(SVG.replace('id="entity-B"', 'id="entity-A"').replace("url(#arrow)", "url(#missing)"), encoding="utf-8")
        expect_code("duplicate IDs and unresolved marker rejected", ["audit", str(invalid_svg)], 2)

        edited = root / "edited.svg"
        edited.write_text(SVG.replace(">A</text>", ">A edited</text>"), encoding="utf-8")
        expect_code("allowlisted SVG edit passes preservation", ["diff-svg", str(svg), str(edited), "--allow-id", "text-A", "--json", str(root / "diff-ok.json")], 0)
        unauthorized = root / "unauthorized.svg"
        unauthorized.write_text(SVG.replace(">A</text>", ">A edited</text>").replace('width="100" height="60"/></g>', 'width="110" height="60"/></g>'), encoding="utf-8")
        expect_code("unrelated SVG geometry change rejected", ["diff-svg", str(svg), str(unauthorized), "--allow-id", "text-A", "--json", str(root / "diff-bad.json")], 2)
        no_id_edit = root / "no-id-edit.svg"
        no_id_edit.write_text(SVG.replace('d="M0 0L7 3L0 6Z"', 'd="M0 0L6 3L0 6Z"'), encoding="utf-8")
        expect_code("unidentified marker geometry change rejected", ["diff-svg", str(svg), str(no_id_edit), "--allow-id", "text-A", "--json", str(root / "diff-no-id.json")], 2)

        case = {"case_id": "synthetic-selftest", "output_contract": {"type": "object", "additionalProperties": False,
                "required": ["editable_source", "exports", "status"], "properties": {
                    "editable_source": {"type": "string"}, "exports": {"type": "array", "items": {"type": "string"}},
                    "status": {"type": "string", "enum": ["partial", "completed", "failed"]}}}}
        case_path = root / "case.json"
        case_path.write_text(json.dumps(case), encoding="utf-8")
        result_path = root / "result.json"
        expect_code("contract-derived result initialization", ["init-result", "--case", str(case_path), "--output", str(result_path)], 0)
        initialized = json.loads(result_path.read_text(encoding="utf-8"))
        record("partial status initialized", initialized.get("status") == "partial" and initialized.get("case_id") == "synthetic-selftest")
        result_path.write_text(json.dumps({"case_id": "synthetic-selftest", "editable_source": "figure.svg", "exports": [], "status": "partial"}), encoding="utf-8")
        expect_code("valid strict result contract accepted", ["validate-result", "--case", str(case_path), "--result", str(result_path), "--output-dir", str(root), "--json", str(root / "result-ok.json")], 0)
        result_path.write_text(json.dumps({"case_id": "wrong", "editable_source": "missing.svg", "exports": [], "status": "done", "extra": 1}), encoding="utf-8")
        expect_code("wrong ID, enum, extra field and missing artifact rejected", ["validate-result", "--case", str(case_path), "--result", str(result_path), "--output-dir", str(root), "--json", str(root / "result-bad.json")], 2)

        spec = {"case_id": "synthetic-selftest", "entities": [
                    {"id": "entity-A", "label": "A", "evidence_locator": "synthetic"},
                    {"id": "entity-B", "label": "B", "evidence_locator": "synthetic"}],
                "relations": [{"id": "rel-1", "source_id": "entity-A", "target_id": "entity-B", "type": "activation", "direction": "source_to_target", "evidence_locator": "synthetic", "svg_element_id": "edge-rel-1"}]}
        spec_path = root / "spec.json"
        spec_path.write_text(json.dumps(spec), encoding="utf-8")
        expect_code("spec-to-SVG mapping accepted", ["check-spec", "--spec", str(spec_path), "--svg", str(svg), "--json", str(root / "spec-ok.json")], 0)
        layout_spec = dict(spec)
        layout_spec["canvas"] = {"width": 400, "height": 200}
        layout_spec["entities"] = [dict(item) for item in spec["entities"]]
        layout_spec["entities"][0].update({"x": 20, "y": 60, "width": 100, "height": 60})
        layout_spec["entities"][1].update({"x": 280, "y": 60, "width": 100, "height": 60})
        layout_path = root / "layout.json"
        layout_path.write_text(json.dumps(layout_spec), encoding="utf-8")
        built_svg = root / "built.svg"
        builder = run_script(BUILDER, [str(layout_path), "--output", str(built_svg), "--report", str(root / "layout-report.json")])
        record("relationship spec renders to layered SVG", builder.returncode == 0 and built_svg.exists(), f"exit={builder.returncode}")
        if built_svg.exists():
            expect_code("generated relationship SVG passes spec cross-check", ["check-spec", "--spec", str(layout_path), "--svg", str(built_svg), "--json", str(root / "built-spec-check.json")], 0)

        example = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        example_svg = root / "route-example.svg"
        example_build = run_script(BUILDER, [str(EXAMPLE), "--output", str(example_svg), "--report", str(root / "route-layout.json")])
        record("synthetic ports, flows, sequence and recycle route render", example_build.returncode == 0 and example_svg.exists(), example_build.stderr.strip())
        if example_svg.exists():
            text = example_svg.read_text(encoding="utf-8")
            record("route grammar has distinct flow types and editable ports/layers", all(token in text for token in (
                'data-relation-type="material_flow"', 'data-relation-type="energy_flow"',
                'data-relation-type="information_flow"', 'data-relation-type="recycle"',
                'data-source-port="out"', 'id="layer-ports"', 'id="layer-legend"')))
            expect_code("full synthetic route spec passes SVG mapping", ["check-spec", "--spec", str(EXAMPLE), "--svg", str(example_svg), "--json", str(root / "route-spec-check.json")], 0)
        lint_ok = run_script(LINTER, [str(EXAMPLE), "--json", str(root / "route-lint-ok.json")])
        record("route semantic-completeness lint accepts valid synthetic spec", lint_ok.returncode == 0, lint_ok.stdout.strip())
        bad_direction = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        del bad_direction["relations"][0]["direction"]
        bad_direction_path = root / "bad-direction.json"
        bad_direction_path.write_text(json.dumps(bad_direction), encoding="utf-8")
        lint_bad = run_script(LINTER, [str(bad_direction_path), "--json", str(root / "route-lint-bad.json")])
        record("missing flow direction rejected", lint_bad.returncode == 2)
        bad_port = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        bad_port["relations"][0]["source_port"] = "nonexistent"
        bad_port_path = root / "bad-port.json"
        bad_port_path.write_text(json.dumps(bad_port), encoding="utf-8")
        port_lint = run_script(LINTER, [str(bad_port_path), "--json", str(root / "bad-port-lint.json")])
        port_build = run_script(BUILDER, [str(bad_port_path), "--output", str(root / "bad-port.svg"), "--report", str(root / "bad-port-layout.json")])
        record("unknown interface rejected by lint and renderer", port_lint.returncode == 2 and port_build.returncode == 2 and not (root / "bad-port.svg").exists())
        cyclic = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        cyclic["stages"][0]["depends_on"] = ["stage-3"]
        cyclic_path = root / "cyclic.json"
        cyclic_path.write_text(json.dumps(cyclic), encoding="utf-8")
        cyclic_lint = run_script(LINTER, [str(cyclic_path), "--json", str(root / "cyclic-lint.json")])
        record("cyclic stage prerequisites rejected", cyclic_lint.returncode == 2)
        duplicate = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        duplicate["steps"][1]["step_number"] = duplicate["steps"][0]["step_number"]
        duplicate_path = root / "duplicate-number.json"
        duplicate_path.write_text(json.dumps(duplicate), encoding="utf-8")
        duplicate_lint = run_script(LINTER, [str(duplicate_path), "--json", str(root / "duplicate-lint.json")])
        record("duplicate source step numbering rejected", duplicate_lint.returncode == 2)
        unknown_type = json.loads(json.dumps(layout_spec))
        unknown_type["relations"][0]["type"] = "looks_connected"
        unknown_path = root / "unknown-type.json"
        unknown_path.write_text(json.dumps(unknown_type), encoding="utf-8")
        unknown_build = run_script(BUILDER, [str(unknown_path), "--output", str(root / "unknown-type.svg"), "--report", str(root / "unknown-type-report.json")])
        record("unsupported relation never becomes a misleading arrow", unknown_build.returncode == 2 and not (root / "unknown-type.svg").exists())

        reversed_direction = json.loads(json.dumps(layout_spec))
        reversed_direction["relations"][0]["direction"] = "target_to_source"
        reversed_path = root / "reversed-direction.json"
        reversed_path.write_text(json.dumps(reversed_direction), encoding="utf-8")
        reversed_build = run_script(BUILDER, [str(reversed_path), "--output", str(root / "reversed.svg"), "--report", str(root / "reversed-report.json")])
        record("direction metadata inconsistent with endpoints rejected", reversed_build.returncode == 2 and not (root / "reversed.svg").exists())
        renderer_available = importlib.util.find_spec("cairosvg") is not None or bool(shutil.which("inkscape") or shutil.which("rsvg-convert"))
        if renderer_available:
            layout_spec["relations"] = [dict(spec["relations"][0]), dict(spec["relations"][0], id="rel-2", source_id="entity-B", target_id="entity-A", type="inhibition", svg_element_id="edge-rel-2")]
            layout_path.write_text(json.dumps(layout_spec), encoding="utf-8")
            marker_svg = root / "markers.svg"
            marker_build = run_script(BUILDER, [str(layout_path), "--output", str(marker_svg), "--report", str(root / "marker-layout.json")])
            if marker_build.returncode == 0:
                expect_code("activation and inhibition markers render successfully", ["export", str(marker_svg), "--output-dir", str(root), "--width-px", "400", "--height-px", "200", "--dpi", "300", "--max-seconds", "20", "--timeout-per-backend", "5", "--report", str(root / "marker-export.json")], 0)
            else:
                record("activation and inhibition markers render successfully", False, "marker test SVG generation failed")
        layout_spec["containers"] = [{"id": "container-1", "label": "Container", "x": 300, "y": 10, "width": 80, "height": 40, "entity_ids": ["entity-A"], "evidence_locator": "synthetic"}]
        layout_path.write_text(json.dumps(layout_spec), encoding="utf-8")
        invalid_builder = run_script(BUILDER, [str(layout_path), "--output", str(root / "invalid-layout.svg"), "--report", str(root / "invalid-layout-report.json")])
        record("invalid geometric containment rejected", invalid_builder.returncode == 2 and not (root / "invalid-layout.svg").exists())
        spec["relations"][0]["svg_element_id"] = "absent-edge"
        spec_path.write_text(json.dumps(spec), encoding="utf-8")
        expect_code("missing relation SVG element rejected", ["check-spec", "--spec", str(spec_path), "--svg", str(svg), "--json", str(root / "spec-bad.json")], 2)

        export_report = root / "export.json"
        completed = run_tool(["export", str(svg), "--output-dir", str(root), "--width-px", "400", "--height-px", "200", "--dpi", "300", "--max-seconds", "20", "--timeout-per-backend", "5", "--report", str(export_report)])
        report = json.loads(export_report.read_text(encoding="utf-8"))
        record("fresh real export or honest missing-renderer failure",
               (completed.returncode == 0 and report.get("success") is True) or (completed.returncode == 2 and report.get("success") is False), f"exit={completed.returncode}")
        if report.get("success"):
            record("export dimensions and DPI verified", report.get("dimensions_pass") is True and report.get("dpi_pass") is True)
            wrong_height_report = root / "wrong-height.json"
            expect_code("wrong requested PNG height rejected despite prior valid outputs", ["export", str(svg), "--output-dir", str(root), "--width-px", "400", "--height-px", "201", "--dpi", "300", "--max-seconds", "20", "--timeout-per-backend", "5", "--report", str(wrong_height_report)], 2)
            wrong_report = json.loads(wrong_height_report.read_text(encoding="utf-8"))
            record("stale outputs cannot create a new success report", wrong_report.get("success") is False and wrong_report.get("render_success") is False)
        else:
            record("missing renderer produces no success claim", report.get("render_success") is not True and not (root / "figure.png").exists() and not (root / "figure.pdf").exists())

    passed = sum(bool(item["passed"]) for item in RESULTS)
    summary = {"synthetic_selftests": True, "passed": passed, "total": len(RESULTS), "success": passed == len(RESULTS)}
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if summary["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
