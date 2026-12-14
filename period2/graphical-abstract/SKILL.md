---
name: source-bound-graphical-abstract
description: Create or edit source-bound scientific graphical abstracts and figure panels. Use for graphical_abstract work orders, Figure 3/figure03 source extraction, question-method-result-conclusion storylines, scientific entities and spatial relations, source-data charts, source-preserving SVG edits, editable SVG plus genuine PNG/PDF exports, provenance, uncertainty, and contract-complete result.json.
---

# Source-bound graphical abstracts

Turn the **actual supplied evidence** into one reviewable scientific page. Do not make a decorative infographic from a prompt, infer content from a filename/domain label, or force an existing-source edit into a new template. Scientific fidelity, requested edits, the original output contract and real artifacts outrank visual polish.

## 1. Contract first; checkpoint early

Inputs are under `/input`, temporary work under `/app/work`, and deliverables under `/app/output`. This skill is installed at `/skills/weekly-skill`.

1. Read `/input/case.json`, `/input/task.md` and, if present, `environment/resources.yaml`. Inventory supplied files recursively. Read the actual requested sources, including rendered figures/tables where needed.
2. Copy `case_id` exactly. Inspect the original `output_contract` before choosing fields or filenames. Preserve every required nested field, type, enum and path convention. The case contract overrides every default here.
3. Create `/app/work` and `/app/output`; initialize a contract-derived skeleton without inventing values:

```bash
python /skills/weekly-skill/scripts/figure_tools.py init-result \
  --case /input/case.json --output /app/output/result.json
```

If the helper cannot parse an unusual contract, construct its skeleton manually. `case_id` is always required. Empty/null values mean incomplete. Add `status` only if allowed; with `additionalProperties: false`, use only `case_id` plus contracted keys and put extra detail in companion files.
4. Establish a source-correct, editable SVG and genuine export group early; improve it only after the group exists. Suggested 900-second ceiling: contract and targeted source reading by 120 s; first complete artifact group by 330 s; scientific completion by 650 s; final checks by 820 s. Do not spend the budget on unbounded installation, repeated broad paper reading or ornamental variants.
5. Keep deterministic geometry, source data and scripts. Never invent scientific entities, values, units, evidence, human confirmation, software state, checks or benchmark scores.

Default companions, subject to the contract:

```text
/app/output/result.json
/app/output/figure.svg              # editable, layered primary source
/app/output/figure.png              # freshly rendered preview
/app/output/figure.pdf              # freshly rendered PDF
/app/output/figure_spec.json        # narrative, entities, relations, mappings, constraints
/app/output/provenance.json         # element-level evidence and input versions
/app/output/changes.json            # requested/actual changes and preservation
/app/output/layout_report.json      # new abstract geometry/mapping checks
/app/output/export_report.json      # actual export attempts and checks
/app/output/spec_validation.json    # identifier/evidence cross-check
/app/output/result_validation.json  # final contract/path check
/app/output/preservation_diff.json  # editable-SVG source edits
/app/output/redraw.py               # deterministic chart/abstract regeneration
/app/output/data_used.csv           # exact plotted rows when a chart is used
```

Record run limitations in `run_status.json` if the contract has no suitable field. A partial deliverable is preferable to a fabricated complete one.

## 2. Bind source identity before extracting content

Hash actual inputs and retain the manifest in work or provenance:

```bash
python /skills/weekly-skill/scripts/figure_tools.py hash \
  /input/case.json /input/task.md /input/materials \
  --json /app/work/input_manifest.json
```

Use the supplied PDF text/render/OCR/table tools. For a relevant PDF page, inspect the figure image, caption and associated results/methods; extracted text alone can miss direction, grouping and labels. For spreadsheets, inspect sheets, exact rows/columns, units and missing values. For an editable input, inspect its actual XML/object structure.

For `figure03`, establish **paper identity/version/hash → exact main Figure 3 and panel/PDF page → caption/body evidence → entity/relation IDs → final SVG element IDs**. Distinguish main Figure 3 from Extended Data/Supplementary Figure 3 and from a file merely named `figure03`. Record title/DOI only if verified in supplied material. Do not substitute a similar pathway, domain prior or visually estimated data.

Record source path, SHA-256, size and role. Every on-canvas scientific statement, entity, relation, scale and data series needs an exact locator such as `paper.pdf, p. 7, Fig. 3b, caption sentence 2` or `data.csv, rows 4-9, columns group/value`.

## 3. Extract the single-page argument before styling

Create `/app/work/figure_spec.json` and maintain a four-slot narrative ledger. Each slot has a concise statement, evidence locator, evidence strength and disposition:

| Slot | Extract | Usually show on canvas | Do not do |
|---|---|---|---|
| `question` | Knowledge gap or tested question, object and condition | One precise question or contrast | Replace the question with a broad topic/title |
| `method` | Only steps needed to understand the result | Ordered workflow, essential perturbation/measurement | Paste a full protocol or invent intermediate mechanisms |
| `results` | The one or two decisive observations, comparisons or values | Largest visual focus; actual data or source-bound mechanism | Show every panel, decorative pseudo-data or unsupported significance |
| `conclusion` | Supported answer with population/condition/boundary | One qualified take-home statement | Promote association to causation or a single experiment to a universal rule |

Use `evidence_strength`:

- `direct`: explicitly observed/stated in the cited source; preserve its conditions.
- `qualified`: supported only with an explicit limitation, condition or uncertainty visible with the claim.
- `inferred`: permitted only when the task/source allows inference; mark dashed and label `inferred`.
- Unsupported/contradictory: do not draw. Record the omission and uncertainty instead.

Add `caption_only` for necessary caveats/detail that do not fit, and `omitted` with a reason for tempting but unsupported or low-priority content. Do not hide a condition that changes the conclusion in caption-only material. Keep each panel to one main idea and normally no more than two short statements. Prefer the source's exact entity names, signs and units. Simplification may remove detail, not change direction, comparison, population or strength of evidence.

## 4. Set an unambiguous reading order and visual hierarchy

For a new graphical abstract, default to **A Research question → B Method → C Core result → D Conclusion**, left to right on one landscape page. These letters/arrows denote narrative order only; never let a connector between panels imply a biological causal relation. If the actual work order specifies another layout, follow it and label the order explicitly.

- Keep stable IDs `panel-question`, `panel-method`, `panel-results`, `panel-conclusion`; use `data-reading-index` or visible A-D labels.
- Give the core result the largest share (the supplied renderer uses about 37%); question/method/conclusion support it rather than competing with it.
- Use a short descriptive title, strong panel headings, generous whitespace and a restrained palette. Do not fill empty space with extra claims.
- Keep text as editable `<text>` and primary artwork as vectors. Use named layers such as `layer-panels`, `layer-statements`, `layer-containers`, `layer-relations`, `layer-entities`, `layer-chart`, `layer-relation-legend` and `layer-annotations`.
- Do not shrink text to solve crowding. Shorten/move detail, enlarge the canvas only if allowed, then regenerate and inspect at final display size.

The renderer is a stable starting layout, not a scientific judgement engine. Adjust explicit coordinates for the actual content; retain deterministic IDs and mapping records.

## 5. Preserve scientific entities, spatial relations and scale

Use the same `figure_spec.json` for evidence and geometry. See `references/graphical-abstract-spec.md` for fields.

- `activation`/`upregulation`: arrowhead; `inhibition`/`suppression`: perpendicular bar.
- `binding`/`association`: undirected solid line; `correlation`: undirected dashed line, explicitly non-causal.
- `sequence`: directed workflow order, not molecular activation.
- `inferred`: dashed arrow, only with permitted inference. Any direct relation marked `evidence_strength: inferred` is also dashed.
- Containment/complex membership: an enclosing labelled container with geometrically contained members, not an activation arrow.
- Keep parallel entities at the same hierarchy only when actually parallel. Preserve compartment, tissue/material/device/sample boundaries and upstream/downstream direction.

Define non-obvious marks in a legend and prefer direct labels where they reduce ambiguity. Use color-blind-aware colors plus labels, shapes, line styles or hatch patterns. Do not introduce stoichiometry, physical sizes, concentrations or spatial locations from visual intuition.

Add a scale bar only when the source supplies its value and the depicted object/image supports it; record its exact evidence and SVG ID. A diagram cannot acquire a real scale from an arbitrary line. Label schematic regions `schematic, not to scale`; do not apply that phrase to quantitative axes. Include units and required condition labels near the relevant result.

## 6. Map core data to honest visual channels

Use actual supplied source rows/columns, not numbers estimated from a bitmap. If digitization is explicitly requested and unavoidable, label values as digitized estimates with method and uncertainty; never pass them off as exact source data.

- Preserve category names/order, signs, units, axis definitions and missing values. `NA` is a gap, never zero.
- Do not smooth, normalize, aggregate, reorder, select a favorable subset or calculate significance/statistics unless requested and reproducible.
- Bars encode value by **length from a zero baseline**, with equal widths; do not use bar area or a truncated baseline. Match every legend swatch/label to exactly one series and its marks.
- Use direct value labels when useful, retaining source display precision. Do not add decimal places that imply greater precision.
- Show source-supplied uncertainty only; identify SD/SEM/CI exactly and never convert one to another without a requested, reproducible calculation.
- Record source file/hash, sheet/table, exact rows/columns, category order, units, missing-data policy, series style and `svg_element_ids` in `data_mappings`.
- Save `redraw.py` and `data_used.csv` (or the requested source tabular format). Assert row count, category/series order, units and NA count. Rerun in a clean directory and test that a disposable one-value change propagates; never deliver the synthetic modification.

For scatter plots, survival curves, images, multi-axis or other unsupported charts, use a deterministic custom SVG/Matplotlib path rather than distorting data to fit the simple bar renderer. For Matplotlib editable text, set `svg.fonttype = "none"` and `pdf.fonttype = 42`. Combine the chart and abstract as named vector groups, keeping every plotted mark mapped to data.

## 7A. Edit an existing source without destroying it

Classify the input first. **Source-preserving edit requirements override the four-panel default.**

- **SVG/XML:** copy the original to work and make targeted element-level edits. Retain canvas, viewBox, namespaces, IDs, groups, metadata, unrequested labels, styles and geometry. Do not flatten, trace or rebuild the whole figure for a small change.
- **Office/native diagram:** preserve and deliver the required native editable file, modify only targeted objects and render genuine PDF/PNG previews. A new SVG is not a substitute for required native editability.
- **Raster only:** any SVG is a reconstruction, not recovered original layers. Disclose this in `result.json`/`changes.json` as permitted.

Before editing, define an allowlist of target IDs and necessary root attributes. Record original/output hashes, before/after values or IDs, evidence and reason for every change. Render before/after previews when possible. Verify mechanically:

```bash
python /skills/weekly-skill/scripts/figure_tools.py diff-svg \
  /input/materials/original.svg /app/output/figure.svg \
  --allow-id label-target --allow-id edge-target \
  --json /app/output/preservation_diff.json
```

Authorize only genuine changes. Every detected change must map to `changes.json`; an empty unauthorized diff does not prove the scientific edit is correct.

## 7B. Generate a new four-panel abstract

For the supported statement + node/relation + simple categorical bar subset, use the deterministic renderer. Copy the final specification and exact chart CSV into output and preserve a runnable regeneration script.

```bash
python /skills/weekly-skill/scripts/graphical_abstract.py \
  /app/work/figure_spec.json --output /app/output/figure.svg \
  --report /app/output/layout_report.json

python /skills/weekly-skill/scripts/figure_tools.py check-spec \
  --spec /app/output/figure_spec.json --svg /app/output/figure.svg \
  --json /app/output/spec_validation.json
```

Resolve errors and warnings; inspect custom/dense routes visually. For a new standalone mechanism schematic without the full four-panel abstract, the optional `relationship_svg.py` and `references/relationship-spec.md` provide a smaller renderer. Neither renderer infers scientific content or replaces source-preserving editing.

## 8. Export freshly; audit independently of scientific review

Discover existing renderers/fonts once. Do not bypass a missing renderer with placeholders or stale files. The helper tries bounded CairoSVG/Inkscape/librsvg attempts in isolated directories, checks output and atomically installs passing files:

```bash
python /skills/weekly-skill/scripts/figure_tools.py export \
  /app/output/figure.svg --output-dir /app/output \
  --width-px 2400 --height-px 1350 --dpi 300 \
  --report /app/output/export_report.json
```

Use the actual requested width **and** height/physical dimensions; the example dimensions are not universal. The report separates `render_success`, `file_integrity_pass`, `editability_pass`, `dimensions_pass`, `dpi_pass`, `font_embedding_pass`, `color_space_pass`, `visual_inspection` and scientific checks. Unknown/null checks remain unresolved. `success` means basic export only, not scientific or full contract completion. If another renderer is used, write a separate audit with current hashes:

```bash
python /skills/weekly-skill/scripts/figure_tools.py audit \
  /app/output/figure.svg /app/output/figure.png /app/output/figure.pdf \
  --json /app/output/audit_report.json
```

Inspect the final PNG at full and intended display size and inspect PDF page/size/fonts with available tools. Verify all four narrative slots, reading order, entities, spatial/causal direction, source values, axes, legends, units, scale bars and evidence strength. Check clipping, overlap, blank output, tiny text, ambiguous endpoints, color/grayscale distinguishability and source preservation. Update inspection fields only after actually inspecting. A format audit never certifies meaning.

## 9. Close provenance and the exact result contract

Finalize specification, provenance, changes, preservation diff and export reports **after the last content edit**. Provenance maps key statements/elements/series to exact evidence, input versions and SVG IDs. Do not claim human confirmation that did not occur.

Update `result.json` last with exact `case_id`, all original contract fields, real output paths, sources/evidence, uncertainties, changes and verification outcomes as the schema permits. Use `completed` only when every required artifact and check passed; otherwise use the allowed partial/failed state and name exact limits. Validate finally:

```bash
python /skills/weekly-skill/scripts/figure_tools.py validate-result \
  --case /input/case.json --result /app/output/result.json \
  --output-dir /app/output --json /app/output/result_validation.json
```

Handle failures explicitly: missing material ≠ ambiguous entity ≠ contradictory evidence ≠ unavailable renderer. Identify the affected claim/artifact and deliver the remaining honest partial work. Resolve text overflow by content/layout revision, missing font by an allowed discovered fallback plus recheck, and failed export by recorded backend errors—not by renaming an SVG or inventing a check.

See `references/graphical-abstract-qa.md`, `references/scientific-qa.md` and `examples/minimal-invocation.md` for final review and a runnable synthetic example.
