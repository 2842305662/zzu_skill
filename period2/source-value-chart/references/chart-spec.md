# Source-value chart specification

`scripts/chart_svg.py` is a standard-library, deterministic renderer for new grouped **bar**, **line** and **scatter** charts. It creates layered SVG with editable `<text>` and a machine-readable two-way source mapping. It does not infer statistics or scientific meaning.

## Minimal specification

```json
{
  "case_id": "actual-case-id",
  "chart_type": "bar",
  "title": "Exact scientific title",
  "source": {
    "file": "original supplied workbook/table",
    "sha256": "verified SHA-256",
    "sheet": "actual sheet",
    "table": "actual table/range",
    "row_number_semantics": "source_row contains original worksheet row numbers"
  },
  "data": {
    "x_column": "condition",
    "series_column": "treatment",
    "y_column": "mean_response",
    "error_column": "sd",
    "n_column": "n",
    "source_row_column": "source_row"
  },
  "x_axis": {"label": "Condition", "unit": "", "type": "category"},
  "y_axis": {"label": "Response", "unit": "a.u.", "scale": "linear"},
  "category_order": ["Control", "Treatment"],
  "series_order": ["Cohort A", "Cohort B"],
  "error": {"kind": "SD", "description": "source-supplied standard deviation"},
  "sample_size": {"meaning": "source-defined biological replicates"},
  "show_values": true,
  "show_n": true,
  "note": "Any source-required qualification"
}
```

A runnable, explicitly synthetic version is in `examples/synthetic/chart_spec.json`. The example's `source` declarations are descriptive; in a real run verify and record original hashes separately with `figure_tools.py hash`.

## Data fields

| Field | Required | Meaning |
|---|---|---|
| `x_column` | yes | Exact CSV header used for category or numeric x values |
| `y_column` | yes | Exact CSV header used for mark value/position |
| `series_column` | no | Exact header used for series; without it, set `series_label` or the y-column name is used |
| `error_column` | no | Symmetric error **distance**, in the same unit as y |
| `error_low_column`, `error_high_column` | no | Lower/upper distances subtracted from/added to y; must be supplied together |
| `n_column` | no | Nonnegative integer sample size; displayed per mark when `show_n` is true |
| `source_row_column` | recommended for extracted data | Original sheet/table row identifier; retained in every mapping |

The CSV must be UTF-8/UTF-8-BOM with one unique header row and a consistent field count. Blank physical lines are skipped. Quoted multiline cells are supported and mapped to physical line start/end. Missing or nonfinite x/y/error/n values fail. Extra unplotted columns remain visible in the mapping's source header but are not silently encoded.

`category_order` and `series_order` are optional. If present, they must contain each observed exact label once; otherwise first-appearance order is used. Line segments connect points in source row order within each series; no implicit x-sorting occurs. Bar charts reject duplicate category/series pairs. No aggregation, smoothing or normalization is performed.

## Axes and errors

- Bar x axes are categorical. Line/scatter x axes can be `number` (default) or `category`.
- Only linear axes are supported. Auto domains use readable ticks; bars include zero. Positive and negative values are retained.
- Optional `x_axis.min/max` and `y_axis.min/max` must be finite, ordered and include every value and error endpoint. Bar domains must include zero. Clipping fails instead of producing a misleading figure.
- `unit` is kept separate from `label`; the SVG label is rendered as `Label (unit)` when nonempty.
- Error columns contain distances, not lower/upper endpoint coordinates. `error.kind` is mandatory whenever errors are plotted because SD, SEM, CI and other intervals are not interchangeable.
- The renderer checks syntax and mapping only. The Agent must confirm from the source that the supplied error definition, n meaning, chart type and summary values are appropriate.

## Style configuration

`references/default_style.json` documents every supported default. Pass a partial JSON override via `--style`; nested objects are merged with defaults.

- `canvas`: viewBox width/height, physical width/height and background.
- `font`: family fallback list and title/axis/tick/legend/annotation sizes.
- `layout`: plot margins. Increase them for long labels rather than allowing clipping.
- `axis`: stroke, width, approximate tick count, grid and grid color.
- `series`: palette, marker cycle, dash cycle, line width, marker size, bar opacity and exact-label `overrides`.
- `labels`: `value_decimals` (`null` preserves raw y strings) and `x_rotation` (`null` applies a simple automatic long-category rotation).

Example exact-series override:

```json
{
  "series": {
    "overrides": {
      "Control": {"color": "#0072B2", "marker": "circle", "dash": ""},
      "Treatment": {"color": "#D55E00", "marker": "square", "dash": "7 4"}
    }
  },
  "labels": {"value_decimals": 2}
}
```

Unknown override labels fail. Plot marks and legend glyphs are generated from the same resolved series table, preventing an independent legend style from drifting. The font list is a preference, not evidence that a font exists; inspect actual rendered CJK labels and PDF font checks.

## Render and verify

```bash
python scripts/chart_svg.py render \
  --spec examples/synthetic/chart_spec.json \
  --data examples/synthetic/source_data.csv \
  --style examples/synthetic/style.json \
  --output /tmp/chart-demo/figure.svg \
  --mapping /tmp/chart-demo/data_mapping.json \
  --style-output /tmp/chart-demo/style_used.json

python scripts/chart_svg.py audit \
  --spec examples/synthetic/chart_spec.json \
  --data examples/synthetic/source_data.csv \
  --style examples/synthetic/style.json \
  --svg /tmp/chart-demo/figure.svg \
  --mapping /tmp/chart-demo/data_mapping.json \
  --report /tmp/chart-demo/chart_validation.json
```

For final delivery, copy `chart_svg.py` as `redraw.py` beside the spec, data and style and use relative paths. Audit regenerates the expected SVG and mapping from current inputs and requires exact equality, so stale exports, edited data, changed styles and SVG/legend tampering cannot silently pass.

## Mapping anatomy

Each `forward_mappings[]` record contains:

```json
{
  "mapping_id": "map-0001",
  "source": {
    "file": "data_used.csv",
    "sha256": "actual hash",
    "csv_line_start": 2,
    "csv_line_end": 2,
    "original_row": "17",
    "fields": {
      "x": {"column": "condition", "raw": "Control"},
      "y": {"column": "mean_response", "raw": "1.2"},
      "series": {"column": "treatment", "raw": "Cohort A"},
      "error_symmetric": {"column": "sd", "raw": "0.1"},
      "sample_size": {"column": "n", "raw": "6"}
    }
  },
  "parsed": {"series": "Cohort A", "x": "Control", "y": 1.2, "error_low": 0.1, "error_high": 0.1, "n": 6},
  "svg": {
    "mark_id": "mark-0001",
    "error_id": "error-0001",
    "value_text_id": "value-0001",
    "n_text_id": "n-0001",
    "geometry": {"type": "rect", "x": 0, "y": 0, "width": 10, "height": 20}
  }
}
```

The numbers above illustrate structure only, not a scientific result. `reverse_mappings` resolves every associated SVG ID to its mapping ID; `source_row_index` resolves `csv-line:N` and, when supplied, `original-row:N` to mapping IDs. `axes.plot_box`, domains and `y_encoder` allow independent geometry checks. `series[]` links exact labels, colors, markers, dashes, legend IDs and all member mark IDs.

## Deliberate limits

The generic renderer does not implement log/symlog axes, box/violin plots, heatmaps, pie charts, significance calculations, automatic panel composition or Office chart editing. For those, use a reviewed deterministic script/native edit and preserve the same mapping, export and result-contract discipline. It does not verify visual aesthetics or biological truth. Inspect final rendered output and sources independently.
