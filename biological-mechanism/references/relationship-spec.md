# Biological relationship-spec renderer

`scripts/relationship_svg.py` is an optional accelerator for **new** source-bound mechanism schematics. It does not infer biological content and must not replace source-preserving editing of an existing figure.

## Geometry and evidence

Add layout fields to the same `figure_spec.json` used for evidence and `check-spec`:

```json
{
  "case_id": "synthetic-layout-example",
  "title": "Synthetic example",
  "canvas": {"width": 900, "height": 520, "physical_width": "180mm", "physical_height": "104mm"},
  "containers": [{
    "id": "cytosol", "label": "Synthetic compartment", "kind": "compartment",
    "x": 40, "y": 60, "width": 500, "height": 280,
    "entity_ids": ["entity-A", "entity-B"], "evidence_locator": "synthetic example"
  }],
  "entities": [
    {"id": "entity-A", "label": "Synthetic A", "entity_kind": "protein", "x": 80, "y": 160, "width": 160, "height": 80, "evidence_locator": "synthetic example"},
    {"id": "entity-B", "label": "Synthetic B", "entity_kind": "protein", "x": 340, "y": 160, "width": 160, "height": 80, "evidence_locator": "synthetic example"}
  ],
  "relations": [{
    "id": "rel-1", "source_id": "entity-A", "target_id": "entity-B",
    "type": "phosphorylation", "direction": "source_to_target",
    "svg_element_id": "edge-rel-1", "evidence_locator": "synthetic example"
  }],
  "legend": {"x": 40, "y": 400, "columns": 3, "title": "Relation"},
  "note": "Synthetic example; schematic, not to scale"
}
```

Coordinates are SVG viewBox units. Entities require `x`, `y`, `width`, `height`; optional fields include `shape` (`rect`, `ellipse`, `diamond`), `fill`, `stroke`, `radius`, `font_size` and `sublabel`. Colors/shapes are not evidence: declare their meaning in the legend or do not use them as data encoding.

Containers require geometry, evidence and `entity_ids`; visual membership must match declared membership. A membrane uses `kind: "membrane"`; `spanning_entity_ids` must geometrically cross both membrane boundaries. `label_above`/`label_below` document source-supported orientation. Keep transmembrane entities out of `entity_ids` unless fully contained localization is intended.

Optional entity `ports` use relative coordinates:

```json
{"id": "out", "label": "out", "dx": 160, "dy": 40}
```

A relation may specify `source_port`/`target_port`; the renderer validates them and records them as SVG data attributes. Ports are useful for membrane/transport interfaces, not a substitute for biological evidence.

Relations normally route between node/port boundaries. Directed edges use canonical `direction: "source_to_target"`; if the biological direction is opposite, swap `source_id`/`target_id` rather than leaving contradictory metadata. `route: [[x1,y1],[x2,y2],...]` supports deliberate orthogonal branches, feedback and self-loops. Every custom route needs visual inspection; the renderer does not guarantee collision avoidance.

## Explicit biological grammar

- `activation`, `upregulation`: filled directed arrow.
- `inhibition`, `suppression`: directed perpendicular bar.
- `binding`, `association`: undirected solid line, explicitly non-causal.
- `correlation`: undirected dashed line, explicitly non-causal.
- `inferred`: dashed directed arrow, only when `allow_inferred` is true and disclosure is permitted.
- `modification`, `phosphorylation`, `dephosphorylation`, `ubiquitination`, `deubiquitination`, `acetylation`, `deacetylation`, `methylation`, `demethylation`, `glycosylation`, `cleavage`: purple open arrow with exact edge label.
- `recruitment`: teal open arrow labelled as recruitment; not activation.
- `transport`, `translocation`, `secretion`, `uptake`: blue dashed open arrow with exact label.
- `catalysis`: teal dotted/dashed filled arrow labelled as catalysis.
- `feedback`: purple dashed arrow; the exact sign/type still needs a label or source-bound relation metadata.

A generic `modification` requires an explicit exact `label`. Other types can use their default label or a more precise source label. Unsupported types fail rather than silently becoming arrows. Extend grammar only with an explicit visual convention and legend; do not invent scientific rules.

The shared renderer also contains apparatus/process types for reuse across scientific figures. Their presence in code is not evidence that they apply to a biological figure; use only relations justified by the actual source.

## Invocation and checks

```bash
python /skills/weekly-skill/scripts/relationship_svg.py \
  /app/work/figure_spec.json --output /app/output/figure.svg \
  --report /app/output/layout_report.json
python /skills/weekly-skill/scripts/check_mechanism.py \
  /app/output/figure_spec.json --json /app/output/mechanism_validation.json
python /skills/weekly-skill/scripts/figure_tools.py check-spec \
  --spec /app/output/figure_spec.json --svg /app/output/figure.svg \
  --json /app/output/spec_validation.json
```

The layout report identifies invalid geometry, unknown endpoints/ports/types, overlapping nodes and containment errors. `check_mechanism.py` checks declared metadata, explicit directions, evidence and feedback/inference disclosures; warnings require native review. Neither establishes biological correctness.

## Legend extras

`legend.extra_items` is an optional list of `{label, fill, stroke}` swatches for entity/data categories. Use `columns`, `column_width`, `x`, `y` and `title` to keep all items on canvas. Every actual data mapping still belongs in `data_mappings` with exact source cells/rows and SVG IDs; a swatch alone is not provenance.

After drawing, perform real SVG/PNG/PDF export, inspect labels/routes at final size, and complete source-to-figure scientific review independently of machine checks.
