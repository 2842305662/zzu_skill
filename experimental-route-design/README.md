# Apparatus and Technical Route Skill

Lightweight v3 for source-grounded apparatus diagrams, numbered workflows and technical roadmaps. It keeps the v1 scripts and contains no prepared official-case answers.

## Main flow

1. Read the actual case, task, materials and output contract.
2. Write a minimal source-evidenced entity → port → relation/flow → step/stage spec.
3. Prefer `relationship_svg.py` for a new figure, or write SVG directly when that is simpler. Preserve existing editable sources structurally.
4. Export real SVG/PNG/PDF early, directly inspect the rendered figure for scientific meaning and visual defects, then refine.
5. Finish provenance and the exact contract-shaped `result.json`. For edits also record `changes.json` and a source diff.

Core delivery is only the main figure, genuine exports, result, provenance, and edit changes/diff when editing. Route lint, layout/spec/audit reports and other advanced checks are optional enhancements: record failures and continue with another existing tool or manual correction. They must not block basic artifacts. If a genuinely required export cannot be made, disclose the honest partial/failed state instead of creating placeholders.

## Existing resources

- `SKILL.md`: the direct operating procedure.
- `references/relationship-spec.md`: renderer geometry, ports, routes and relation grammar.
- `references/scientific-qa.md`: optional expanded source, science, editability and export checklist.
- `scripts/relationship_svg.py`: deterministic layered SVG renderer; it does not infer connections.
- `scripts/figure_tools.py`: result initialization/validation, exports, integrity audits, spec checks and SVG diffs.
- `scripts/check_route.py`: optional route/interface/numbering/dependency lint.
- `scripts/self_test.py`: the unchanged 31-test synthetic regression suite.
- `examples/minimal-invocation.md`, `examples/minimal_spec.json`: synthetic interface demonstration only.

## Requirements and paths

Python 3.10+. Structural tools use the standard library. Real export requires an available CairoSVG, Inkscape or librsvg renderer. No network is needed. At evaluation, inputs are under `/input`, work under `/app/work`, outputs under `/app/output`, and this skill is installed at `/skills/weekly-skill`; elsewhere substitute the actual paths.

Minimal new-diagram commands:

```bash
python /skills/weekly-skill/scripts/relationship_svg.py /app/work/figure_spec.json \
  --output /app/output/figure.svg --report /app/work/layout_report.json
python /skills/weekly-skill/scripts/figure_tools.py export /app/output/figure.svg \
  --output-dir /app/output --width-px 2400 --dpi 300 --report /app/work/export_report.json
```

Actual contract filenames and dimensions take precedence. Write provenance/result, and use `changes.json` plus a preservation diff for edits. Copy the work spec to output only when the contract requests it. Optional validation commands are listed in `SKILL.md`; none is a prerequisite for drawing or exporting.

## Limits and maintenance

Tools check structure and file integrity, not experimental merit. Missing interfaces, ambiguous flow/order, contradictions and raster-only reconstruction must be disclosed. Never invent equipment, connections, conditions, direction, numbering or dependencies.

After maintenance run `python scripts/self_test.py` and `python scripts/figure_tools.py --help`. Tests use only synthetic temporary data and no official cases.
