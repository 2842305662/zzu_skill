# Synthetic minimal invocation — not an evaluation result

This example demonstrates the complete interface using four invented values. It is not scientific evidence and must not be reused in a formal case.

## Inputs

The `examples/synthetic/` directory contains:

- `case.json`: `case_id = synthetic-chart-001` and a strict illustrative output contract;
- `source_data.csv`: two conditions × two series, with raw `response`, `sd`, `n` and original `source_row` identifiers;
- `chart_spec.json`: exact field mapping, category/series order, axis unit, SD meaning and per-mark n;
- `style.json`: exact-series color overrides and numeric-label formatting.

## Agent invocation

```text
Load source-value-chart and complete the workorder in /input/case.json using
/input/task.md and the actual supplied materials. Work in /app/work, deliver
editable source, genuine exports, row/field mappings and all contracted files
under /app/output. Do not infer missing scientific meaning.
```

## Runnable local example

From the skill root:

```bash
mkdir -p /tmp/source-value-demo

python scripts/chart_svg.py render \
  --spec examples/synthetic/chart_spec.json \
  --data examples/synthetic/source_data.csv \
  --style examples/synthetic/style.json \
  --output /tmp/source-value-demo/figure.svg \
  --mapping /tmp/source-value-demo/data_mapping.json \
  --style-output /tmp/source-value-demo/style_used.json

cp scripts/chart_svg.py /tmp/source-value-demo/redraw.py

python /tmp/source-value-demo/redraw.py audit \
  --spec examples/synthetic/chart_spec.json \
  --data examples/synthetic/source_data.csv \
  --style examples/synthetic/style.json \
  --svg /tmp/source-value-demo/figure.svg \
  --mapping /tmp/source-value-demo/data_mapping.json \
  --report /tmp/source-value-demo/chart_validation.json

python scripts/figure_tools.py export \
  /tmp/source-value-demo/figure.svg --output-dir /tmp/source-value-demo \
  --width-px 1000 --height-px 650 --dpi 300 \
  --report /tmp/source-value-demo/export_report.json
```

On Windows, use a writable temporary directory and a native copy command in place of `mkdir -p`/`cp`. Export succeeds only if an actual supported renderer is installed; otherwise retain the SVG/mapping and report the export limitation.

## What to inspect

`data_mapping.json` maps, for example, synthetic CSV line 2 / original row 7 / `response = 1.2` to `map-0001` and `mark-0001`. `reverse_mappings["mark-0001"]` returns `map-0001`. The same record links the SD field to `error-0001`, value label to `value-0001`, and sample size to `n-0001`. The series table connects `Set A` to its exact color, legend ID and both member marks.

The SVG contains grouped vector rectangles, error lines and selectable text. The axis reads `Response (a.u.)`; the note identifies source-supplied SD and n. The audit requires an exact deterministic redraw from current data/spec/style. Changing the CSV without rebuilding, or changing a legend color independently, fails.

## Illustrative output shape

The following is a documentation example, not a claimed run or formal test output:

```text
result.json
figure.svg
figure.png
figure.pdf
chart_spec.json
data_used.csv
data_mapping.json
style.json
style_used.json
redraw.py
chart_validation.json
provenance.json
changes.json
export_report.json
result_validation.json
```

A contract-compatible illustrative result is:

```json
{
  "case_id": "synthetic-chart-001",
  "editable_source": "figure.svg",
  "exports": ["figure.png", "figure.pdf"],
  "sources": [{"path": "data_used.csv", "rows": "2-5", "hash_recorded_in": "data_mapping.json"}],
  "status": "partial",
  "uncertainty": "Synthetic interface example only; scientific and visual review are not claimed here.",
  "changes": ["Created grouped bars from four supplied synthetic rows; no existing source was edited."]
}
```

`partial` is deliberate because this document does not certify an actual run. A real `completed` result requires genuine current exports, mapping/redraw checks, source review, visual inspection and final `validate-result` success against the original case contract.
