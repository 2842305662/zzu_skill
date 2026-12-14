#!/usr/bin/env python3
"""Render a source-bound relationship specification to layered, editable SVG.

The grammar is deliberately explicit: unsupported relations fail instead of
becoming plausible-looking arrows. Geometry checks never establish scientific
truth. All labels, relations, compartments, ports and routes need source evidence.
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

PALETTE = {
    "dark": "#222222", "blue": "#1565c0", "orange": "#b54a00",
    "purple": "#6a4c93", "brown": "#795548", "teal": "#00796b",
    "gray": "#667085", "slate": "#455a64",
}

# marker: filled/open arrow, perpendicular bar, or none. An open modification
# arrow is a drawing convention only; the text/legend carries the exact semantics.
RELATIONS = {
    "activation": {"marker": "arrow", "color": "dark", "legend": "activation"},
    "upregulation": {"marker": "arrow", "color": "dark", "legend": "upregulation"},
    "inhibition": {"marker": "bar", "color": "dark", "legend": "inhibition"},
    "suppression": {"marker": "bar", "color": "dark", "legend": "suppression"},
    "binding": {"marker": None, "color": "dark", "legend": "binding/association (non-causal)"},
    "association": {"marker": None, "color": "dark", "legend": "binding/association (non-causal)"},
    "correlation": {"marker": None, "color": "gray", "dash": "8 5", "legend": "correlation (non-causal)"},
    "inferred": {"marker": "arrow", "color": "gray", "dash": "8 5", "legend": "inferred direction"},
    "modification": {"marker": "open", "color": "purple", "legend": "modification (exact type labelled)", "edge_label": "modification"},
    "phosphorylation": {"marker": "open", "color": "purple", "legend": "phosphorylation", "edge_label": "phosphorylation"},
    "dephosphorylation": {"marker": "open", "color": "purple", "legend": "dephosphorylation", "edge_label": "dephosphorylation"},
    "ubiquitination": {"marker": "open", "color": "purple", "legend": "ubiquitination", "edge_label": "ubiquitination"},
    "deubiquitination": {"marker": "open", "color": "purple", "legend": "deubiquitination", "edge_label": "deubiquitination"},
    "acetylation": {"marker": "open", "color": "purple", "legend": "acetylation", "edge_label": "acetylation"},
    "deacetylation": {"marker": "open", "color": "purple", "legend": "deacetylation", "edge_label": "deacetylation"},
    "methylation": {"marker": "open", "color": "purple", "legend": "methylation", "edge_label": "methylation"},
    "demethylation": {"marker": "open", "color": "purple", "legend": "demethylation", "edge_label": "demethylation"},
    "glycosylation": {"marker": "open", "color": "purple", "legend": "glycosylation", "edge_label": "glycosylation"},
    "cleavage": {"marker": "open", "color": "purple", "legend": "cleavage/processing", "edge_label": "cleavage"},
    "recruitment": {"marker": "open", "color": "teal", "legend": "recruitment (not activation)", "edge_label": "recruitment"},
    "transport": {"marker": "open", "color": "blue", "dash": "10 4", "legend": "transport/translocation", "edge_label": "transport"},
    "translocation": {"marker": "open", "color": "blue", "dash": "10 4", "legend": "transport/translocation", "edge_label": "translocation"},
    "secretion": {"marker": "open", "color": "blue", "dash": "10 4", "legend": "secretion", "edge_label": "secretion"},
    "uptake": {"marker": "open", "color": "blue", "dash": "10 4", "legend": "uptake", "edge_label": "uptake"},
    "catalysis": {"marker": "arrow", "color": "teal", "dash": "3 3", "legend": "catalysis", "edge_label": "catalysis"},
    "sequence": {"marker": "arrow", "color": "dark", "legend": "process sequence"},
    "process_sequence": {"marker": "arrow", "color": "dark", "legend": "process sequence"},
    "next_step": {"marker": "arrow", "color": "dark", "legend": "process sequence"},
    "dependency": {"marker": "open", "color": "gray", "dash": "7 5", "legend": "stage dependency"},
    "parallel": {"marker": None, "color": "gray", "dash": "7 5", "legend": "parallel grouping (not sequence)"},
    "material_flow": {"marker": "arrow", "color": "blue", "legend": "material flow"},
    "energy_flow": {"marker": "arrow", "color": "orange", "dash": "9 4", "legend": "energy flow"},
    "information_flow": {"marker": "arrow", "color": "purple", "dash": "2 4", "legend": "information flow"},
    "data_flow": {"marker": "arrow", "color": "purple", "dash": "2 4", "legend": "information/data flow"},
    "waste_flow": {"marker": "arrow", "color": "brown", "dash": "10 4 2 4", "legend": "waste flow"},
    "recycle": {"marker": "arrow", "color": "teal", "dash": "10 4", "legend": "recycle/return flow", "edge_label": "recycle"},
    "return_flow": {"marker": "arrow", "color": "teal", "dash": "10 4", "legend": "recycle/return flow", "edge_label": "return"},
    "feedback": {"marker": "arrow", "color": "purple", "dash": "8 5", "legend": "feedback (sign/type labelled)"},
    "physical_connection": {"marker": None, "color": "slate", "legend": "physical connection (no direction implied)"},
    "connection": {"marker": None, "color": "slate", "legend": "physical connection (no direction implied)"},
    "assembly": {"marker": None, "color": "slate", "legend": "assembly/interface (no flow implied)"},
}
DIRECTED_TYPES = {name for name, grammar in RELATIONS.items() if grammar.get("marker")}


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


def boundary(entity: dict[str, Any], toward_x: float, toward_y: float) -> tuple[float, float]:
    x, y, width, height = numeric(entity, ("x", "y", "width", "height"))
    cx, cy = x + width / 2, y + height / 2
    dx, dy = toward_x - cx, toward_y - cy
    if abs(dx) + abs(dy) < 1e-9:
        raise ValueError(f"Cannot route relation from coincident centers: {entity['id']}; provide an explicit feedback route")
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


def port_point(entity: dict[str, Any], port_id: Any) -> tuple[float, float] | None:
    if port_id is None:
        return None
    x, y, _, _ = numeric(entity, ("x", "y", "width", "height"))
    for port in entity.get("ports", []):
        if port.get("id") == port_id:
            dx, dy = numeric(port, ("dx", "dy"))
            return x + dx, y + dy
    raise ValueError(f"Unknown port {port_id!r} on entity {entity['id']}")


def marker_definition(marker: str, color_name: str) -> str:
    color = PALETTE[color_name]
    if marker == "bar":
        shape = f'<rect x="0" y="0" width="2" height="12" fill="{color}"/>'
        return f'<marker id="marker-bar-{color_name}" markerWidth="10" markerHeight="12" refX="1" refY="6" orient="auto" markerUnits="strokeWidth">{shape}</marker>'
    fill = "#ffffff" if marker == "open" else color
    return f'<marker id="marker-{marker}-{color_name}" markerWidth="11" markerHeight="11" refX="9" refY="3.5" orient="auto" markerUnits="strokeWidth"><path d="M0 0L9 3.5L0 7Z" fill="{fill}" stroke="{color}" stroke-width="1"/></marker>'


def render(spec: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    canvas = spec.get("canvas", {})
    width, height = numeric(canvas, ("width", "height"))
    if width <= 0 or height <= 0:
        raise ValueError("Canvas width and height must be positive")
    entities, relations, containers = spec.get("entities", []), spec.get("relations", []), spec.get("containers", [])
    if not all(isinstance(items, list) for items in (entities, relations, containers)):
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
        port_ids = [port.get("id") for port in entity.get("ports", [])]
        if len(port_ids) != len(set(port_ids)) or None in port_ids:
            errors.append(f"Port IDs must be present and unique on {entity['id']}")
        for port in entity.get("ports", []):
            dx, dy = numeric(port, ("dx", "dy"))
            if not (0 <= dx <= w and 0 <= dy <= h):
                errors.append(f"Port {port.get('id')} is outside the boundary of {entity['id']}")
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
    used_colors = {grammar.get("color", "dark") for grammar in RELATIONS.values()}
    svg: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{physical_width}" height="{physical_height}" viewBox="0 0 {width:g} {height:g}" role="img" aria-labelledby="figure-title figure-desc">',
        f'<title id="figure-title">{title}</title><desc id="figure-desc">{description}</desc>', "<defs>",
    ]
    for color_name in sorted(used_colors):
        for marker in ("arrow", "open", "bar"):
            svg.append(marker_definition(marker, color_name))
    svg.extend(["</defs>", '<g id="layer-background"><rect id="background" x="0" y="0" width="100%" height="100%" fill="#ffffff"/></g>'])

    svg.append('<g id="layer-containers">')
    for container in containers:
        x, y, w, h = numeric(container, ("x", "y", "width", "height"))
        if min(w, h) <= 0 or x < 0 or y < 0 or x + w > width or y + h > height:
            errors.append(f"Container has invalid size or extends beyond canvas: {container.get('id')}")
        container_id = esc(container["id"])
        kind = container.get("kind", "compartment")
        fill = container.get("fill", "#f5f7fa" if kind != "membrane" else "#fff4d6")
        stroke = container.get("stroke", "#697386" if kind != "membrane" else "#a15c00")
        svg.append(f'<rect id="{container_id}" data-container-kind="{esc(kind)}" x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="12" fill="{esc(fill)}" stroke="{esc(stroke)}" stroke-width="2" stroke-dasharray="7 4"/>')
        svg.append(f'<text id="label-{container_id}" x="{x + 12:g}" y="{y + 25:g}" font-family="{font}" font-size="18" fill="#344054">{esc(container.get("label", container["id"]))}</text>')
        members = set(container.get("entity_ids", []))
        spanning = set(container.get("spanning_entity_ids", [])) if kind == "membrane" else set()
        if kind != "membrane" and container.get("spanning_entity_ids"):
            errors.append(f"spanning_entity_ids is only valid for membrane container {container['id']}")
        for entity_id in sorted(members | spanning):
            if entity_id not in entity_map:
                errors.append(f"Container {container['id']} references unknown entity {entity_id}")
                continue
            ex, ey, ew, eh = numeric(entity_map[entity_id], ("x", "y", "width", "height"))
            if entity_id in spanning:
                if not (ex >= x and ex + ew <= x + w and ey < y and ey + eh > y + h):
                    errors.append(f"Transmembrane entity {entity_id} must cross both membrane boundaries: {container['id']}")
            elif ex < x or ey < y or ex + ew > x + w or ey + eh > y + h:
                errors.append(f"Entity {entity_id} is not geometrically contained in {container['id']}")
        declared = members | spanning
        for entity in entities:
            if entity["id"] in spanning:
                continue
            ex, ey, ew, eh = numeric(entity, ("x", "y", "width", "height"))
            fully_inside = ex >= x and ey >= y and ex + ew <= x + w and ey + eh <= y + h
            intersects = max(ex, x) < min(ex + ew, x + w) and max(ey, y) < min(ey + eh, y + h)
            if fully_inside and entity["id"] not in declared:
                errors.append(f"Entity {entity['id']} is visually but not semantically contained in {container['id']}")
            elif intersects and not fully_inside and entity["id"] not in declared:
                warnings.append(f"Container {container['id']} partially overlaps nonmember {entity['id']}")
        for side, y_pos in (("label_above", y - 8), ("label_below", y + h + 20)):
            if kind == "membrane" and container.get(side):
                svg.append(f'<text id="{container_id}-{side.replace("_", "-")}" x="{x + w / 2:g}" y="{y_pos:g}" text-anchor="middle" font-family="{font}" font-size="16" fill="#555555">{esc(container[side])}</text>')
    svg.append("</g>")

    used_relation_types: list[str] = []
    svg.append('<g id="layer-edges" fill="none" stroke-width="2.5">')
    for index, relation in enumerate(relations):
        source_id, target_id = relation.get("source_id", relation.get("source")), relation.get("target_id", relation.get("target"))
        relation_type = str(relation.get("type", "")).lower()
        edge_id = esc(relation.get("svg_element_id", relation.get("id", f"edge-{index}")))
        if source_id not in entity_map or target_id not in entity_map:
            errors.append(f"Relation {edge_id} has unknown source/target")
            continue
        if relation_type not in RELATIONS:
            errors.append(f"Relation {edge_id} has unsupported type {relation_type!r}; extend the visual grammar explicitly")
            continue
        if relation_type in DIRECTED_TYPES:
            direction = str(relation.get("direction", "")).strip().lower().replace("-", "_")
            if not direction:
                errors.append(f"Relation {edge_id} has directed type {relation_type} but no explicit direction")
                continue
            if direction not in {"source_to_target", "a_to_b", "forward"}:
                errors.append(f"Relation {edge_id} direction {direction!r} is inconsistent with source_id/target_id; swap endpoints or use canonical source_to_target")
                continue
        used_relation_types.append(relation_type)
        source, target = entity_map[source_id], entity_map[target_id]
        try:
            if relation.get("route"):
                points = [(float(point[0]), float(point[1])) for point in relation["route"]]
                if len(points) < 2 or not all(math.isfinite(value) for point in points for value in point):
                    raise ValueError("route needs at least two finite points")
            else:
                sx, sy, sw, sh = numeric(source, ("x", "y", "width", "height"))
                tx, ty, tw, th = numeric(target, ("x", "y", "width", "height"))
                source_center, target_center = (sx + sw / 2, sy + sh / 2), (tx + tw / 2, ty + th / 2)
                start = port_point(source, relation.get("source_port")) or boundary(source, *target_center)
                end = port_point(target, relation.get("target_port")) or boundary(target, *source_center)
                points = [start, end]
        except (TypeError, ValueError) as exc:
            errors.append(f"Relation {edge_id}: {exc}")
            continue
        path_data = "M" + " L".join(f"{x:g} {y:g}" for x, y in points)
        grammar = RELATIONS[relation_type]
        color_name = grammar.get("color", "dark")
        color = PALETTE[color_name]
        marker = f' marker-end="url(#marker-{grammar["marker"]}-{color_name})"' if grammar["marker"] else ""
        dash = f' stroke-dasharray="{grammar["dash"]}"' if grammar.get("dash") else ""
        port_data = ""
        for key in ("source_port", "target_port", "step_id"):
            if relation.get(key) is not None:
                port_data += f' data-{key.replace("_", "-")}="{esc(relation[key])}"'
        svg.append(f'<path id="{edge_id}" data-source-id="{esc(source_id)}" data-target-id="{esc(target_id)}" data-relation-type="{esc(relation_type)}" d="{path_data}" stroke="{color}"{marker}{dash}{port_data}/>')
        label = relation.get("label", grammar.get("edge_label", ""))
        if label:
            middle = path_midpoint(points)
            svg.append(f'<text id="label-{edge_id}" x="{middle[0]:g}" y="{middle[1] - 10:g}" text-anchor="middle" font-family="{font}" font-size="15" fill="{color}" stroke="#ffffff" stroke-width="3" paint-order="stroke">{esc(label)}</text>')
    svg.append("</g>")

    svg.append('<g id="layer-nodes">')
    for entity in entities:
        x, y, w, h = numeric(entity, ("x", "y", "width", "height"))
        entity_id = esc(entity["id"])
        fill, stroke = esc(entity.get("fill", "#e8f1f8")), esc(entity.get("stroke", "#355c7d"))
        shape = entity.get("shape", "rect")
        if shape == "ellipse":
            svg.append(f'<ellipse id="{entity_id}" cx="{x + w / 2:g}" cy="{y + h / 2:g}" rx="{w / 2:g}" ry="{h / 2:g}" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
        elif shape == "diamond":
            points = f"{x + w / 2:g},{y:g} {x + w:g},{y + h / 2:g} {x + w / 2:g},{y + h:g} {x:g},{y + h / 2:g}"
            svg.append(f'<polygon id="{entity_id}" points="{points}" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
        else:
            svg.append(f'<rect id="{entity_id}" x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{float(entity.get("radius", 12)):g}" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
    svg.append("</g>")

    svg.append('<g id="layer-ports">')
    for entity in entities:
        x, y, _, _ = numeric(entity, ("x", "y", "width", "height"))
        for port in entity.get("ports", []):
            dx, dy = numeric(port, ("dx", "dy"))
            port_id = f'port-{entity["id"]}-{port["id"]}'
            svg.append(f'<circle id="{esc(port_id)}" data-entity-id="{esc(entity["id"])}" data-port-id="{esc(port["id"])}" cx="{x + dx:g}" cy="{y + dy:g}" r="4" fill="#ffffff" stroke="#344054" stroke-width="2"/>')
            if port.get("label"):
                svg.append(f'<text id="label-{esc(port_id)}" x="{x + dx + 7:g}" y="{y + dy - 7:g}" font-family="{font}" font-size="12" fill="#344054">{esc(port["label"])}</text>')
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
        if entity.get("sublabel"):
            svg.append(f'<text id="sublabel-{esc(entity["id"])}" x="{x + w / 2:g}" y="{y + h - 8:g}" text-anchor="middle" font-family="{font}" font-size="12" fill="#555555">{esc(entity["sublabel"])}</text>')
    svg.append("</g>")

    legend_items = list(dict.fromkeys(used_relation_types))
    svg.append('<g id="layer-legend">')
    legend = spec.get("legend", {})
    legend_x, legend_y = float(legend.get("x", 30)), float(legend.get("y", height - 35))
    columns = max(1, int(legend.get("columns", 4)))
    column_width = float(legend.get("column_width", 240))
    if legend.get("title"):
        svg.append(f'<text id="legend-title" x="{legend_x:g}" y="{legend_y - 22:g}" font-family="{font}" font-size="17" font-weight="bold" fill="#222222">{esc(legend["title"])}</text>')
    for index, relation_type in enumerate(legend_items):
        x = legend_x + (index % columns) * column_width
        y = legend_y + (index // columns) * 35
        grammar = RELATIONS[relation_type]
        color_name = grammar.get("color", "dark")
        color = PALETTE[color_name]
        marker = f' marker-end="url(#marker-{grammar["marker"]}-{color_name})"' if grammar["marker"] else ""
        dash = f' stroke-dasharray="{grammar["dash"]}"' if grammar.get("dash") else ""
        svg.append(f'<path id="legend-relation-{esc(relation_type)}" d="M{x:g} {y:g}H{x + 55:g}" fill="none" stroke="{color}" stroke-width="2.5"{marker}{dash}/>')
        svg.append(f'<text x="{x + 70:g}" y="{y + 6:g}" font-family="{font}" font-size="14" fill="#222222">{esc(grammar["legend"])}</text>')
    extra_items = legend.get("extra_items", [])
    for extra_index, item in enumerate(extra_items):
        index = len(legend_items) + extra_index
        x, y = legend_x + (index % columns) * column_width, legend_y + (index // columns) * 35
        svg.append(f'<rect id="legend-extra-{extra_index}" x="{x:g}" y="{y - 14:g}" width="34" height="20" rx="4" fill="{esc(item.get("fill", "#e8f1f8"))}" stroke="{esc(item.get("stroke", "#355c7d"))}"/>')
        svg.append(f'<text x="{x + 70:g}" y="{y + 3:g}" font-family="{font}" font-size="14" fill="#222222">{esc(item.get("label", ""))}</text>')
    svg.append("</g>")
    if spec.get("note"):
        svg.append(f'<g id="layer-annotations"><text id="figure-note" x="{width / 2:g}" y="{height - 8:g}" text-anchor="middle" font-family="{font}" font-size="14" fill="#555555">{esc(spec["note"])}</text></g>')
    svg.append("</svg>")

    total_legend_items = len(legend_items) + len(extra_items)
    if legend_y < 0 or legend_y + math.ceil(total_legend_items / columns) * 35 > height:
        warnings.append("Legend may extend beyond the canvas")
    if total_legend_items and legend_x + min(columns, total_legend_items) * column_width > width:
        warnings.append("Legend columns may extend beyond the canvas")
    report = {"success": not errors, "errors": errors, "warnings": warnings,
              "node_overlap_pairs": overlap_pairs, "entity_count": len(entities), "relation_count": len(relations),
              "relation_types": legend_items, "scientific_semantics_checked": None,
              "note": "Geometry/type checks do not validate source fidelity; inspect routes, labels and ports visually."}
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
