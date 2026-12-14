# Final biological mechanism and delivery checklist

Use after the last content edit. Record unresolved failures honestly; never convert them into passes by wording.

## Primary evidence and Figure 3 identity

- [ ] `case_id`, operation, exact target figure/panel and source versions match the actual case.
- [ ] For figure03, the supplied primary paper's **main Figure 3**, exact panel/PDF page, caption and associated text were inspected; Extended Data/Supplementary Figure 3 was not substituted.
- [ ] Paper identity/version/hash → panel evidence → entity/relation IDs → final SVG IDs forms a complete chain.
- [ ] Rendered labels, arrows/bars, compartments and legend were inspected, not only extracted PDF text.
- [ ] Any conflict between figure, caption/body and task scope is disclosed rather than silently resolved.

## Entities and interactions

- [ ] Every label is present in, or explicitly licensed by, source/task; spelling, capitalization and species context are preserved.
- [ ] Genes, transcripts, proteins, complexes, families, cells and compartments are not interchanged; complex membership is grouping, not activation.
- [ ] Synonyms, accessions and old names have verified source/version; ambiguous identities remain flagged.
- [ ] Each relation has source, target, exact type, direction where applicable, evidence locator and SVG ID.
- [ ] Activation, inhibition, binding, recruitment, catalysis, modification, transport, correlation and inference are not interchanged.
- [ ] Modification labels are exact; residues/sites and stoichiometry are included only when sourced. Modification is not silently treated as activation.
- [ ] Transport origin/destination and compartment orientation match evidence. Transmembrane entities actually cross membrane boundaries and are not misplaced.
- [ ] Every branch and feedback edge has sourced endpoints and sign/type; self-loops use explicit inspected routes.
- [ ] No extra entity, concentration, time, unit, value, location or causal step came from domain priors.
- [ ] Missing/contradictory direction or localization is omitted/qualified as allowed and reported.
- [ ] `check_mechanism.py` and `check-spec` ran; warnings were reviewed. Their limitations are not mistaken for semantic proof.

## Legend and actual source data

- [ ] Every non-obvious line ending, dash, shape, color and abbreviation has a matching legend/direct label.
- [ ] Color, node size, line width and marker mappings agree across legend, figure and `figure_spec.json`; compositional styling is not presented as quantitative data.
- [ ] Charts use actual supplied source rows/columns, not visual estimates; values, signs, categories/order, units, axes and missing values match.
- [ ] `data_used` identifies exact subset/version. `redraw.py` reran in a clean directory with row/category/NA assertions.
- [ ] No unrequested aggregation, normalization, smoothing or statistical conclusion was introduced.
- [ ] A disposable one-value data change propagated to the rebuilt chart; synthetic modified data were not delivered.

## Editable source and preservation

- [ ] Primary SVG has real vector shapes, selectable `<text>`, meaningful layers and unique IDs; the full figure is not one embedded raster.
- [ ] Original input is unchanged and SHA-256 recorded. Editable input was edited structurally rather than flattened/recreated.
- [ ] Canvas, namespaces, IDs, layers, metadata and unrelated content were preserved where possible.
- [ ] Every change has before/after evidence and maps to `changes.json`; `diff-svg` used a minimal allowlist.
- [ ] Required native Office/diagram editability was preserved, and genuine previews were rendered.
- [ ] Raster-only reconstruction is explicitly distinguished from recovery of layers.

## Rendered appearance and exports

- [ ] SVG parses, internal markers resolve and canvas/viewBox meet the request.
- [ ] PNG/PDF came from an actual renderer; current hashes match the final SVG and reports.
- [ ] Pixel dimensions, physical page size, requested DPI, color and font requirements were checked with real tools; unknown remains unknown.
- [ ] Final PNG/PDF were visually inspected at intended display size: no clipping, overlap, tiny text, blank output, ambiguous arrows or legend overflow.
- [ ] Export backend, parameters, warnings and failures are recorded. Export success is not scientific or full-compliance success.

## Result contract

- [ ] `/app/output/result.json` contains exact `case_id` and every original `output_contract` field with correct nested types/enums.
- [ ] Referenced artifacts exist under `/app/output`; `validate-result` passed the actual contract and path checks.
- [ ] Sources, uncertainties, changes and checks agree with companion JSON records.
- [ ] No human confirmation, software state, scientific evidence, benchmark score or export success is claimed without occurring.
- [ ] `completed` is used only when all required work passed; partial/failed results identify exact affected artifacts and limits.
