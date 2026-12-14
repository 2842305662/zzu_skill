---
name: source-bound-scientific-figures
description: Generate or edit scientific mechanism, relationship, process and data-driven figures from actual source materials. Use when a task requires scientifically correct entities and relations, source-preserving edits, layered editable SVG, real PNG/PDF exports, provenance, uncertainty and a contract-complete result.json.
---

# Source-bound scientific figures

Build a figure from evidence, not an illustrative image from a prompt. Scientific content, preservation of the supplied source and the actual output contract take precedence over styling or these default filenames.

## 1. Start with the real contract and a deliverable checkpoint

Inputs are under `/input`, temporary work under `/app/work`, and deliverables under `/app/output`. This skill is installed at `/skills/weekly-skill`.

1. Read `/input/case.json`, `/input/task.md` and, if present, `environment/resources.yaml`. Inventory all supplied files, then read the materials relevant to the requested figure/panel/data. Never infer content from a filename, domain label or figure number.
2. Copy `case_id` exactly. Inspect the original `output_contract` before choosing filenames or fields. Preserve all required nested fields, types, enums and path conventions. The actual contract overrides this guide.
3. Create `/app/work` and `/app/output`. Initialize a contract-derived skeleton without inventing values:

```bash
python /skills/weekly-skill/scripts/figure_tools.py init-result \
  --case /input/case.json --output /app/output/result.json
```

If the contract structure is unusual and the helper cannot parse it, construct the skeleton manually. `case_id` is always required. Null/empty skeleton values mean incomplete work, not factual values. Add a top-level `status` only if the contract permits it; otherwise record partial/failed status in `run_status.json`. When `additionalProperties` is false, keep top-level keys to `case_id` plus contracted fields and put other details in companion files.

4. Use deterministic files and scripts. Do not use image generation for scientific semantics. Never invent entities, values, units, evidence, human confirmation, software state, checks or benchmark scores.
5. Deliver a minimal source-correct SVG/PNG/PDF group early, then improve it. A suggested 900-second allocation is: contract and targeted sources by 120 s; first complete basic artifact group by 330 s; scientific/content completion by 650 s; final verification and contract closure by 820 s. Reserve the remaining time for honest partial reporting. Stop optional beautification before it threatens the basic artifact group or final validation.

Default final output set, subject to the contract:

```text
/app/output/
  result.json
  figure.svg                 # layered, editable primary source
  figure.png                 # real rendered preview
  figure.pdf                 # real PDF export
  figure_spec.json           # entities, relations, data and constraints
  provenance.json            # element-level evidence and input versions
  changes.json               # requested/actual edits and preservation
  export_report.json         # real rendering and parameter checks
  spec_validation.json       # identifier/evidence cross-check
  result_validation.json     # final contract and artifact-path check
  preservation_diff.json     # required for editable SVG source edits
  redraw.py                  # required for data-driven charts
  data_used.*                # exact plotted rows/columns for charts
```

## 2. Establish source identity and evidence

List input files recursively and record path, SHA-256, size and role:

```bash
python /skills/weekly-skill/scripts/figure_tools.py hash \
  /input/case.json /input/task.md /input/materials \
  --json /app/work/input_manifest.json
```

Use available PDF text/render tools, OCR and table readers. For the relevant PDF pages, inspect the target figure, caption, associated results/methods and rendered labels; extracted text alone can miss graphical relations. For spreadsheets, inspect sheets, columns, units, missing values and exact rows. For editable figures, inspect actual SVG/XML, Office or diagram structure.

For `figure03`, establish the chain **paper identity/version/hash → exact main Figure 3 and panel/PDF page → caption/body evidence → entity/relation IDs → final SVG element IDs**. Distinguish main Figure 3 from Extended Data/Supplementary Figure 3 and from a file merely named `figure03`. Record title/DOI only when actually verified from supplied material. Do not substitute a similar mechanism or domain prior. For charts, use actual source data, not visual estimates from a bitmap.

## 3. Write the figure specification before styling

Create `/app/work/figure_spec.json`, then copy its final version to output. Use stable identifiers and precise evidence locators:

```json
{
  "case_id": "copy-the-actual-id",
  "operation": "create-or-edit",
  "target": {"source_file": "actual path", "figure": "actual figure", "panel": "if requested"},
  "entities": [
    {"id": "entity-A", "label": "Exact source label", "type": "source type", "evidence_locator": "file, page/panel, sentence"}
  ],
  "relations": [
    {"id": "rel-1", "source_id": "entity-A", "target_id": "entity-B", "type": "activation", "direction": "A-to-B", "evidence_locator": "file, page/panel, sentence", "svg_element_id": "edge-rel-1"}
  ],
  "data_mappings": [],
  "edit_allowlist": {"element_ids": [], "root_attributes": []},
  "requirements": {"canvas": "from task", "exports": "from task"},
  "uncertainties": []
}
```

For data mappings, record source file/hash, sheet/table, exact columns/cells or original row numbers, category order, units, missing-data policy, series style and corresponding SVG element IDs. Model containment, sequence and grouping separately from causal relations. Distinguish direct evidence from inference. If evidence is absent or contradictory, omit unsupported content and state the limitation; do not silently fill it.

After drawing, cross-check identifiers and evidence-field completeness:

```bash
python /skills/weekly-skill/scripts/figure_tools.py check-spec \
  --spec /app/output/figure_spec.json --svg /app/output/figure.svg \
  --json /app/output/spec_validation.json
```

This check does not establish biological correctness; perform the native source-to-figure review in section 7.

## 4. Encode scientific relationships explicitly

- Activation: directed line with arrowhead. Inhibition: directed line with a perpendicular bar.
- Binding/association: use the requested convention without implying causality.
- Containment/complex membership: enclosing group or labelled membership link, not an activation arrow.
- Upstream/downstream and temporal order: direction consistent with evidence.
- Parallel entities: same hierarchy level only when actually parallel.

Define non-obvious marks in a legend. Prefer direct labels where they reduce ambiguity. Do not introduce unsupported sizes, stoichiometry, quantities, spatial locations or mechanisms. Add `schematic, not to scale` when appropriate.

## 5A. Generate a new layered SVG

Use a deterministic Python script or direct SVG authoring. Keep labels as SVG `<text>` and meaningful `<g id="layer-...">` groups, typically `background`, `containers`, `edges`, `nodes`, `labels`, `legend` and `annotations`. Use unique IDs and internal markers. Keep primary artwork vector; do not embed a full-figure raster.

For a new relationship schematic, the optional generic renderer maps the same evidence specification to stable node/edge IDs and explicit activation/inhibition/association grammar. Add canvas and geometry as described in `references/relationship-spec.md`, then run:

```bash
python /skills/weekly-skill/scripts/relationship_svg.py \
  /app/work/figure_spec.json --output /app/output/figure.svg \
  --report /app/output/layout_report.json
```

Resolve layout errors/warnings and inspect dense custom routes visually. The renderer does not infer scientific content and must not replace source-preserving editing of an existing figure.

Plan edge routes before placing labels. Keep endpoints and direction unambiguous, prevent text overflow and node/edge collisions, and retain legibility at final physical size. Use color-blind-aware colors and redundant label/shape encoding where categories matter. Save the generating script as `redraw.py` when practical.

## 5B. Preserve an existing editable source

Classify the input first:

- **SVG/XML:** copy the original to `/app/work` and make targeted element-level edits. Retain canvas, viewBox, namespaces, IDs, groups, metadata, unrequested labels, styles and geometry. Prefer local text/attribute edits; do not flatten, auto-trace or rebuild the whole figure for a small change.
- **Office/native diagram:** preserve and deliver the editable native file when requested, modify only targeted objects, and render genuine PDF/PNG previews. Do not substitute a new SVG for required native editability.
- **Raster only:** a new SVG is a reconstruction, not recovery of layers. Disclose this in `result.json` and `changes.json`.

Define an allowlist of target element IDs and any necessary root/layout changes before editing. Record original/output hashes, before/after values or IDs, evidence and reason for every change in `changes.json`. Render before/after previews when possible. Verify preservation mechanically:

```bash
python /skills/weekly-skill/scripts/figure_tools.py diff-svg \
  /input/materials/original.svg /app/output/figure.svg \
  --allow-id label-target --allow-id edge-target \
  --json /app/output/preservation_diff.json
```

Add only genuinely authorized IDs/root attributes. Every detected change must map to `changes.json`; an empty unauthorized diff alone does not prove the requested scientific edit is correct.

## 5C. Generate or update a data-driven chart

Map every mark to actual source rows/columns. Preserve category names/order, signs, units, axis definitions and missing values. Do not smooth, normalize, aggregate, reorder or calculate statistics unless requested. Each legend entry must have one intended data mapping, with identical encoding in legend and plot.

Use a deterministic renderer. For editable Matplotlib SVG/PDF text:

```python
import matplotlib
matplotlib.rcParams["svg.fonttype"] = "none"
matplotlib.rcParams["pdf.fonttype"] = 42
```

Save `redraw.py` and `data_used.csv` (or the source tabular format). Use relative paths and assert expected row count, category order, columns, units and NA count. Recommended interface:

```bash
python redraw.py --data data_used.csv --output-dir /app/output/rebuilt
```

Rerun in a clean directory and compare categories, series, values, units and legend against the source. On a disposable data copy, change one value and verify that the rebuilt figure changes; do not deliver that synthetic modification. Script executability and final scientific mapping are separate checks. If editing an existing chart, also follow section 5B.

## 6. Produce fresh, genuine exports

Discover existing renderers and fonts; do not spend the budget on unbounded installation. The helper tries a bounded CairoSVG/Inkscape/librsvg sequence in isolated temporary directories, validates each attempt, and atomically installs passing outputs:

```bash
python /skills/weekly-skill/scripts/figure_tools.py export \
  /app/output/figure.svg --output-dir /app/output \
  --width-px 2400 --dpi 300 --report /app/output/export_report.json
```

Use requested width **and** height/physical size when specified. By default, export fails on unresolved/duplicate IDs, external dependencies, missing selectable text/groups, wrong dimensions or missing/incorrect DPI. Relax a structural check only when the actual contract permits it.

The report separates `render_success`, `file_integrity_pass`, `editability_pass`, `dimensions_pass`, `dpi_pass`, `font_embedding_pass`, `color_space_pass`, `visual_inspection` and scientific checks. Its overall `success` is only a basic export pass, not authority for `result.json.status = completed`. Null/unknown required checks remain unresolved. Never use stale artifacts whose hashes do not match the current report, and never create placeholder exports.

If another renderer is used, write a separate integrity audit rather than overwriting export evidence:

```bash
python /skills/weekly-skill/scripts/figure_tools.py audit \
  /app/output/figure.svg /app/output/figure.png /app/output/figure.pdf \
  --json /app/output/audit_report.json
```

## 7. Review science and rendered appearance independently

Inspect the final PNG at full and intended display size, and inspect the PDF page/size/fonts with available tools. Verify:

- every requested entity, relation, panel, value, label and unit;
- activation/inhibition, direction, grouping, hierarchy and temporal order;
- no unsupported names, concentrations, times, causal steps or pseudo-data;
- exact legend/category/color/marker/axis/data agreement;
- every requested edit and preservation of unrelated source content;
- no clipping, overlap, tiny text, blank output or ambiguous connector endpoints;
- actual size, resolution, font and color requirements.

Update `visual_inspection` and required compliance fields only after performing them. Iterate on defects and regenerate affected exports/reports. A format audit never certifies scientific meaning.

## 8. Close provenance and the result contract

Finalize `figure_spec.json`, `provenance.json`, `changes.json`, `preservation_diff.json` when applicable, and export reports after the last content edit. Provenance maps key elements/series to exact evidence and versions. Do not claim human confirmation that did not occur.

Update `result.json` last with exact `case_id`, all contract fields, real output paths, sources/evidence, uncertainties, changes and verification outcomes as permitted by the schema. Use `completed` only when every required artifact and check passed; otherwise use the allowed partial/failed state and identify exact limits. Validate finally:

```bash
python /skills/weekly-skill/scripts/figure_tools.py validate-result \
  --case /input/case.json --result /app/output/result.json \
  --output-dir /app/output --json /app/output/result_validation.json
```

See `references/scientific-qa.md` for the final checklist and `examples/minimal-invocation.md` for a synthetic interface example.
