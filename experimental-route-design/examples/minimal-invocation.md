# Synthetic minimal invocation (not an evaluation result)

`minimal_spec.json` uses invented components, streams and operations only to demonstrate the existing interface. It is not an experimental design, validation or official-case source.

For a real case, read actual `/input/case.json`, `/input/task.md`, materials and output contract. Work under `/app/work`, deliver under `/app/output`, and replace every synthetic label/locator with source evidence.

```text
Create or edit the requested figure from the actual sources. Preserve the output contract.
Deliver the main editable figure, genuine exports, provenance and result.json;
for an edit also deliver changes.json and a source diff. Do not invent missing content.
```

## Local renderer/export demonstration

From this skill directory, use one consistent temporary root:

```bash
mkdir -p /tmp/route-demo
cp examples/minimal_spec.json /tmp/route-demo/figure_spec.json
python scripts/relationship_svg.py /tmp/route-demo/figure_spec.json \
  --output /tmp/route-demo/figure.svg --report /tmp/route-demo/layout_report.json
python scripts/figure_tools.py export /tmp/route-demo/figure.svg \
  --output-dir /tmp/route-demo --width-px 1400 --height-px 810 --dpi 300 \
  --report /tmp/route-demo/export_report.json
```

On Windows, replace `/tmp/route-demo` with a writable temporary directory. The layout/export reports are conveniences, not extra delivery gates. If no renderer is available, export must fail honestly rather than produce placeholders.

The commands demonstrate only `figure_spec.json`, `figure.svg`, `figure.png` and `figure.pdf`; they do not fabricate a real-case provenance or result. A real run additionally writes `provenance.json` and contract-shaped `result.json`, and for edits `changes.json` plus the relevant diff. Optional route/spec/result checks are in `SKILL.md` and are not required for this minimal demonstration.

Directly inspect the rendered outputs. Use `completed` only after genuine exports and actual source-to-figure scientific/visual review succeed; disclose missing or contradictory evidence and use an allowed partial/failed state otherwise.
