---
name: source-value-chart
description: >-
  Create or edit source-grounded scientific charts and Figure 3 schematics. Use for real source data, field/row-to-mark and mark-to-source traceability, consistent legends, axes/units/error bars/sample sizes, reusable styles, source-preserving SVG edits, editable text, deterministic redraw, genuine PNG/PDF exports, and a contract-complete result.json.
---

# Source-value scientific charts

Make a reviewable figure from the actual evidence, not an attractive approximation. Scientific fidelity, source preservation and the actual output contract outrank styling and the default filenames below. The chart renderer supports new grouped bar, line and scatter charts; use targeted source editing for an existing editable chart rather than rebuilding it.

## 1. Read the real case and checkpoint a complete deliverable

Inputs are under `/input`, temporary work under `/app/work`, and deliverables under `/app/output`. This skill is installed at `/skills/weekly-skill`.

1. Read `/input/case.json`, `/input/task.md` and, when present, `environment/resources.yaml`. Inventory all supplied files and inspect the actual target data/figure/paper. Never infer content from a filename, domain label or figure number.
2. Copy `case_id` exactly. Inspect every original `output_contract` field, nested type, enum and additional-field rule before choosing output names. The case contract overrides this guide.
3. Create `/app/work` and `/app/output`, then initialize a contract-derived skeleton:

```bash
python /skills/weekly-skill/scripts/figure_tools.py init-result \
  --case /input/case.json --output /app/output/result.json
```

Null/empty skeleton values mean incomplete, not factual. Add no uncontracted top-level status when `additionalProperties` is false; use `run_status.json` for auxiliary state. If the contract is unusual, construct the skeleton manually.
4. Hash the evidence before editing:

```bash
python /skills/weekly-skill/scripts/figure_tools.py hash \
  /input/case.json /input/task.md /input/materials \
  --json /app/work/input_manifest.json
```

5. Deliver a source-correct basic SVG/mapping group early, then real exports and closure. In a 900-second run, aim for source/contract review by 120 s, first complete basic artifacts by 330 s, scientific completion by 650 s, and final checks by 820 s. Stop optional beautification before it threatens this checkpoint. Do not invent data, entities, units, human confirmation, software state, successful checks or benchmark scores.

## 2. Bind the work to exact sources

For spreadsheets/CSV, inspect sheet names, headers, units, exact records, signs, category order, blank cells and duplicate keys. Use actual tabular values, never pixel estimates from a chart image. If the supplied data are already summary values, plot them as supplied; do not turn them back into pretend replicates.

For PDFs, inspect the relevant rendered page as well as extracted text. For `figure03`, establish **paper identity/version/hash → actual main Figure 3 and panel/PDF page → caption/body evidence → entity/relation IDs → SVG IDs**. Do not confuse main, Extended Data and Supplementary Figure 3. Record title/DOI only when verified in the supplied material. For source edits, record original/output SHA-256 and every requested change.

Create `figure_spec.json` or `chart_spec.json` with `case_id`, operation, target, source identity, data mappings/entities/relations, requirements and uncertainties. Copy its final form to `/app/output`. Put source versions and element-level locators in `provenance.json`; mark direct evidence separately from inference. Missing evidence is not permission to fill gaps from domain priors.

## 3. New source-value chart: exact data and reusable style

Read `references/chart-spec.md` before using the renderer. Start from the synthetic example only as an interface template; replace all synthetic content with the case's real content.

1. Create `/app/output/data_used.csv` as the exact plotted subset, preserving raw source strings and row order. For a multiline CSV, the mapping records physical line start/end. For extracted spreadsheet/table rows, retain an original row/cell identifier in a `source_row` column and set `data.source_row_column`; also record the original file hash, sheet/table and extraction rule in `source`/`provenance.json`.
2. Create `chart_spec.json`. Specify `chart_type`, `data.x_column`, optional `series_column`, `data.y_column`, category/series order and axis labels. Keep units in `x_axis.unit`/`y_axis.unit`, not buried in an unrelated caption. Linear axes are supported; unsupported log scales or other transformations require an explicit reviewed implementation, not a silent substitution.
3. Use `data.error_column` for a supplied symmetric magnitude or `error_low_column` plus `error_high_column` for asymmetric distances. These are distances in the y-data unit, not precomputed endpoint columns. Whenever errors are used, set `error.kind` from evidence (for example SD, SEM or 95% CI) and a precise description. Never guess the error meaning. Retain negative values and the zero baseline for bars.
4. Set `data.n_column` when supplied. Sample sizes must be nonnegative integers; `sample_size.meaning` must come from the source. Use `show_n` to put `n=` beside each mark. If n or its meaning is absent, disclose that rather than inventing it. The renderer does not calculate n, errors, significance or aggregates.
5. Copy and adapt `references/default_style.json` to `/app/output/style.json`. It controls physical canvas, font fallbacks, sizes, margins, line widths, color-blind-aware palette, markers, dashes and exact-series overrides. An override naming an unknown series fails, which catches legend/style typos. Verify required Chinese fonts with actual font discovery/rendering; a fallback list is not proof of font availability.
6. Do not silently smooth, normalize, aggregate, sort, truncate or replace missing values. Explicit category/series orders must match observed labels exactly. Duplicate bar category/series rows fail instead of overlapping invisibly. Explicit axis limits that clip values/errors fail.

Render editable SVG, a complete mapping and the resolved style:

```bash
python /skills/weekly-skill/scripts/chart_svg.py render \
  --spec /app/output/chart_spec.json --data /app/output/data_used.csv \
  --style /app/output/style.json --output /app/output/figure.svg \
  --mapping /app/output/data_mapping.json --style-output /app/output/style_used.json
```

Keep the renderer with the plotted data so anyone can redraw without the installed skill:

```bash
cp /skills/weekly-skill/scripts/chart_svg.py /app/output/redraw.py
python /app/output/redraw.py audit \
  --spec /app/output/chart_spec.json --data /app/output/data_used.csv \
  --style /app/output/style.json --svg /app/output/figure.svg \
  --mapping /app/output/data_mapping.json --report /app/output/chart_validation.json
```

`data_mapping.json` contains:
- source file hash, header and row count;
- forward records `source fields + CSV lines/original row → parsed x/y/series/error/n → SVG mark/error/value/n IDs + geometry`;
- `reverse_mappings` for SVG ID → mapping ID and `source_row_index` for row → mapping IDs;
- axis domains/ticks/units and the exact linear y encoder, plot box, bar/error geometry;
- one shared series encoding table used by both plot and legend, and resolved style.

Every plotted mark has `data-mapping-id`, `data-source-row`, `data-series`, `data-x` and `data-y`. Text remains SVG `<text>`; layers and IDs remain meaningful. Audit performs an exact deterministic redraw using current spec/data/style and rejects stale/tampered SVG or mappings. It does not prove the chart choice or scientific interpretation is appropriate.

Test redraw in a clean directory using relative paths. On a disposable copy only, change one source value, rebuild and confirm exactly the intended mark changes; never deliver that synthetic modification as case data. Record the result in `redraw_validation.json`.

## 4. Existing editable SVG: targeted source-preserving edit

Classify the source first:

- **SVG/XML:** never modify the input in place. Use existing element IDs and local text/attribute edits. Preserve canvas, viewBox, namespaces, groups, metadata, IDs, unrequested labels, styles and geometry.
- **Office/native diagram:** preserve and deliver the required native editable file and modify only requested objects; do not substitute a newly drawn SVG for native editability. Render genuine previews.
- **Raster only:** any SVG is a disclosed reconstruction, not recovered original layers.

For local SVG text/attribute changes, define operations with exact IDs and reasons, then run:

```bash
python /skills/weekly-skill/scripts/svg_edit.py /input/materials/original.svg \
  /app/work/edit_operations.json --output /app/output/figure.svg \
  --report /app/output/changes.json

python /skills/weekly-skill/scripts/figure_tools.py diff-svg \
  /input/materials/original.svg /app/output/figure.svg \
  --allow-id label-target --allow-id mark-target \
  --json /app/output/preservation_diff.json
```

Use only genuinely authorized IDs. `set_text` rejects parent elements with children so it cannot erase nested `tspan` content; target an existing leaf instead. Unknown IDs and no-op edits fail. Compare every machine-detected change with `changes.json`; add necessary root/layout attributes only when authorized and disclosed. A clean preservation diff does not prove the requested scientific edit is correct. If a new data value requires changing chart geometry, recalculate it from the actual source and record before/after values and geometry; do not drag a mark by eye.

## 5. Figure 3 or relationship schematic

For a new relationship schematic, optionally use the tested deterministic renderer and `references/relationship-spec.md`:

```bash
python /skills/weekly-skill/scripts/relationship_svg.py \
  /app/work/figure_spec.json --output /app/output/figure.svg \
  --report /app/output/layout_report.json
python /skills/weekly-skill/scripts/figure_tools.py check-spec \
  --spec /app/output/figure_spec.json --svg /app/output/figure.svg \
  --json /app/output/spec_validation.json
```

Activation uses an arrow; inhibition a perpendicular bar; binding/association a non-causal line; containment a labelled group. Keep direction, hierarchy and source labels exact. Do not introduce unsupported scale, stoichiometry, location or causal steps. This renderer is not a substitute for source-preserving editing.

## 6. Fresh genuine SVG/PNG/PDF delivery

Use the bounded exporter after the final SVG content edit:

```bash
python /skills/weekly-skill/scripts/figure_tools.py export \
  /app/output/figure.svg --output-dir /app/output \
  --width-px 2400 --dpi 300 --report /app/output/export_report.json
```

Add `--height-px` and the requested physical dimensions whenever specified. The helper tries CairoSVG/Inkscape/librsvg in isolated temporary directories and atomically installs only outputs passing integrity/dimension/DPI checks. If another renderer is used, audit separately:

```bash
python /skills/weekly-skill/scripts/figure_tools.py audit \
  /app/output/figure.svg /app/output/figure.png /app/output/figure.pdf \
  --json /app/output/export_audit.json
```

Distinguish `render_success`, `file_integrity_pass`, `editability_pass`, `dimensions_pass`, `dpi_pass`, font embedding and color-space checks. Unknown required checks remain unknown. Never use stale files or placeholders to fill exports. Missing renderers produce an honest partial result.

## 7. Native scientific and visual review

Inspect the final PNG at full and intended display size and inspect the PDF with available tools. Compare the final figure directly with the source, independently of script success:

- every mark/value/category/series and sign matches the cited field and row;
- bar heights, point positions and error endpoints follow the stated axes; no clipping or silent scaling;
- legend label/color/marker/dash exactly matches each plotted series;
- axis labels, units, tick magnitude, error meaning, significance notation and n agree with evidence;
- scientific names/capitalization and every requested edit are exact; unrelated source content survives;
- Chinese labels render without tofu/garbling; no clipped/overlapping labels or ambiguous endpoints;
- final size, resolution, fonts and color requirements are actually satisfied.

Record performed checks and unresolved issues in `export_report.json`, `provenance.json` and the contract fields. Do not turn a file-format pass into a scientific pass by wording. See `references/scientific-qa.md`.

## 8. Close the actual result contract

Typical chart output set, subject to the case contract:

```text
result.json  figure.svg  figure.png  figure.pdf
chart_spec.json  data_used.csv  data_mapping.json  style.json  style_used.json
redraw.py  chart_validation.json  redraw_validation.json
provenance.json  changes.json  export_report.json  export_audit.json
result_validation.json
# plus preservation_diff.json for edits, or figure_spec/spec_validation/layout_report for schematics
```

Finalize provenance and change records after the last content edit. Update `result.json` last with exact `case_id`, all original fields and real paths under `/app/output`, plus sources, uncertainties, changes and verification outcomes as the schema permits. Use `completed` only when all required work and checks passed; otherwise use the allowed partial/failed state and name exact limits. Validate finally:

```bash
python /skills/weekly-skill/scripts/figure_tools.py validate-result \
  --case /input/case.json --result /app/output/result.json \
  --output-dir /app/output --json /app/output/result_validation.json
```

Failure handling is explicit: missing material ≠ unreadable material ≠ unavailable software ≠ contradictory evidence. Missing columns, empty/nonfinite values, malformed CSV, duplicate bar keys, unknown series overrides, invalid error/n values, clipping limits, duplicate SVG IDs, unauthorized diffs and stale redraws fail rather than silently passing. Keep any valid partial artifacts and explain what remains unresolved.
