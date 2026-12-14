# Synthetic minimal invocation (not an evaluation result)

This runnable example demonstrates the interface only. Its entities and numbers are synthetic; never reuse them as scientific evidence. The source files are `synthetic_source.txt`, `synthetic_data.csv` and `synthetic_abstract.json` beside this document.

## Example case contract

An illustrative `/input/case.json` could contain:

```json
{
  "case_id": "synthetic-graphical-abstract-demo",
  "output_contract": {
    "type": "object",
    "additionalProperties": false,
    "required": ["editable_source", "exports", "sources", "status", "uncertainty", "changes"],
    "properties": {
      "editable_source": {"type": "string"},
      "exports": {"type": "array", "items": {"type": "string"}},
      "sources": {"type": "array"},
      "status": {"type": "string", "enum": ["partial", "completed", "failed"]},
      "uncertainty": {"type": "string"},
      "changes": {"type": "array", "items": {"type": "string"}}
    }
  },
  "request": "Create a single-page graphical abstract from the supplied synthetic source and CSV. Preserve question, method, core result and bounded conclusion. Export editable SVG, PNG and PDF."
}
```

The real case's `case_id`, contract and request always replace this illustration.

## Agent invocation

Load `SKILL.md` and ask:

```text
Complete the graphical_abstract work order in /input/case.json using
/input/task.md and the supplied original materials. Work under /app/work and
leave the editable source, genuine exports, evidence/change records and the
contract-complete /app/output/result.json. Do not invent missing evidence.
```

The Agent should extract the synthetic question and two-step workflow from the text, plot exactly the two CSV rows, keep the result visually prominent, and qualify the conclusion because neither mechanism nor significance is supplied. It must not add a physical scale, p-value, error bar, downstream entity or causal mechanism.

## Runnable renderer and verification

From the submission root, generate fresh artifacts in a temporary directory (not in the submitted resources):

```bash
python -B scripts/graphical_abstract.py examples/synthetic_abstract.json \
  --output /tmp/ga-example/figure.svg \
  --report /tmp/ga-example/layout_report.json

python -B scripts/figure_tools.py check-spec \
  --spec examples/synthetic_abstract.json \
  --svg /tmp/ga-example/figure.svg \
  --json /tmp/ga-example/spec_validation.json

python -B scripts/figure_tools.py export \
  /tmp/ga-example/figure.svg --output-dir /tmp/ga-example \
  --width-px 1600 --height-px 900 --dpi 300 \
  --report /tmp/ga-example/export_report.json
```

Running the first command twice with different output paths must produce byte-identical SVG. The report identifies `bar-response-1 = 2.0` and `bar-response-2 = 5.0`, with source CSV hash and no missing values. Export must either yield genuine, validated PNG/PDF or an honest missing-renderer failure; never substitute placeholders.

In an actual `/input` run, initialize and finally validate the original contract:

```bash
python -B /skills/weekly-skill/scripts/figure_tools.py init-result \
  --case /input/case.json --output /app/output/result.json

python -B /skills/weekly-skill/scripts/figure_tools.py validate-result \
  --case /input/case.json --result /app/output/result.json \
  --output-dir /app/output --json /app/output/result_validation.json
```

## Illustrative result shape

This object is documentation, **not a claimed run or prepared formal output**:

```json
{
  "case_id": "synthetic-graphical-abstract-demo",
  "editable_source": "figure.svg",
  "exports": ["figure.png", "figure.pdf"],
  "sources": [
    {"path": "examples/synthetic_source.txt", "locator": "sentences 1-3"},
    {"path": "examples/synthetic_data.csv", "locator": "rows 2-3"}
  ],
  "status": "partial",
  "uncertainty": "Synthetic example only; no mechanism, significance or physical scale is supplied.",
  "changes": ["Created the four-panel synthetic demonstration; no existing source figure was edited."]
}
```

`partial` is deliberate for this illustrative object. In a real run, use `completed` only when the actual required files, source review, visual review and export checks have passed. The final validator resolves artifact paths under `/app/output` and rejects a wrong ID, missing file, invalid enum or forbidden extra field.
