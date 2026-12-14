# Biological Mechanism Pathway Skill

Version 3.0.0. A reusable Agent skill for source-grounded biological mechanism/pathway creation and source-preserving figure editing. This is not a prepared answer to any official case.

## What it adds

- Enforces the main **Figure 3 / figure03** chain from supplied paper version and exact panel through entity/relation IDs to SVG elements.
- Separates genes, transcripts, proteins, complexes, families, cells and compartments; preserves source nomenclature and exposes ambiguity.
- Distinguishes activation, inhibition, binding, recruitment, catalysis, named modifications, transport and non-causal correlation/inference.
- Checks compartment membership and transmembrane geometry, explicit feedback routes, relation evidence, legends and source data mappings.
- Produces layered editable SVG, real PNG/PDF exports, source/change records and a result validated against the actual case contract.

## Resources

- `SKILL.md`: complete runtime workflow, evidence/naming/semantic rules, editing, export and failure handling.
- `references/relationship-spec.md`: geometry, compartments/membranes, ports, routes and supported visual grammar.
- `references/scientific-qa.md`: final biological, visual, provenance, preservation and export checklist.
- `scripts/relationship_svg.py`: deterministic layered renderer with explicit relation grammar and geometry checks; it does not infer science.
- `scripts/check_mechanism.py`: conservative semantic-completeness lint for direction, evidence, entity kinds, containers and feedback declarations.
- `scripts/figure_tools.py`: hashing, contract initialization/validation, spec/SVG cross-checks, source-preservation diffs, integrity audits and atomic exports.
- `scripts/self_test.py`: synthetic positive/negative tests for biological grammar, membranes, invalid directions, damaged artifacts, strict contracts and exports.
- `examples/minimal-invocation.md`, `examples/minimal_spec.json`: synthetic interface example only.

## Requirements

Python 3.10+. Hashing, contract checks, lints, SVG diffs and audits use the standard library. Genuine export needs an available renderer: CairoSVG, Inkscape or librsvg (`rsvg-convert`). Pillow adds full PNG decode verification; Poppler or pypdf adds PDF parsing, and Poppler adds font inspection. No network or private local resource is required. If no renderer exists, report the failed/partial export honestly; do not create placeholders.

The evaluation installation prefix is `/skills/weekly-skill`. Elsewhere, replace that prefix with the actual directory. An allowed renderer may be installed if needed, for example `python -m pip install cairosvg`, but unbounded installation is discouraged.

## Invocation

Load `SKILL.md`, supply `/input/case.json`, `/input/task.md` and all original materials. Work under `/app/work`; deliver under `/app/output`. A typical new-figure command sequence is:

```bash
python /skills/weekly-skill/scripts/relationship_svg.py /app/work/figure_spec.json \
  --output /app/output/figure.svg --report /app/output/layout_report.json
python /skills/weekly-skill/scripts/check_mechanism.py /app/output/figure_spec.json \
  --json /app/output/mechanism_validation.json
python /skills/weekly-skill/scripts/figure_tools.py check-spec \
  --spec /app/output/figure_spec.json --svg /app/output/figure.svg \
  --json /app/output/spec_validation.json
python /skills/weekly-skill/scripts/figure_tools.py export /app/output/figure.svg \
  --output-dir /app/output --width-px 2400 --dpi 300 --report /app/output/export_report.json
python /skills/weekly-skill/scripts/figure_tools.py validate-result \
  --case /input/case.json --result /app/output/result.json --output-dir /app/output \
  --json /app/output/result_validation.json
```

The actual output contract overrides filenames and fields. Existing editable sources must be edited structurally, not replaced by a newly drawn approximation.

## Limits and maintenance

Automated checks prove structure and completeness, not biological correctness. Scientific fidelity and rendered appearance require source-to-figure review. Missing source evidence, ambiguous names/directions, contradictory materials and unavailable software produce explicit uncertainty or partial/failed status. Raster-only input cannot recover original layers.

After maintenance, run `python scripts/self_test.py` and `python scripts/figure_tools.py --help`. Tests use only synthetic temporary data and never official cases.
