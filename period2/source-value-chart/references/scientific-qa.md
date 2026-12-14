# Final scientific and delivery checklist

Run after the last content edit. Record failures and unknowns; wording cannot convert them into passes.

## Source identity and scientific fidelity

- [ ] `case_id`, requested operation, target figure/panel, source version and hashes match the actual case.
- [ ] Scientific entity labels, spelling, capitalization and requested annotations match the source/task.
- [ ] Figure 3 work used the primary paper's actual main Figure 3, caption and associated text, not Extended Data/Supplementary Figure 3.
- [ ] Every relationship has source, target, type, direction and a precise evidence locator.
- [ ] Activation, inhibition, binding, containment, sequence and correlation are not interchanged; grouping is not an unsupported causal edge.
- [ ] No extra gene, protein, concentration, time point, unit, numerical value or causal step came from domain priors.
- [ ] Direct evidence and inference are distinguished; contradictions and missing evidence are disclosed.
- [ ] Paper/panel → evidence → entity/relation → final SVG IDs form a complete chain where applicable.
- [ ] Schematic geometry does not imply unsupported scale, stoichiometry or physical location.

## Source values and two-way mapping

- [ ] Actual supplied rows/columns were used, never pixel estimates or invented data.
- [ ] `data_used.csv` preserves exact raw values, signs, labels, order and required original row identifiers.
- [ ] Every plotted mark has a forward source record: file/hash, physical CSV lines and/or original row, exact x/y/series/error/n fields.
- [ ] Every source row resolves to its mapping IDs and every mark/error/value/n SVG ID resolves back to its source mapping.
- [ ] `data_mapping.json` has the same case/data/spec/style version as the final SVG; `chart_svg.py audit` passed.
- [ ] Bar heights, point positions and error endpoints were independently checked against axis domains and source values.
- [ ] No unrequested aggregation, smoothing, normalization, sorting, missing-value replacement or clipping occurred.
- [ ] A clean-directory redraw passed. A disposable one-value change propagated to the intended mark; modified synthetic data were not delivered.

## Axes, legend, errors and sample size

- [ ] Axis labels, units, scale and tick magnitude match the source; bar baseline includes zero.
- [ ] Category and series labels/order are exact; explicit axis limits do not clip values or errors.
- [ ] Each series has exactly one intended legend entry and identical label/color/marker/dash in plot and legend.
- [ ] Error bars use the supplied distances/endpoints correctly and their SD/SEM/CI/other meaning is source-supported and visible.
- [ ] Sample sizes and their biological/technical meaning are source-supported, consistent with the caption and shown as requested.
- [ ] Significance marks, if any, are copied from evidence rather than calculated or inferred by this skill.
- [ ] Non-obvious abbreviations, line endings, shapes and colors are defined by a legend or direct label.

## Source-preserving edits

- [ ] Original input remains byte-identical and its SHA-256 is recorded.
- [ ] Editable input was edited structurally rather than flattened or wholly recreated.
- [ ] Canvas, viewBox, namespaces, IDs, layers, metadata and unrelated content were preserved.
- [ ] Every operation has target ID, reason/evidence and before/after value; any necessary geometry change was recalculated from data.
- [ ] `diff-svg` used a minimal allowlist; all added/removed/changed IDs and root attributes map to `changes.json`.
- [ ] Unknown IDs, no-op edits, nested-text destruction and unauthorized diffs were not waived.
- [ ] Before/after previews were inspected when renderable. Raster-only reconstruction is not described as recovered layers.

## Editability, style and appearance

- [ ] SVG contains real vector shapes, selectable `<text>`, meaningful layer groups and unique IDs; no full-figure embedded raster.
- [ ] Text is not clipped or converted to paths in the editable SVG.
- [ ] `style.json`/`style_used.json` captures canvas, fonts, sizes, margins, palette, markers, dashes and line widths; exact-series overrides contain no typo.
- [ ] Chinese and special-character labels render without tofu/garbling; actual font availability was checked rather than inferred from fallback names.
- [ ] Labels, error bars, legend and connectors do not collide; text/lines remain legible at final physical size.
- [ ] Category encoding remains distinguishable under common color-vision deficiencies or has redundant markers/labels.

## Genuine exports and current evidence

- [ ] SVG parses as XML and has the expected physical canvas/viewBox.
- [ ] PNG/PDF were freshly produced by an actual renderer; signatures, parsing and nonzero size pass.
- [ ] PNG pixel dimensions, requested DPI metadata and PDF page size meet the task.
- [ ] Color mode/space and PDF font embedding were checked with actual tools when required; unavailable checks remain unknown.
- [ ] Renderer/backend, parameters, warnings and failures are recorded; rendering, integrity, editability, dimension and DPI fields are distinct.
- [ ] Current SVG/PNG/PDF hashes and run report agree; stale outputs were not used after a failed run.
- [ ] Final PNG and PDF were visually inspected after the last edit; preview is not blank or cropped.

## Contract-complete honest result

- [ ] `/app/output/result.json` contains exact `case_id` and every original `output_contract` field with correct nested types/enums.
- [ ] All referenced artifacts exist, are nonempty and remain under `/app/output` independently of JSON validity.
- [ ] `validate-result` passed against the actual contract and additional-field policy.
- [ ] Sources, uncertainties, changes and check outcomes agree with companion JSON files.
- [ ] No human confirmation, unavailable software, missing scientific evidence or successful check is claimed without occurring.
- [ ] `completed` means all required work passed; partial/failed states identify exact limitations and affected artifacts.
- [ ] No benchmark score, formal hidden-case answer or fabricated validation evidence was added.

Automated checks establish deterministic structure, file integrity and source linkage only. Native source-to-figure and rendered-image review remain necessary.
