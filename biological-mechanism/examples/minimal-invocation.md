# Synthetic minimal invocation (not an evaluation result)

The included `minimal_spec.json` uses invented entities solely to demonstrate the interface. It is not biological evidence and must not be reused in an official case.

## Input and call

Load `SKILL.md` with actual `/input/case.json`, `/input/task.md` and source materials, then request:

```text
Complete the biological mechanism/pathway work order using the actual sources.
Preserve the original output contract, work in /app/work, and deliver editable
source, genuine exports, evidence/change records and result.json in /app/output.
```

For a local interface demonstration only, copy `minimal_spec.json` to a temporary work directory and run:

```bash
python scripts/relationship_svg.py examples/minimal_spec.json \
  --output /tmp/bio-demo/figure.svg --report /tmp/bio-demo/layout_report.json
python scripts/check_mechanism.py examples/minimal_spec.json \
  --json /tmp/bio-demo/mechanism_validation.json
python scripts/figure_tools.py check-spec \
  --spec examples/minimal_spec.json --svg /tmp/bio-demo/figure.svg \
  --json /tmp/bio-demo/spec_validation.json
python scripts/figure_tools.py export /tmp/bio-demo/figure.svg \
  --output-dir /tmp/bio-demo --width-px 1200 --height-px 790 --dpi 300 \
  --report /tmp/bio-demo/export_report.json
```

On Windows, replace `/tmp/bio-demo` with a writable temporary directory. If no renderer is available, the export command must fail honestly rather than create placeholder files.

## Illustrative output shape

```text
result.json
figure.svg                 # selectable text and named layers
figure.png
figure.pdf
figure_spec.json
provenance.json
changes.json
layout_report.json
mechanism_validation.json
spec_validation.json
export_report.json
result_validation.json
```

The example specification demonstrates a transmembrane synthetic receptor, cytosolic/nuclear compartments, activation, phosphorylation, translocation and an explicitly routed negative feedback edge. It deliberately contains no expression values, residues, accession numbers or quantitative scale. A real case must replace every synthetic label and `synthetic specification` locator with actual source-derived content.

A real `result.json` must copy the actual `case_id`, preserve all contracted fields and use `completed` only after source-to-figure scientific review, rendered inspection, exports and contract checks all pass. The example document itself is not a claimed run and supplies no official answer.
