# Final scientific and delivery checklist

Use this checklist after the last content edit. Record failures in `result.json`; do not convert them to passes by wording alone.

## Source and semantic fidelity

- [ ] `case_id`, requested operation, target figure/panel and source versions exactly match the actual case.
- [ ] Every entity label is present in, or explicitly licensed by, the source/task; spelling and capitalization are preserved.
- [ ] Every relation has source, target, type, direction and a precise evidence locator.
- [ ] Activation, inhibition, binding, containment, sequence and correlation are not interchanged.
- [ ] Complex membership and compartment boundaries are represented as grouping, not unsupported causal edges.
- [ ] No extra gene, protein, concentration, time point, unit, numerical value or causal step was introduced from domain priors.
- [ ] Inferences are marked as such where allowed; unsupported or contradictory content is omitted or qualified.
- [ ] For Figure 3 work, the primary paper's actual figure, caption and associated text were inspected.
- [ ] Paper identity/version, exact panel, evidence locator, relation ID and final SVG element ID form a complete traceability chain.
- [ ] `check-spec` found no missing identifiers or evidence fields; its limitations are not mistaken for semantic validation.
- [ ] Schematic geometry does not imply unsupported scale, stoichiometry or physical location.

## Data and visual mapping

- [ ] The chart uses actual supplied source rows/columns, not visual estimates from an image.
- [ ] Values, signs, category labels/order, units, axes and missing values match the source.
- [ ] Each legend entry maps to exactly one intended data series/category and each plotted category uses the same encoding.
- [ ] Any requested calculation is reproducible in `redraw.py`; no unrequested aggregation, normalization or smoothing occurred.
- [ ] `data_used` identifies the exact data subset and source version.
- [ ] `redraw.py` reran in a clean directory with relative paths and passed row/category/NA assertions.
- [ ] A disposable one-value data change propagated to the rebuilt chart; synthetic test data were not delivered.
- [ ] Non-obvious line endings, shapes, colors and abbreviations are defined in a legend or direct label.

## Source-preserving edits

- [ ] The original input is unchanged and its SHA-256 is recorded.
- [ ] Editable input was edited structurally rather than flattened or wholly recreated.
- [ ] Original canvas, namespaces, IDs, layers, metadata and unrelated content were preserved where possible.
- [ ] Every requested change has before/after evidence; every unavoidable collateral layout change is disclosed.
- [ ] `diff-svg` was run with a minimal allowlist; all added/removed/changed IDs and root attributes are authorized and mapped to `changes.json`.
- [ ] Before/after previews were inspected when renderable.
- [ ] Raster-only reconstruction is explicitly distinguished from recovery of editable layers.

## Editability and layout

- [ ] Primary SVG contains real shapes and selectable `<text>`, meaningful layer groups and unique element IDs.
- [ ] The full scientific figure is not a single embedded raster; any necessary source image is a disclosed, separate content element.
- [ ] Text is not clipped or converted to paths in the editable SVG.
- [ ] Connectors have unambiguous endpoints; labels, nodes and arrows do not collide.
- [ ] Text and lines remain legible at the requested final size; panel labels and required annotations are present.
- [ ] Colors and line styles remain distinguishable under common color-vision deficiencies or have redundant encodings.

## Real exports and checks

- [ ] SVG parses as XML and has the expected canvas/viewBox.
- [ ] PNG and PDF were produced by an actual renderer and have valid signatures and nonzero size.
- [ ] PNG pixel dimensions and PDF page size meet the request; preview is neither blank nor cropped.
- [ ] Requested DPI metadata, color mode/space and font embedding are verified with actual tools; unknown checks are reported as unknown.
- [ ] Export backend, versions when available, commands/parameters, warnings and failures are recorded.
- [ ] The report's rendering, integrity, editability, dimension and DPI fields are distinguished; overall export success is not treated as full compliance.
- [ ] Current run ID and SVG/PNG/PDF hashes match; stale outputs were not used to satisfy a failed run.
- [ ] The final rendered PNG and PDF were visually inspected after the last edit.
- [ ] The audit report is current for the final file hashes.

## Structured result and honest status

- [ ] `/app/output/result.json` contains exact `case_id` and every original `output_contract` field with the correct type.
- [ ] All referenced deliverables exist under `/app/output` and are retained independently of JSON validity.
- [ ] `validate-result` passed against the actual contract, including nested types/enums, additional-field policy and output paths.
- [ ] Sources, evidence locators, uncertainties, changes and check outcomes agree with the companion JSON files.
- [ ] No human confirmation, external software, scientific evidence or successful export is claimed without actually occurring.
- [ ] `completed` is used only when all required work passed. Partial/failed results identify the exact limitation and affected artifacts.
- [ ] No benchmark score, hidden-case answer or fabricated validation evidence was added.

A file-format audit can verify structure and exports, but cannot certify biological meaning, numerical fidelity or preservation of scientific intent. Those checks require the source-to-figure review above.
