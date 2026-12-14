# Generic relationship-spec renderer

`scripts/relationship_svg.py` is an optional accelerator for **new** relationship/mechanism schematics. It does not infer scientific content and is not a substitute for source-preserving editing of an existing figure.

## Required geometry

Add these layout fields to the same source-bound `figure_spec.json` used for evidence and `check-spec`:

```json
{
  "case_id": "synthetic-layout-example",
  "title": "Synthetic example",
  "canvas": {"width": 800, "height": 400, "physical_width": "160mm", "physical_height": "80mm"},
  "containers": [
    {"id": "compartment-1", "label": "Compartment", "x": 40, "y": 60, "width": 500, "height": 240, "entity_ids": ["entity-A", "entity-B"]}
  ],
  "entities": [
    {"id": "entity-A", "label": "Synthetic A", "x": 80, "y": 150, "width": 160, "height": 80, "evidence_locator": "synthetic example"},
    {"id": "entity-B", "label": "Synthetic B", "x": 340, "y": 150, "width": 160, "height": 80, "evidence_locator": "synthetic example"}
  ],
  "relations": [
    {"id": "rel-1", "source_id": "entity-A", "target_id": "entity-B", "type": "activation", "svg_element_id": "edge-rel-1", "evidence_locator": "synthetic example", "label": "activation"}
  ],
  "legend": {"x": 40, "y": 350},
  "note": "Synthetic example; schematic, not to scale"
}
```

All coordinates are in SVG viewBox units. Entities require `x`, `y`, `width` and `height`. Optional entity fields include `shape: "ellipse"`, `fill`, `stroke`, `radius` and `font_size`. Containers require their own rectangle and `entity_ids`; membership must be geometrically true. Relations normally use direct source-to-target routes. An optional `route: [[x1, y1], [x2, y2], ...]` supports deliberate orthogonal/custom routing; inspect such routes especially carefully.

## Supported visual grammar

- `activation`, `upregulation`: arrowhead;
- `inhibition`, `suppression`: perpendicular bar;
- `binding`, `association`: undirected solid line;
- `correlation`: undirected dashed line, explicitly non-causal;
- `inferred`: dashed arrow, only when the task permits inferred content.

Other relation types fail rather than being silently assigned a misleading arrow. Extend the grammar only with an explicit task/source rationale and legend.

## Invocation

```bash
python /skills/weekly-skill/scripts/relationship_svg.py \
  /app/work/figure_spec.json --output /app/output/figure.svg \
  --report /app/output/layout_report.json

python /skills/weekly-skill/scripts/figure_tools.py check-spec \
  --spec /app/work/figure_spec.json --svg /app/output/figure.svg \
  --json /app/output/spec_validation.json
```

The layout report identifies out-of-canvas nodes, overlapping nodes, invalid containment and unknown relation endpoints/types. Long labels are wrapped and font size reduced within limits; warnings still require visual inspection. The renderer does not guarantee edge-label collision avoidance in dense custom layouts. Adjust coordinates/routes, regenerate, and perform real export plus scientific and visual review.
