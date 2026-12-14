# Graphical-abstract final QA

Run after the last content/layout edit, alongside `scientific-qa.md`. Record only checks actually performed.

## One-page argument

- [ ] A reader can follow A question → B method → C core result → D conclusion without guessing panel order.
- [ ] The question names the actual object/contrast/condition rather than only a broad topic.
- [ ] The method contains only steps needed to interpret the result and preserves their sequence.
- [ ] The core result is the visual focus and contains the decisive source observation/data, not every available panel.
- [ ] The conclusion answers the question at the supported strength, population and conditions; association is not promoted to causation.
- [ ] Every visible claim has a precise evidence locator and `direct`/`qualified`/`inferred` status; inference is visibly marked.
- [ ] Essential caveats remain visible; secondary detail is deliberately in `caption_only` or `omitted` with a reason.
- [ ] No decorative entity, pathway, number, significance mark or scale was introduced to fill space.

## Scientific entities and space

- [ ] Names, spelling, hierarchy, compartments and group membership match the source.
- [ ] Activation, inhibition, binding, correlation, containment and workflow sequence use distinct correct grammar and directions.
- [ ] Panel-flow indicators cannot be mistaken for scientific causal edges.
- [ ] Endpoints are unambiguous; lines do not reverse, cross in a misleading way or terminate on the wrong entity.
- [ ] Geometry does not imply unsupported physical location, size or stoichiometry; schematic regions are labelled not to scale.
- [ ] Every scale bar has an exact source value/unit and applies to the depicted object/image; no arbitrary schematic scale bar is present.

## Data and evidence strength

- [ ] Plotted values, signs, precision, categories/order, series, units and axes match actual source rows/columns and hashes.
- [ ] Bars use length from zero with equal widths; any other chart uses an appropriate documented encoding.
- [ ] Legend labels/swatches/patterns and plotted marks agree one-to-one; direct labels agree with source display precision.
- [ ] Missing values remain gaps/NA and are not zero; no unrequested filtering, aggregation, normalization, smoothing or statistics occurred.
- [ ] Error bars, if any, use source-supplied values and identify SD/SEM/CI exactly; no unsupported significance stars/CI are present.
- [ ] A clean rerun reproduces identical structure and values; a disposable one-value change propagated and was not delivered.

## Layout and editable delivery

- [ ] Result focus, headings, labels, legends, units, conditions and scale are legible at intended final size and in grayscale/with redundant encoding.
- [ ] No text, node, connector, legend or footer is clipped or overlapping; crowding was solved by selection/layout rather than tiny text.
- [ ] SVG has unique IDs, named panel/layer groups, editable `<text>`, vector marks and no full-figure embedded raster.
- [ ] Stable IDs connect narrative/entity/relation/data evidence to final SVG elements; `layout_report` and `check-spec` have no unresolved defects.
- [ ] Source edits changed only authorized IDs/root attributes and all diffs map to `changes.json`; original input is unchanged.
- [ ] PNG/PDF are fresh genuine renders of the final SVG with current hashes, requested dimensions/DPI and actual font/color checks or explicit unknowns.
- [ ] Final PNG and PDF were actually inspected; automated success was not treated as scientific or visual approval.

## Result closure

- [ ] `result.json` has exact `case_id`, every original output-contract field and only allowed fields, with valid retained output paths.
- [ ] Status is honest: missing evidence, ambiguity, partial reconstruction, unresolved checks and export failures are separately identified.
- [ ] Provenance, changes, specification, layout/export reports and final artifacts agree after the last edit.
- [ ] No human confirmation, hidden-case answer, benchmark score or unavailable software result is claimed.
