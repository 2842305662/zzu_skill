# Synthetic minimal invocation (not an evaluation result)

This example demonstrates the interface only. Its biology is synthetic and must not be reused as source evidence.

## Example input

`/input/case.json`:

```json
{
  "case_id": "synthetic-demo-001",
  "output_contract": {
    "fields": ["editable_source", "exports", "sources", "status", "uncertainty", "changes"]
  },
  "request": "Create one editable relationship panel showing synthetic A activating synthetic B. The only evidence is demo.txt. Export SVG, PNG and PDF."
}
```

`/input/materials/demo.txt`:

```text
Synthetic A activates synthetic B. No magnitude or time course is specified.
```

## Agent invocation

Load `SKILL.md` with the case files and ask:

```text
Complete the scientific figure work order in /input/case.json using /input/task.md
and the supplied materials. Follow source-bound-scientific-figures, work in
/app/work, and leave all contracted deliverables in /app/output.
```

The Agent extracts one entity pair and one directed activation relation, records `demo.txt` as evidence, creates a layered SVG with an arrow from A to B, and performs real exports. It does not add a concentration, time point, downstream target or quantitative scale.

Helper invocation before and after drawing:

```bash
python /skills/weekly-skill/scripts/figure_tools.py init-result \
  --case /input/case.json --output /app/output/result.json

python /skills/weekly-skill/scripts/figure_tools.py export \
  /app/output/figure.svg --output-dir /app/output \
  --width-px 1200 --height-px 600 --dpi 300 \
  --report /app/output/export_report.json

python /skills/weekly-skill/scripts/figure_tools.py validate-result \
  --case /input/case.json --result /app/output/result.json \
  --output-dir /app/output --json /app/output/result_validation.json
```

## Illustrative output shape

The following is a synthetic example of the expected structure, not a claimed run or a formal test output:

```text
/app/output/result.json
/app/output/figure.svg
/app/output/figure.png
/app/output/figure.pdf
/app/output/figure_spec.json
/app/output/provenance.json
/app/output/changes.json
/app/output/export_report.json
/app/output/redraw.py
```

A purely illustrative `result.json` object would be:

```json
{
  "case_id": "synthetic-demo-001",
  "editable_source": "figure.svg",
  "exports": ["figure.png", "figure.pdf"],
  "sources": [{"path": "/input/materials/demo.txt", "locator": "sentence 1"}],
  "status": "partial",
  "uncertainty": "No magnitude or time course was supplied.",
  "changes": ["Created the synthetic A-to-B activation panel; no source edit was performed."]
}
```

Here `partial` is deliberate because this document is an interface example, not an actual completed run. In a real run, use `completed` only after all required files and checks pass. The output validator would resolve the three relative artifact paths under `/app/output` and reject missing files, a wrong `case_id`, or a status outside the actual contract enum.
