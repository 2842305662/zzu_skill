# Source-Value Scientific Chart Skill

Version 1.0.0. A reusable Agent skill for scientific source-value charts and source-preserving figure edits, not prepared answers to evaluation cases.

## What it adds

- Deterministic grouped bar, line and scatter SVG from actual CSV values.
- Bidirectional **source field + physical/original row ↔ SVG mark/error/value/n ID** mapping, including exact geometry and axis encoders.
- One shared series-encoding table for plot and legend; exact-label style overrides reject typos.
- Explicit axis units, zero-baseline bars, source-defined SD/SEM/CI/other error meaning and per-mark sample sizes.
- Reusable JSON style configuration and a standalone `redraw.py` delivery path.
- Exact-redraw audits that reject stale data/spec/style/SVG/mapping combinations.
- Targeted, allowlisted SVG text/attribute edits with before/after records and structural preservation diffs.
- Retained relationship-schematic core for primary-paper Figure 3 workorders.
- Genuine atomic PNG/PDF export, file/editability checks and original-contract `result.json` validation.

## Included resources

| Path | Purpose |
|---|---|
| `SKILL.md` | Agent operating procedure, runtime contract and failure handling |
| `scripts/chart_svg.py` | Source-value renderer, mapping writer and exact-redraw auditor |
| `scripts/svg_edit.py` | Non-in-place targeted SVG edits with change evidence |
| `scripts/figure_tools.py` | Tested hashing, contract, SVG diff/spec, PNG/PDF audit and export core |
| `scripts/relationship_svg.py` | Tested deterministic layered relationship renderer |
| `scripts/self_test.py` | Synthetic positive/negative end-to-end tests |
| `references/chart-spec.md` | Chart fields, style, mapping anatomy, invocation and limits |
| `references/default_style.json` | Reusable publication-oriented default style |
| `references/scientific-qa.md` | Scientific, mapping, preservation, export and contract checklist |
| `references/relationship-spec.md` | Relationship layout and visual grammar |
| `examples/synthetic/` | Clearly labelled minimal synthetic CSV, spec, style and case contract |
| `examples/minimal-invocation.md` | Runnable interface walkthrough and illustrative result shape |

## Dependencies and environment

Python 3.10+ is required. Chart generation, mapping, editing, hashing, structural diffs, contract checks and audits use only the Python standard library. Real PNG/PDF export requires one renderer: CairoSVG, Inkscape or librsvg (`rsvg-convert`). Pillow adds full PNG decode verification; Poppler (`pdfinfo`, `pdffonts`) or pypdf adds PDF parsing, and Poppler adds font checks. If an allowed renderer is absent, report a partial result rather than fabricating an export.

At evaluation the skill is installed at `/skills/weekly-skill`; elsewhere replace that prefix with the actual path. No network, private file or pre-extracted answer layer is required. Use only the fonts and tools actually available in the runtime.

## Quick start

From the skill root:

```bash
python scripts/chart_svg.py render \
  --spec examples/synthetic/chart_spec.json \
  --data examples/synthetic/source_data.csv \
  --style examples/synthetic/style.json \
  --output /tmp/source-value-demo/figure.svg \
  --mapping /tmp/source-value-demo/data_mapping.json \
  --style-output /tmp/source-value-demo/style_used.json

python scripts/chart_svg.py audit \
  --spec examples/synthetic/chart_spec.json \
  --data examples/synthetic/source_data.csv \
  --style examples/synthetic/style.json \
  --svg /tmp/source-value-demo/figure.svg \
  --mapping /tmp/source-value-demo/data_mapping.json \
  --report /tmp/source-value-demo/chart_validation.json
```

These files are a synthetic interface example, not a scientific result. In an actual case, read `/input/case.json`, use the supplied materials, work under `/app/work`, and leave final deliverables and `result.json` under `/app/output`. `SKILL.md` gives the full procedure.

## Verification

```bash
python -B scripts/self_test.py
python scripts/chart_svg.py --help
python scripts/svg_edit.py --help
python scripts/figure_tools.py --help
```

The self-test uses temporary synthetic data only. It checks independent bar/error geometry, row/field/SVG forward and reverse lookups, legend consistency, editable text, one-value redraw propagation, stale/tampered/missing-column rejection, numeric/asymmetric-error lines, source-preserving edits, relationship rendering, genuine exports when a renderer exists, and strict result-contract validation.

## Scope and limitations

The generic chart renderer supports linear grouped bar, line and scatter charts. It does not choose statistical methods, compute significance, infer error definitions, aggregate replicates, recover layers from raster images, or silently handle log axes, heatmaps, box plots and Office-native chart edits. Those require reviewed task-specific implementations while preserving the same evidence and delivery discipline. Automated checks do not certify scientific meaning or appearance; the Agent must inspect actual sources and final renders.
