---
name: apparatus-and-technical-route
description: Create or source-preservingly edit experimental apparatus diagrams, numbered process flows and technical roadmaps from actual materials. Deliver editable SVG, genuine exports, provenance and a contract-complete result.
---

# Apparatus and technical route figures

Make the requested figure from actual evidence. Follow this main flow directly; references and extra checks are optional aids, not gates.

## Required delivery

Unless the actual contract says otherwise, the core deliverables are:
- the main editable figure (normally `/app/output/figure.svg`);
- genuine `/app/output/figure.png` and `/app/output/figure.pdf` exports;
- `/app/output/provenance.json` and `/app/output/result.json`;
- for edits only, `/app/output/changes.json` and the relevant source diff.

Do not make layout, lint, spec, audit or result-validation reports prerequisites for saving these core artifacts. Such reports are optional enhancements. A failed advanced check must be recorded honestly; continue with another existing tool or direct manual correction. Never terminate the whole task merely because an optional checker or report failed. Required artifacts that truly cannot be produced remain missing and the result is honestly `partial`/`failed` as allowed.

## 1. Read the actual case and contract

Inputs are under `/input`, work under `/app/work`, deliverables under `/app/output`; scripts are under `/skills/weekly-skill/scripts`.

1. Read `/input/case.json`, `/input/task.md`, the original output contract and all supplied materials. Copy `case_id` exactly. Contracted names, paths, fields, types and enums override every default here.
2. Read source content, not filenames or domain expectations. For PDFs inspect extracted text and rendered relevant pages because arrows, ports and numbering may be graphical. Identify the exact requested source figure/panel; never substitute a similarly named supplementary figure.
3. Initialize the result early and retain its real contract shape. If `additionalProperties` is false, add no uncontracted result keys; put details in companion files.

```bash
python /skills/weekly-skill/scripts/figure_tools.py init-result \
  --case /input/case.json --output /app/output/result.json
```

## 2. Write the smallest sufficient figure spec

Create `/app/work/figure_spec.json`; copy it to output only if the contract requests it. Record only what the figure needs:

```json
{
  "case_id": "actual-case-id",
  "entities": [{"id": "A", "label": "Source name", "evidence_locator": "file, page/panel, sentence",
    "ports": [{"id": "out", "dx": 180, "dy": 50}]}],
  "relations": [{"id": "flow-1", "source_id": "A", "target_id": "B",
    "source_port": "out", "target_port": "in", "type": "material_flow",
    "direction": "source_to_target", "svg_element_id": "edge-flow-1",
    "evidence_locator": "file, page/panel, sentence"}],
  "steps": [], "stages": [], "uncertainties": []
}
```

- Keep stable IDs and exact source labels. Add quantities, models, conditions, units, ports and dependencies only when sourced and requested.
- `physical_connection`/`connection`/`assembly` is undirected, not a flow. Material, energy, information/data, waste, recycle/return and feedback relations need evidence for endpoints and direction. Sequence is process order, not necessarily plumbing.
- Preserve original step numbers. Do not infer simultaneity from branches, turn recycle into a prerequisite cycle, or add decision criteria. If display numbers are permitted but absent from the source, mark them `number_origin: "layout_assigned"`.
- Record every material/component/port/relation/step/stage evidence mapping in `provenance.json`, including source version/locator and SVG ID where applicable.

## 3. Draw immediately

For a new diagram, prefer the existing deterministic renderer; geometry fields and flow grammar are in `references/relationship-spec.md`.

```bash
python /skills/weekly-skill/scripts/relationship_svg.py \
  /app/work/figure_spec.json --output /app/output/figure.svg \
  --report /app/work/layout_report.json
```

If it cannot express the apparatus or fails, write layered editable SVG directly with stable IDs, selectable `<text>`, clear arrowheads and a synchronized legend. Do not stop to repair an optional renderer/report when direct SVG can finish the figure. Never use image generation to invent connections or flow semantics.

For an existing editable source, copy it to work and change only requested elements/root attributes. Preserve viewBox, namespaces, IDs, layers, metadata, unrequested labels, geometry, styles and required native editability. Do not rebuild or flatten an SVG/Office/native diagram for a small edit. Raster-only reconstruction must be disclosed, not described as recovered layers.

For edits, write `changes.json` with original/output hashes, changed IDs or before/after values, evidence and reasons. Run a preservation diff when applicable and reconcile every detected change; if the diff tool fails, record that and inspect/compare with another existing method rather than aborting.

## 4. Export real files early, then review and refine

As soon as the main SVG is source-correct enough to view, export real PNG/PDF; refine the SVG and re-export after edits. Do not wait for optional validations.

```bash
python /skills/weekly-skill/scripts/figure_tools.py export \
  /app/output/figure.svg --output-dir /app/output \
  --width-px 2400 --dpi 300 --report /app/work/export_report.json
```

Use the contract's actual width, height, physical size and DPI. The helper tries CairoSVG/Inkscape/librsvg. If one path fails, try another existing available renderer. Never emit placeholders or claim an export that did not occur; if no renderer works, preserve the SVG and report the missing exports honestly.

Directly inspect the final PNG and PDF at intended display size. Perform native scientific visual review against the sources: components, interfaces, arrow directions, stream labels, numbering, main/parallel/recycle paths, stage dependencies and quantities must agree. Also check clipping, tiny text, ambiguous crossings, hidden arrowheads and stale exports. Tool integrity is not a substitute for this review.

Missing evidence, ambiguous interfaces/direction/order, source contradictions and unavailable software stay explicit in uncertainties and result status. Never fill gaps from common practice or silently normalize contradictions.

## 5. Finish result; optional checks come afterward

Update `/app/output/result.json` last with exact `case_id`, real relative paths and all contracted fields. Include evidence, changes, uncertainties and verification only where the schema permits. Use `completed` only when required content, genuine exports and actual scientific/visual review pass; otherwise use an allowed honest partial/failed state with exact limitations. Never claim human confirmation or unexecuted checks.

Optional helpers, useful only when time and the case benefit:

```bash
python /skills/weekly-skill/scripts/check_route.py /app/work/figure_spec.json --json /app/work/route_validation.json
python /skills/weekly-skill/scripts/figure_tools.py check-spec --spec /app/work/figure_spec.json --svg /app/output/figure.svg --json /app/work/spec_validation.json
python /skills/weekly-skill/scripts/figure_tools.py validate-result --case /input/case.json --result /app/output/result.json --output-dir /app/output --json /app/work/result_validation.json
```

For SVG edits, optionally use `figure_tools.py diff-svg ORIGINAL EDITED --allow-id ID --json /app/work/preservation_diff.json`. See `references/scientific-qa.md` for a broader checklist and `examples/minimal-invocation.md` for a synthetic interface example. No prepared official answers or benchmark results are included.
