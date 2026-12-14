# Source-bound Scientific Figures Skill

Version 2.0.0. This submission is a reusable Agent skill, not a set of prepared answers to the hidden evaluation cases.

## Purpose and trigger

Use the skill for source-grounded creation or editing of scientific mechanism diagrams, relationship schematics, experimental workflows and data-driven charts. It is designed for tasks that require editable SVG, genuine PNG/PDF previews, source-level evidence and a contract-complete `result.json`.

It does not choose statistical methods, create poster/cover artwork, write a manuscript or replace missing scientific evidence.

## Included resources

- `SKILL.md`: operating procedure, runtime contract, source-preserving edit rules and failure handling.
- `references/scientific-qa.md`: semantic, data, edit-preservation and export checklists.
- `scripts/figure_tools.py`: source hashing, contract-derived result initialization, JSON-contract/path validation, SVG preservation diffs, spec-to-SVG cross-checks, structural audits, and fresh atomic PNG/PDF export.
- `scripts/self_test.py`: synthetic positive and negative tests, including damaged files, invalid references, unauthorized edits, strict contracts and export dimensions.
- `scripts/relationship_svg.py`: deterministic, layered SVG generation from an evidence specification with explicit relation grammar and geometry/containment checks.
- `references/relationship-spec.md`: layout fields, supported relation types and renderer invocation.
- `examples/minimal-invocation.md`: a clearly labelled synthetic interface example.

## Dependencies and conditions

Python 3.10+ is required for the helper. Hashing, contract checks, SVG diffs, PNG CRC/DPI handling and structural audits use only the standard library. Export requires one actual SVG renderer: CairoSVG, Inkscape or librsvg (`rsvg-convert`). Pillow, when available, adds full PNG decode verification; DPI metadata is written without it. Poppler (`pdfinfo`, `pdffonts`) or pypdf adds independent PDF parsing, and Poppler adds font checks. No network access or private local file is required.

At evaluation the skill is installed under `/skills/weekly-skill`. In another installation, replace that prefix with the actual skill directory. Install an allowed renderer only if the environment lacks one, for example `python -m pip install cairosvg`; a missing renderer must be reported rather than bypassed.

## Invocation

Load the skill and provide the case materials and task contract. The Agent reads the actual inputs, writes temporary work under `/app/work` and final artifacts under `/app/output`. The helper commands are documented in `SKILL.md`; a synthetic example is in `examples/minimal-invocation.md`.

## Method and limitations

The workflow separates evidence extraction, relation modeling, visual encoding, deterministic rendering and verification. Scientific relations are reviewed against the sources; automated audits establish file integrity and editability only. Missing materials, contradictions and unavailable software produce explicit partial or failed states. Raster-only input cannot yield recovered original layers; any vector output is identified as a reconstruction.

## Maintenance

Keep the skill version and documentation synchronized with changes to the helper. After modification, run `python scripts/figure_tools.py --help` and `python scripts/self_test.py`. The self-test uses only synthetic temporary files and accepts either a verified real export or an honest missing-renderer failure. Do not add formal evaluation outputs or hidden-case-specific answers to this submission.
