# Source-bound Graphical Abstract Skill

Version 3.0.0. A reusable Agent skill for the `graphical_abstract` work order—not prepared answers, a website, formal test outputs or a benchmark-score claim.

## What it adds

The skill turns actual papers, records, editable figures and source tables into a single-page **research question → method → core result → conclusion** narrative. It adds:

- a four-slot evidence ledger with `direct` / `qualified` / `inferred` strength and explicit `caption_only` / `omitted` decisions;
- stable A–D panel order with a larger result focus, named layers and selectable SVG text;
- explicit scientific entity, containment, direction, evidence-strength, unit and scale-bar rules;
- deterministic rendering of concise statements, mechanism/workflow schematics, source-labelled scale bars and simple categorical bar charts;
- actual CSV-to-mark mapping, zero-baseline bars, NA-as-gap handling, source display precision and colour-plus-pattern series encoding;
- source-preserving SVG/native-edit procedures, real PNG/PDF export checks, provenance and exact `output_contract` validation.

Scientific review remains native source-to-figure judgement. The tools do not certify biological meaning, statistical validity or visual quality merely because a file parses.

## Resources

- `SKILL.md`: complete runtime procedure, time checkpoints, work-order branches and failure handling.
- `references/graphical-abstract-spec.md`: renderer schema, geometry, visual grammar and chart CSV contract.
- `references/graphical-abstract-qa.md`: focused narrative, evidence, layout and reproducibility checklist.
- `references/scientific-qa.md`: reusable source/data/edit/export/result checklist.
- `scripts/graphical_abstract.py`: standard-library deterministic four-panel SVG renderer and geometry/data checks.
- `scripts/figure_tools.py`: hashing, contract-derived result initialization, nested contract/path validation, SVG preservation diff, spec/SVG cross-checks, structural audits and bounded atomic PNG/PDF export.
- `scripts/relationship_svg.py`, `references/relationship-spec.md`: optional standalone relationship-schematic accelerator.
- `scripts/self_test.py`: synthetic positive/negative tests, reproducibility, NA propagation, scale bars, inference marks, source edits, strict contracts and real-export-or-honest-failure behavior.
- `examples/`: clearly labelled synthetic source, source CSV, specification and invocation. These are interface examples only.

## Dependencies

Python 3.10+ is required. Abstract/SVG generation, hashing, CSV mapping, contract checks, SVG diffs, PNG CRC/DPI checks and structural audits use only the standard library.

Real PNG/PDF export requires an existing renderer: CairoSVG, Inkscape or librsvg (`rsvg-convert`). Pillow adds full PNG decode checks. Poppler (`pdfinfo`, `pdffonts`) or pypdf adds PDF parsing; Poppler adds font checks. No network or private file is required. If no renderer exists, report the limitation; never create placeholders. Install an allowed renderer only when appropriate, for example `python -m pip install cairosvg`.

At evaluation the skill is under `/skills/weekly-skill`; elsewhere replace that prefix with the actual installation directory.

## Invocation

Provide `/input/case.json`, `/input/task.md` and the original materials. The Agent reads the actual output contract, works under `/app/work`, and leaves final artifacts plus `result.json` under `/app/output`.

For the supported new-abstract subset:

```bash
python /skills/weekly-skill/scripts/graphical_abstract.py \
  /app/work/figure_spec.json --output /app/output/figure.svg \
  --report /app/output/layout_report.json
```

Then run `check-spec`, fresh `export` and `validate-result` as shown in `SKILL.md`. Existing editable inputs follow the source-preserving branch instead of being rebuilt. Complex charts use a deterministic custom path rather than forced bar encoding.

## Minimal synthetic example

From the submission root:

```bash
python scripts/graphical_abstract.py examples/synthetic_abstract.json \
  --output /tmp/ga-example/figure.svg --report /tmp/ga-example/layout_report.json
```

The example plots only `examples/synthetic_data.csv`, cites only `examples/synthetic_source.txt`, and deliberately claims no real mechanism, physical scale or significance. See `examples/minimal-invocation.md` for the case/result interface and full verification commands. No generated example binaries are included in the submission.

## Self-test and maintenance

```bash
python -B scripts/self_test.py
```

The test uses temporary synthetic files. Export tests pass either with verified genuine outputs or an explicitly reported missing-renderer failure; the latter does not imply that an evaluation case requiring exports can be marked complete. After changes, also run `python -B scripts/figure_tools.py --help` and compile the scripts without writing bytecode caches.

Limits: the focused renderer supports one long-format categorical bar chart and direct node-to-node relations. It does not infer a narrative, recover layers from raster input, perform statistics, digitize charts, guarantee font availability or replace visual/scientific inspection. Keep version, docs, examples and tests synchronized; never add hidden-case answers.
