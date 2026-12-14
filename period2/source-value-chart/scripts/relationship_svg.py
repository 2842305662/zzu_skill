#!/usr/bin/env python3
"""Render a generic, source-bound relationship specification to layered SVG.

Geometry and visual grammar are deterministic. Scientific truth must still be
checked against the actual sources; this renderer does not infer biology.
"""

from __future__ import annotations

import argparse
import html
import json
import math
import sys
import textwrap
from pathlib import Path
from typing import Any

RELATIONS = {
    "activation": {"marker": "arrow", "dash": None, "legend": "activation"},
    "upregulation": {"marker": "arrow", "dash": None, "legend": "upregulation"},
    "inhibition": {"marker": "bar", "dash": None, "legend": "inhibition"},
    "suppression": {"marker": "bar", "dash": None, "legend": "suppression"},
    "binding": {"marker": None, "dash": None, "legend": "binding/association"},
    "association": {"marker": None, "dash": None, "legend": "binding/association"},
    "correlation": {"marker": None, "dash": "8 5", "legend": "correlation (non-causal)"},
    "inferred": {"marker": "arrow", "dash": "8 5", "legend": "inferred direction"},
}


def esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def numeric(item: dict[str, Any], keys: tuple[str, ...]) -> tuple[float, ...]:
    try:
        values = tuple(float(item[key]) for key in keys)
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"Numeric geometry required: {keys} in {item.get('id', 'unnamed element')}") from exc
    if not all(math.isfinite(value) for value in values):
        raise ValueError(f"Non-finite geometry in {item.get('id', 'unnamed element')}")
    return values


def boundary(entity: dict[str, Any], toward_x: float, toward_y: float, from_source: bool) -> tuple[float, float]:
    x, y, width, height = numeric(entity, ("x", "y", "width", "height"))
    cx, cy = x + width / 2, y + height / 2
    dx, dy = toward_x - cx, toward_y - cy
    if abs(dx) + abs(dy) < 1e-9:
        raise ValueError(f"Cannot route relation from coincident centers: {entity['id']}")
    if entity.get("shape") == "ellipse":
        scale = 1 / math.sqrt((dx / (width / 2)) ** 2 + (dy / (height / 2)) ** 2)
    else:
        candidates = []
        if abs(dx) > 1e-9:
            candidates.append((width / 2) / abs(dx))
        if abs(dy) > 1e-9:
            candidates.append((height / 2) / abs(dy))
        scale = min(candidates)
    return cx + dx * scale, cy + dy * scale


def wrap_text(label: str, width: float, height: float, preferred_size: float) -> tuple[list[str], float]:
    lines = [label]
    for size in range(int(preferred_size), 9, -1):
        max_chars = max(4, int((width - 16) / (size * 0.56)))
        lines = textwrap.wrap(label, width=max_chars, break_long_words=True, break_on_hyphens=False) or [""]
        if len(lines) * size * 1.2 <= height - 10:
            return lines, float(size)
    return lines, 10.0


def path_midpoint(points: list[tuple[float, float]]) -> tuple[float, float]:
    lengths = [math.dist(first, second) for first, second in zip(points, points[1:])]
    total = sum(lengths)
    if total <= 0:
        return points[0]
    halfway = total / 2
    traversed = 0.0
    for (first, second), length in zip(zip(points, points[1:]), lengths):
        if traversed + length >= halfway and length > 0:
            fraction = (halfway - traversed) / length
            return first[0] + fraction * (second[0] - first[0]), first[1] + fraction * (second[1] - first[1])
        traversed += length
    return points[-1]


def render(spec: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    canvas = spec.get("canvas", {})
    width, height = numeric(canvas, ("width", "height"))
    if width <= 0 or height <= 0:
        raise ValueError("Canvas width and height must be positive")
    entities = spec.get("entities", [])
    relations = spec.get("relations", [])
    containers = spec.get("containers", [])
    if not isinstance(entities, list) or not isinstance(relations, list) or not isinstance(containers, list):
        raise ValueError("entities, relations and containers must be arrays")
    entity_map = {item.get("id"): item for item in entities}
    if len(entity_map) != len(entities) or None in entity_map:
        raise ValueError("Entity IDs must be present and unique")
    errors: list[str] = []
    warnings: list[str] = []
    overlap_pairs: list[tuple[str, str]] = []

    for entity in entities:
        x, y, w, h = numeric(entity, ("x", "y", "width", "height"))
        if min(w, h) <= 0:
            errors.append(f"Non-positive node size: {entity['id']}")
        if x < 0 or y < 0 or x + w > width or y + h > height:
            errors.append(f"Node outside canvas: {entity['id']}")
    for index, first in enumerate(entities):
        ax, ay, aw, ah = numeric(first, ("x", "y", "width", "height"))
        for second in entities[index + 1:]:
            bx, by, bw, bh = numeric(second, ("x", "y", "width", "height"))
            if max(ax, bx) < min(ax + aw, bx + bw) and max(ay, by) < min(ay + ah, by + bh):
                overlap_pairs.append((first["id"], second["id"]))
                warnings.append(f"Overlapping nodes: {first['id']} / {second['id']}")

    physical_width = esc(canvas.get("physical_width", width))
    physical_height = esc(canvas.get("physical_height", height))
    title = esc(spec.get("title", "Source-bound scientific relationship schematic"))
    description = esc(spec.get("description", "Deterministic schematic; consult figure_spec.json and primary sources for evidence."))
    font = esc(canvas.get("font_family", "Arial, Helvetica, sans-serif"))
    svg: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{physical_width}" height="{physical_height}" viewBox="0 0 {width:g} {height:g}" role="img" aria-labelledby="figure-title figure-desc">',
        f'<title id="figure-title">{title}</title><desc id="figure-desc">{description}</desc>',
        "<defs>",
        '<marker id="marker-arrow" markerWidth="10" markerHeight="10" refX="9" refY="3" orient="auto" markerUnits="strokeWidth"><path d="M0 0L9 3L0 6Z" fill="#222222"/></marker>',
        '<marker id="marker-bar" markerWidth="10" markerHeight="12" refX="1" refY="6" orient="auto" markerUnits="strokeWidth"><rect x="0" y="0" width="2" height="12" fill="#222222"/></marker>',
        "</defs>",
        '<g id="layer-background"><rect id="background" x="0" y="0" width="100%" height="100%" fill="#ffffff"/></g>',
    ]

    svg.append('<g id="layer-containers">')
    container_map = {item.get("id"): item for item in containers}
    for container in containers:
        x, y, w, h = numeric(container, ("x", "y", "width", "height"))
        if min(w, h) <= 0 or x < 0 or y < 0 or x + w > width or y + h > height:
            errors.append(f"Container has invalid size or extends beyond canvas: {container.get('id')}")
        container_id = esc(container["id"])
        svg.append(f'<rect id="{container_id}" x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="12" fill="{esc(container.get("fill", "#f5f7fa"))}" stroke="{esc(container.get("stroke", "#697386"))}" stroke-width="2" stroke-dasharray="7 4"/>')
        svg.append(f'<text id="label-{container_id}" x="{x + 12:g}" y="{y + 25:g}" font-family="{font}" font-size="18" fill="#344054">{esc(container.get("label", container["id"]))}</text>')
        for entity_id in container.get("entity_ids", []):
            if entity_id not in entity_map:
                errors.append(f"Container {container['id']} references unknown entity {entity_id}")
                continue
            ex, ey, ew, eh = numeric(entity_map[entity_id], ("x", "y", "width", "height"))
            if ex < x or ey < y or ex + ew > x + w or ey + eh > y + h:
                errors.append(f"Entity {entity_id} is not geometrically contained in {container['id']}")
        declared_members = set(container.get("entity_ids", []))
        for entity in entities:
            ex, ey, ew, eh = numeric(entity, ("x", "y", "width", "height"))
            fully_inside = ex >= x and ey >= y and ex + ew <= x + w and ey + eh <= y + h
            intersects = max(ex, x) < min(ex + ew, x + w) and max(ey, y) < min(ey + eh, y + h)
            if fully_inside and entity["id"] not in declared_members:
                errors.append(f"Entity {entity['id']} is visually but not semantically contained in {container['id']}")
            elif intersects and not fully_inside and entity["id"] not in declared_members:
                warnings.append(f"Container {container['id']} partially overlaps nonmember {entity['id']}")
    svg.append("</g>")

    used_relation_types: list[str] = []
    svg.append('<g id="layer-edges" fill="none" stroke="#222222" stroke-width="2.5">')
    for index, relation in enumerate(relations):
        source_id = relation.get("source_id", relation.get("source"))
        target_id = relation.get("target_id", relation.get("target"))
        relation_type = str(relation.get("type", "")).lower()
        edge_id = esc(relation.get("svg_element_id", relation.get("id", f"edge-{index}")))
        if source_id not in entity_map or target_id not in entity_map:
            errors.append(f"Relation {edge_id} has unknown source/target")
            continue
        if relation_type not in RELATIONS:
            errors.append(f"Relation {edge_id} has unsupported type {relation_type!r}; extend the visual grammar explicitly")
            continue
        used_relation_types.append(relation_type)
        source, target = entity_map[source_id], entity_map[target_id]
        if relation.get("route"):
            points = [(float(point[0]), float(point[1])) for point in relation["route"]]
            if len(points) < 2:
                errors.append(f"Relation {edge_id} route needs at least two points")
                continue
        else:
            sx, sy, sw, sh = numeric(source, ("x", "y", "width", "height"))
            tx, ty, tw, th = numeric(target, ("x", "y", "width", "height"))
            source_center = (sx + sw / 2, sy + sh / 2)
            target_center = (tx + tw / 2, ty + th / 2)
            start = boundary(source, *target_center, True)
            end = boundary(target, *source_center, False)
            points = [start, end]
        path_data = "M" + " L".join(f"{x:g} {y:g}" for x, y in points)
        grammar = RELATIONS[relation_type]
        marker = f' marker-end="url(#marker-{grammar["marker"]})"' if grammar["marker"] else ""
        dash = f' stroke-dasharray="{grammar["dash"]}"' if grammar["dash"] else ""
        svg.append(f'<path id="{edge_id}" data-source-id="{esc(source_id)}" data-target-id="{esc(target_id)}" data-relation-type="{esc(relation_type)}" d="{path_data}"{marker}{dash}/>')
        if relation.get("label"):
            middle = path_midpoint(points)
            svg.append(f'<text id="label-{edge_id}" x="{middle[0]:g}" y="{middle[1] - 10:g}" text-anchor="middle" font-family="{font}" font-size="16" fill="#222222" stroke="none">{esc(relation["label"])}</text>')
    svg.append("</g>")

    svg.append('<g id="layer-nodes">')
    for entity in entities:
        x, y, w, h = numeric(entity, ("x", "y", "width", "height"))
        entity_id = esc(entity["id"])
        fill, stroke = esc(entity.get("fill", "#e8f1f8")), esc(entity.get("stroke", "#355c7d"))
        if entity.get("shape") == "ellipse":
            svg.append(f'<ellipse id="{entity_id}" cx="{x + w / 2:g}" cy="{y + h / 2:g}" rx="{w / 2:g}" ry="{h / 2:g}" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
        else:
            radius = float(entity.get("radius", 12))
            svg.append(f'<rect id="{entity_id}" x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{radius:g}" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
    svg.append("</g>")

    svg.append('<g id="layer-labels">')
    for entity in entities:
        x, y, w, h = numeric(entity, ("x", "y", "width", "height"))
        label = str(entity.get("label", entity["id"]))
        lines, size = wrap_text(label, w, h, float(entity.get("font_size", 24)))
        if len(lines) * size * 1.2 > h - 8:
            warnings.append(f"Label may overflow node {entity['id']}")
        start_y = y + h / 2 - (len(lines) - 1) * size * 0.6
        svg.append(f'<text id="label-{esc(entity["id"])}" x="{x + w / 2:g}" y="{start_y:g}" text-anchor="middle" dominant-baseline="middle" font-family="{font}" font-size="{size:g}" fill="#17212b">')
        for line_index, line in enumerate(lines):
            dy = "0" if line_index == 0 else f"{size * 1.2:g}"
            svg.append(f'<tspan x="{x + w / 2:g}" dy="{dy}">{esc(line)}</tspan>')
        svg.append("</text>")
    svg.append("</g>")

    legend_items = list(dict.fromkeys(used_relation_types))
    svg.append('<g id="layer-legend">')
    legend = spec.get("legend", {})
    legend_x, legend_y = float(legend.get("x", 30)), float(legend.get("y", height - 35))
    for index, relation_type in enumerate(legend_items):
        x = legend_x + (index % 4) * 230
        y = legend_y + (index // 4) * 35
        grammar = RELATIONS[relation_type]
        marker = f' marker-end="url(#marker-{grammar["marker"]})"' if grammar["marker"] else ""
        dash = f' stroke-dasharray="{grammar["dash"]}"' if grammar["dash"] else ""
        svg.append(f'<path id="legend-relation-{esc(relation_type)}" d="M{x:g} {y:g}H{x + 55:g}" fill="none" stroke="#222222" stroke-width="2.5"{marker}{dash}/>')
        svg.append(f'<text x="{x + 70:g}" y="{y + 6:g}" font-family="{font}" font-size="16" fill="#222222">{esc(grammar["legend"])}</text>')
    svg.append("</g>")
    if spec.get("note"):
        svg.append(f'<g id="layer-annotations"><text id="figure-note" x="{width / 2:g}" y="{height - 8:g}" text-anchor="middle" font-family="{font}" font-size="14" fill="#555555">{esc(spec["note"])}</text></g>')
    svg.append("</svg>")

    if legend_y < 0 or legend_y + math.ceil(len(legend_items) / 4) * 35 > height:
        warnings.append("Legend may extend beyond the canvas")
    report = {"success": not errors, "errors": errors, "warnings": warnings,
              "node_overlap_pairs": overlap_pairs, "entity_count": len(entities), "relation_count": len(relations),
              "scientific_semantics_checked": None,
              "note": "Geometry checks do not validate source fidelity; inspect and adjust edge-label spacing visually."}
    return "\n".join(svg) + "\n", report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", help="JSON specification with canvas, entities, relations and optional containers")
    parser.add_argument("--output", required=True)
    parser.add_argument("--report", required=True)
    args = parser.parse_args()
    try:
        spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
        svg, report = render(spec)
        Path(args.report).parent.mkdir(parents=True, exist_ok=True)
        Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if report["errors"]:
            print(json.dumps(report, ensure_ascii=False))
            return 2
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output).write_text(svg, encoding="utf-8")
        print(json.dumps({"success": True, "output": args.output, "report": args.report, "warnings": report["warnings"]}, ensure_ascii=False))
        return 0
    except Exception as exc:
        failure = {"success": False, "errors": [f"{type(exc).__name__}: {exc}"], "scientific_semantics_checked": None}
        Path(args.report).parent.mkdir(parents=True, exist_ok=True)
        Path(args.report).write_text(json.dumps(failure, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(failure, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
