# Four-panel graphical-abstract specification

`scripts/graphical_abstract.py` is an optional accelerator for **new** abstracts containing concise evidence-backed statements, direct node-to-node scientific/workflow relations, at most one long-format categorical bar chart, and optional source-labelled scale bars. It does not infer science and must not replace source-preserving editing. Unsupported charts or layouts need deterministic custom SVG generation.

## Minimal structure

The complete runnable synthetic instance is `examples/synthetic_abstract.json`; its values come only from the adjacent synthetic CSV/source. Core fields:

```json
{
  "case_id": "actual-case-id",
  "title": "Short source-bound descriptive title",
  "canvas": {"width": 1600, "height": 900, "physical_width": "1600", "physical_height": "900"},
  "reading_order": ["question", "method", "results", "conclusion"],
  "panels": [
    {"id": "question", "statements": [{"text": "Exact scoped question", "evidence_locator": "file, page/sentence", "evidence_strength": "direct"}]},
    {"id": "method", "statements": [{"text": "Essential ordered method", "evidence_locator": "file, page/sentence", "evidence_strength": "direct"}]},
    {"id": "results", "statements": [{"text": "Decisive observed result with condition/unit", "evidence_locator": "file, rows/columns", "evidence_strength": "direct"}]},
    {"id": "conclusion", "statements": [{"text": "Bounded answer", "evidence_locator": "file, page/sentence", "evidence_strength": "qualified", "qualification": "exact boundary"}]}
  ],
  "entities": [],
  "relations": [],
  "containers": [],
  "scale_bars": [],
  "data_mappings": [],
  "caption_only": [],
  "omitted": []
}
```

Exactly four panels and that reading order are required by this focused renderer. Visible A–D labels and `data-reading-index` make narrative order explicit. Panel geometry is fixed and deterministic: the result receives about 37% of usable width. Use `heading` to replace a default panel heading only when clearer. `fill`/`stroke` are optional; the result has a stronger default border.

Every statement requires nonempty `text`, `evidence_locator` and `evidence_strength` (`direct`, `qualified`, or `inferred`). An inferred statement is visibly labelled; a qualification is appended only when supplied. Long/many statements and estimated overflow are reported, not silently solved by tiny fonts. `caption_only` and `omitted` document deliberate off-canvas decisions; neither is rendered.

## Entities and geometry

Coordinates are in each panel's local SVG viewBox units, relative to the panel origin. Keep the top 60 local units clear for the panel heading.

```json
{
  "id": "entity-receptor",
  "panel": "method",
  "label": "Exact source label",
  "type": "source entity type",
  "x": 25,
  "y": 180,
  "width": 110,
  "height": 70,
  "shape": "rect",
  "evidence_locator": "paper.pdf, p. 7, Fig. 3b"
}
```

Required geometry is `x`, `y`, `width`, `height`; `shape: "ellipse"` selects an ellipse. Optional `fill`, `stroke`, `radius` affect style only. IDs must be unique; final SVG shape IDs equal entity IDs and label IDs are `label-<entity-id>`. Out-of-panel geometry and missing labels/evidence fail; node overlap and estimated label overflow produce warnings requiring review.

Containers use the same local geometry plus `entity_ids`:

```json
{"id": "container-cell", "panel": "method", "label": "Cell", "x": 15, "y": 130, "width": 280, "height": 230, "entity_ids": ["entity-receptor"]}
```

Members must actually fit inside the container and belong to the same panel. A visually contained but undeclared entity fails, preventing geometry/semantics disagreement. Containers are membership/grouping, not causal arrows.

Relations reference entity IDs:

```json
{
  "id": "rel-1",
  "source_id": "entity-A",
  "target_id": "entity-B",
  "type": "activation",
  "svg_element_id": "edge-rel-1",
  "evidence_strength": "direct",
  "evidence_locator": "paper.pdf, p. 7, Fig. 3b and caption sentence 2",
  "label": "optional exact short label"
}
```

Supported grammar: `activation`/`upregulation` arrow; `inhibition`/`suppression` bar; `binding`/`association` undirected solid; `correlation` undirected dashed and non-causal; `sequence` workflow arrow; `inferred` dashed arrow. A relation with `evidence_strength: "inferred"` is dashed even if its base type is direct. Unknown endpoints/types fail rather than receiving a misleading arrow. Routes are direct boundary-to-boundary lines; inspect crossings and labels. Use a custom deterministic route for dense layouts.

## Long-format categorical bar chart

The chart reads a UTF-8/UTF-8-BOM CSV relative to the specification unless `data_file` is absolute. Default required columns are `category`, `series`, `value`; configure other names with `category_column`, `series_column`, `value_column`.

```csv
category,series,value,display_value,error
Control,control,2.0,2.0,
Treatment,treated,5.0,5.0,0.4
```

Do not include an `error` column unless the source supplies it. Configure `error_column` and exact `error_semantics` (for example `SD`, `SEM`, `95% CI`) together. Empty/NA/N/A/NaN/NULL values remain gaps labelled `NA`; they never become zero. Unknown/duplicate combinations, missing rows and nonnumeric/non-finite values fail. Use explicit source NA rows for genuine missing combinations.

Chart layout/mapping example:

```json
{
  "panel": "results",
  "x": 20,
  "y": 225,
  "width": 500,
  "height": 380,
  "data_file": "data_used.csv",
  "category_order": ["Control", "Treatment"],
  "series": [
    {"id": "control", "label": "Control", "color": "#0072B2", "pattern": "none"},
    {"id": "treated", "label": "Treatment", "color": "#D55E00", "pattern": "diagonal"}
  ],
  "axis_label": "Response (a.u.)",
  "unit": "a.u.",
  "display_value_column": "display_value"
}
```

`series[].id` must match the CSV series key. Patterns are `none`, `diagonal`, `cross`, `dots`; colour and pattern agree between legend and bars. `axis_label` and `unit` are required (`dimensionless` only when applicable). Optional `y_min`/`y_max` must contain the zero baseline and values; automatic ticks otherwise include zero, values and supplied symmetric errors.

Bars use length from zero, equal widths, preserved categories and source display strings. SVG mark IDs are `bar-<series-id>-<1-based-category-index>`; error and value IDs add the `error-`/`value-` prefixes. These IDs belong in top-level `data_mappings` with source/evidence, units and category order. `check-spec` verifies that declared IDs exist; the layout report lists actual marks, source hash, row count, values and missing count. Neither check proves correct source selection or statistics.

For scatter, continuous, survival, multi-axis or image data, do not coerce the data into bars. Generate the correct chart deterministically, embed it as editable vector groups in the final SVG, retain `redraw.py`/`data_used`, and apply the same evidence/export checks.

## Scale bars, notes and abbreviations

A scale bar requires `id`, `panel`, exact source `label`, local `x`, `y`, display `length`, and `evidence_locator`. Its display length is geometry only; no conversion or real scale is inferred. Unsourced/out-of-panel bars fail. Never add one to a schematic without source support.

`schematic_note` is rendered in the footer; use it to distinguish schematic space from quantitative axes. `abbreviations` is a list of `abbr`/`definition` pairs. Keep notes short and move long definitions to `caption_only`.

## Invocation and reports

```bash
python /skills/weekly-skill/scripts/graphical_abstract.py \
  /app/work/figure_spec.json --output /app/output/figure.svg \
  --report /app/output/layout_report.json

python /skills/weekly-skill/scripts/figure_tools.py check-spec \
  --spec /app/output/figure_spec.json --svg /app/output/figure.svg \
  --json /app/output/spec_validation.json
```

The same specification and data produce byte-identical SVG. The layout report separates errors/warnings and leaves scientific/visual checks null. Resolve all layout warnings, perform native source review and real PNG/PDF inspection, then finalize provenance and the original result contract.
