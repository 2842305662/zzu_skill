# Apparatus and technical-route relationship specification

`scripts/relationship_svg.py` optionally renders **new** source-bound apparatus/process diagrams. It does not infer connections, flow or order and is not a substitute for structural editing of an existing source.

## Geometry, components and ports

Use the same `figure_spec.json` for evidence, layout and `check-spec`:

```json
{
  "case_id": "synthetic-route-example",
  "title": "Synthetic route",
  "canvas": {"width": 900, "height": 480, "physical_width": "180mm", "physical_height": "96mm"},
  "entities": [
    {"id": "component-A", "label": "Synthetic A", "entity_kind": "component", "x": 60, "y": 150, "width": 180, "height": 90, "evidence_locator": "synthetic example",
     "ports": [{"id": "out", "label": "out", "dx": 180, "dy": 45}]},
    {"id": "component-B", "label": "Synthetic B", "entity_kind": "component", "x": 500, "y": 150, "width": 180, "height": 90, "evidence_locator": "synthetic example",
     "ports": [{"id": "in", "label": "in", "dx": 0, "dy": 45}]}
  ],
  "relations": [{
    "id": "flow-1", "source_id": "component-A", "target_id": "component-B",
    "source_port": "out", "target_port": "in", "type": "material_flow",
    "direction": "source_to_target", "label": "synthetic stream",
    "svg_element_id": "edge-flow-1", "evidence_locator": "synthetic example"
  }],
  "steps": [], "stages": [],
  "legend": {"x": 50, "y": 360, "title": "Flow"},
  "note": "Synthetic example; schematic, not to scale"
}
```

Entities require `x`, `y`, `width`, `height`. Optional fields: `shape` (`rect`, `ellipse`, `diamond`), `fill`, `stroke`, `radius`, `font_size`, `sublabel`. Visual style does not establish component type or quantity.

Ports use `dx`/`dy` relative to entity origin and must lie on or inside its boundary. Relation `source_port`/`target_port` selects exact endpoints and records them in SVG data attributes. Port names and connections still require evidence. The renderer draws a small editable circle and optional port label.

`containers` can group units or stage lanes using `entity_ids`; visual and declared membership must agree. Each container needs evidence. The shared renderer also supports `kind: "membrane"`/`spanning_entity_ids` for biological reuse; do not use them to imply an unsupported apparatus structure.

Relations use direct node/port boundaries by default. Directed edges use canonical `direction: "source_to_target"`; if the actual direction is opposite, swap endpoints rather than leaving contradictory metadata. `route: [[x1,y1],[x2,y2],...]` provides deliberate orthogonal branches, recycle and self-loops. Inspect all custom routes visually: geometry checks do not guarantee collision avoidance.

## Apparatus, flow and route grammar

- `physical_connection`, `connection`, `assembly`: slate undirected solid line; no flow or causality implied.
- `material_flow`: blue solid filled arrow.
- `energy_flow`: orange dashed filled arrow.
- `information_flow`, `data_flow`: purple dotted filled arrow.
- `waste_flow`: brown dash-dot filled arrow.
- `recycle`, `return_flow`: teal dashed filled arrow with default return/recycle label.
- `feedback`: purple dashed filled arrow; actual stream/sign still needs a source-bound label.
- `sequence`, `process_sequence`, `next_step`: dark filled process-order arrow.
- `dependency`: gray dashed open arrow.
- `parallel`: gray dashed non-arrow grouping; use only when source supports parallel semantics.

Flow labels identify the sourced material/energy/information. Sequence is not a pipe. Physical connection is not a directed flow. Unsupported relation types fail instead of silently becoming arrows. Any grammar extension requires a visual convention and legend, not an invented experimental rule.

The shared code also contains biological modification/transport grammar for cross-topic reuse. Its presence does not make it applicable to an apparatus case.

## Steps, stages and numbering

Optional top-level arrays support route lint:

```json
"steps": [{
  "id": "step-1", "label": "Synthetic operation", "step_number": "1",
  "stage_id": "stage-1", "depends_on": [], "evidence_locator": "synthetic example"
}],
"stages": [{
  "id": "stage-1", "label": "Synthetic stage", "objective": "synthetic",
  "methods": ["synthetic method"], "inputs": [], "outputs": [],
  "depends_on": [], "evidence_locator": "synthetic example"
}]
```

Preserve original `step_number` tokens. If the task allows adding display numbers where none exist, use `display_number` with `number_origin: "layout_assigned"`; never present them as original numbering. `depends_on` references known IDs and must be acyclic for steps/stages. A source-supported recycle/feedback flow is a relation, not permission for a cyclic prerequisite graph. Parallel or alternative execution must come from evidence, not layout convenience.

## Invocation and validation

```bash
python /skills/weekly-skill/scripts/relationship_svg.py \
  /app/work/figure_spec.json --output /app/output/figure.svg \
  --report /app/output/layout_report.json
python /skills/weekly-skill/scripts/check_route.py \
  /app/output/figure_spec.json --json /app/output/route_validation.json
python /skills/weekly-skill/scripts/figure_tools.py check-spec \
  --spec /app/output/figure_spec.json --svg /app/output/figure.svg \
  --json /app/output/spec_validation.json
```

The layout report catches out-of-canvas nodes, overlaps, invalid containment, unknown endpoints/ports/types and self-loop geometry problems. `check_route.py` adds evidence, flow-direction, numbering, step/stage reference and dependency-cycle checks. Neither certifies experimental correctness.

## Legend extras

`legend.extra_items` accepts `{label, fill, stroke}` swatches for component/data categories. `columns`, `column_width`, `x`, `y` and `title` control placement. Quantitative mappings still require `data_mappings` with exact source cells/rows, units and SVG IDs; a swatch is not evidence.

Finish with genuine SVG/PNG/PDF export, rendered visual inspection and independent source-to-figure review of all interfaces, directions, numbering and dependencies.
