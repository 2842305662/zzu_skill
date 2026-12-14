# Final apparatus, technical-route and delivery checklist

Run after the last content edit. Unresolved failures remain failures; do not turn them into passes by wording.

## Source and target identity

- [ ] `case_id`, operation, target figure/panel and source versions match the actual case.
- [ ] Original task and output contract were fully read; every required format and field is covered.
- [ ] For figure03/Figure 3, supplied source version/hash → exact main figure and panel/page → caption/methods → component/flow/step IDs → SVG IDs is traceable; supplementary figures were not substituted.
- [ ] Rendered source labels, connections, arrowheads, callouts and numbering were inspected, not just extracted PDF text.
- [ ] Contradictions between drawing/text/task are disclosed and not silently repaired with domain priors.

## Components and interfaces

- [ ] Every component label and requested quantity/model/setting/unit matches the source; repeated devices remain distinct.
- [ ] No pump, valve, sensor, controller, tube, wire, port or disposal unit was added for visual completeness.
- [ ] Every interface has known component/port endpoints where available; unknown ports remain flagged.
- [ ] Physical connection/assembly is not confused with directed flow or causal control.
- [ ] Spatial arrangement, insets and scale annotations do not imply unsupported physical geometry.
- [ ] `check_route.py` found no unknown endpoints/ports; warnings were natively reviewed.

## Flow and route semantics

- [ ] Each material, energy, information/data and waste flow has sourced direction, endpoints, evidence and SVG ID.
- [ ] Material names, energy inputs and information/signal labels are sourced; measurement/control signals are not mistaken for material motion.
- [ ] Split/merge junctions and outlets are explicit and sourced; there are no unintended dead-end arrows.
- [ ] Recycle/return/feedback routes have correct actual endpoints, labels and inspected custom geometry.
- [ ] Flow class, color, dash, arrowhead and legend agree exactly; every legend category appears as intended.
- [ ] No conservation ratio, flow rate, polarity, protocol, decision rule or feedback sign was invented.

## Steps, numbering and stage dependencies

- [ ] Main sequence follows source order; process arrows are not misrepresented as physical pipes.
- [ ] Original step numbers/tokens are preserved and map one-to-one to source items. Layout-assigned numbers, if allowed, are explicitly identified as such.
- [ ] Main, parallel, alternative and recycle paths are distinguished; “parallel” is not inferred from two branches alone.
- [ ] Each step/stage has stable ID, label and evidence; requested inputs, methods, outputs and milestones are sourced.
- [ ] `depends_on` references are valid and acyclic for prerequisites; source-supported iteration is separately represented and disclosed.
- [ ] Start/end/termination conditions and decision criteria are included only when supplied or requested as neutral boundaries.
- [ ] Missing parameters, ambiguous order and conflicting numbering are reported rather than silently normalized.

## Data, editable source and preservation

- [ ] Quantitative marks use actual supplied rows/columns, with values/signs/order/units/missing values and legend mappings intact.
- [ ] `data_used` identifies exact subset/version; `redraw.py` reran cleanly with assertions and no unrequested analysis.
- [ ] SVG has vector shapes, selectable text, meaningful layers, unique IDs and resolved internal markers; the full figure is not a raster.
- [ ] Original source is unchanged and hashed. Existing editable source was edited structurally within a minimal allowlist.
- [ ] `diff-svg` changes map to `changes.json`; unrelated canvas/layers/metadata/labels/geometry were preserved.
- [ ] Required native Office/diagram editability is retained with real previews. Raster-only reconstruction is disclosed as such.

## Export and visual inspection

- [ ] SVG parses; PNG/PDF were actually rendered and have valid integrity, current matching hashes and requested dimensions/DPI.
- [ ] Physical page size, font embedding and color requirements were checked with actual tools; unknown remains unknown.
- [ ] Final PNG/PDF were inspected at intended display size: no clipping, tiny text, collisions, hidden arrowheads, ambiguous interfaces or legend overflow.
- [ ] Renderer, parameters, warnings and failures are recorded. Export success is not scientific or full-compliance success.

## Structured result

- [ ] `/app/output/result.json` has exact `case_id`, every original contract field and correct nested types/enums.
- [ ] Referenced deliverables exist under `/app/output`; `validate-result` passed contract and path checks.
- [ ] Sources, uncertainty, changes and checks agree with `figure_spec`, provenance and validation reports.
- [ ] No human confirmation, software state, evidence, benchmark score or export success is claimed without occurring.
- [ ] `completed` is used only when all required content and semantic/visual/export checks passed; partial/failed states identify exact limitations.
