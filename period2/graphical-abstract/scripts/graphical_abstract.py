#!/usr/bin/env python3
"""Deterministically render a source-bound, four-part graphical abstract to SVG.

The renderer supports concise evidence-backed statements, scientific nodes and
relations, one long-format categorical bar chart, and explicit scale bars. It
checks geometry and mapping consistency, not scientific truth. Complex charts
or source-preserving edits require a purpose-built deterministic drawing path.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
import math
import sys
import textwrap
from collections import Counter
from pathlib import Path
from typing import Any

PANEL_ORDER = ("question", "method", "results", "conclusion")
PANEL_TITLES = {
    "question": "RESEARCH QUESTION",
    "method": "METHOD",
    "results": "CORE RESULT",
    "conclusion": "CONCLUSION",
}
RELATIONS = {
    "activation": ("arrow", None, "activation"),
    "upregulation": ("arrow", None, "upregulation"),
    "inhibition": ("bar", None, "inhibition"),
    "suppression": ("bar", None, "suppression"),
    "binding": (None, None, "binding/association"),
    "association": (None, None, "binding/association"),
    "correlation": (None, "7 5", "correlation (non-causal)"),
    "sequence": ("arrow", None, "workflow sequence"),
    "inferred": ("arrow", "7 5", "inferred direction"),
}
EVIDENCE_STRENGTHS = {"direct", "qualified", "inferred"}
COLORS = ("#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9")


def esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def number(item: dict[str, Any], keys: tuple[str, ...]) -> tuple[float, ...]:
    try:
        values = tuple(float(item[key]) for key in keys)
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"Numeric geometry required: {keys} in {item.get('id', 'unnamed')}") from exc
    if not all(math.isfinite(value) for value in values):
        raise ValueError(f"Non-finite geometry in {item.get('id', 'unnamed')}")
    return values


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def wrap(value: str, width: float, font_size: float, max_lines: int = 8) -> list[str]:
    # Approximation for layout only; final rendered inspection remains required.
    max_chars = max(5, int(width / (font_size * 0.54)))
    lines = textwrap.wrap(value, width=max_chars, break_long_words=False, break_on_hyphens=False) or [""]
    return lines[:max_lines]


def text_block(
    element_id: str, value: str, x: float, y: float, width: float,
    font_size: float = 20, fill: str = "#17212B", weight: int = 400,
    anchor: str = "start", family: str = "Arial, Helvetica, sans-serif",
) -> tuple[str, list[str]]:
    lines = wrap(value, width, font_size)
    parts = [
        f'<text id="{esc(element_id)}" x="{x:g}" y="{y:g}" text-anchor="{anchor}" '
        f'font-family="{esc(family)}" font-size="{font_size:g}" font-weight="{weight}" fill="{fill}">'
    ]
    for index, line in enumerate(lines):
        dy = "0" if index == 0 else f"{font_size * 1.28:g}"
        parts.append(f'<tspan x="{x:g}" dy="{dy}">{esc(line)}</tspan>')
    parts.append("</text>")
    return "".join(parts), lines


def boundary(entity: dict[str, Any], tx: float, ty: float) -> tuple[float, float]:
    x, y, w, h = number(entity, ("x", "y", "width", "height"))
    cx, cy = x + w / 2, y + h / 2
    dx, dy = tx - cx, ty - cy
    if abs(dx) + abs(dy) < 1e-9:
        raise ValueError(f"Coincident relation endpoints: {entity['id']}")
    if entity.get("shape") == "ellipse":
        scale = 1 / math.sqrt((dx / (w / 2)) ** 2 + (dy / (h / 2)) ** 2)
    else:
        candidates = []
        if abs(dx) > 1e-9:
            candidates.append((w / 2) / abs(dx))
        if abs(dy) > 1e-9:
            candidates.append((h / 2) / abs(dy))
        scale = min(candidates)
    return cx + dx * scale, cy + dy * scale


def nice_ticks(low: float, high: float, count: int = 5) -> list[float]:
    if not math.isfinite(low) or not math.isfinite(high) or high <= low:
        raise ValueError("Chart axis needs finite increasing bounds")
    raw = (high - low) / max(1, count - 1)
    magnitude = 10 ** math.floor(math.log10(raw))
    residual = raw / magnitude
    step = (1 if residual <= 1 else 2 if residual <= 2 else 2.5 if residual <= 2.5 else 5 if residual <= 5 else 10) * magnitude
    start = math.floor(low / step) * step
    end = math.ceil(high / step) * step
    ticks = []
    current = start
    while current <= end + step * 0.01 and len(ticks) < 100:
        ticks.append(0.0 if abs(current) < step * 1e-9 else current)
        current += step
    return ticks


def tick_label(value: float) -> str:
    if abs(value) >= 10000 or (value and abs(value) < 0.001):
        return f"{value:.1e}"
    return f"{value:.6f}".rstrip("0").rstrip(".")


def load_chart(chart: dict[str, Any], base: Path, errors: list[str]) -> tuple[list[dict[str, str]], dict[str, Any]]:
    raw_path = chart.get("data_file")
    if not raw_path:
        errors.append("chart.data_file is required; values must come from actual tabular source data")
        return [], {}
    path = Path(raw_path)
    if not path.is_absolute():
        path = base / path
    path = path.resolve()
    rows: list[dict[str, str]] = []
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            rows = [dict(row) for row in reader]
            fields = reader.fieldnames or []
    except (OSError, csv.Error) as exc:
        errors.append(f"Cannot read chart data {path}: {exc}")
        return rows, {}
    category_col = chart.get("category_column", "category")
    series_col = chart.get("series_column", "series")
    value_col = chart.get("value_column", "value")
    for column in (category_col, series_col, value_col):
        if column not in fields:
            errors.append(f"Chart data lacks required column: {column}")
    for optional in ("display_value_column", "error_column"):
        column = chart.get(optional)
        if column and column not in fields:
            errors.append(f"Chart data lacks configured column: {column}")
    metadata = {"path": str(path), "sha256": sha256(path), "row_count": len(rows), "columns": fields}
    return rows, metadata


def render(spec: dict[str, Any], base: Path) -> tuple[str, dict[str, Any]]:
    errors: list[str] = []
    warnings: list[str] = []
    canvas = spec.get("canvas", {})
    width, height = number(canvas, ("width", "height"))
    if width < 900 or height < 500:
        errors.append("Graphical abstract canvas must be at least 900 x 500 viewBox units")
    font = str(canvas.get("font_family", "Arial, Helvetica, sans-serif"))
    order = spec.get("reading_order", list(PANEL_ORDER))
    if order != list(PANEL_ORDER):
        errors.append("reading_order must be exactly question, method, results, conclusion; do not imply a different narrative")
    panel_specs = spec.get("panels", [])
    panel_map = {item.get("id"): item for item in panel_specs if isinstance(item, dict)}
    if set(panel_map) != set(PANEL_ORDER) or len(panel_specs) != 4:
        errors.append("panels must contain exactly one each of question, method, results and conclusion")

    margin, gap, panel_y = 40.0, 20.0, 122.0
    panel_h = height - 232.0
    available = width - 2 * margin - 3 * gap
    fractions = (0.18, 0.23, 0.37, 0.22)
    panel_geometry: dict[str, dict[str, float]] = {}
    cursor = margin
    for panel_id, fraction in zip(PANEL_ORDER, fractions):
        panel_width = available * fraction
        panel_geometry[panel_id] = {"x": cursor, "y": panel_y, "width": panel_width, "height": panel_h}
        cursor += panel_width + gap

    svg: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{esc(canvas.get("physical_width", width))}" '
        f'height="{esc(canvas.get("physical_height", height))}" viewBox="0 0 {width:g} {height:g}" '
        f'role="img" aria-labelledby="figure-title figure-desc" data-case-id="{esc(spec.get("case_id", ""))}">',
        f'<title id="figure-title">{esc(spec.get("title", "Source-bound graphical abstract"))}</title>',
        f'<desc id="figure-desc">{esc(spec.get("description", "Question to method to core result to conclusion; see figure_spec.json for evidence."))}</desc>',
        "<defs>",
        '<marker id="marker-arrow" markerWidth="9" markerHeight="9" refX="8" refY="3" orient="auto" markerUnits="strokeWidth"><path d="M0 0L8 3L0 6Z" fill="#263238"/></marker>',
        '<marker id="marker-bar" markerWidth="9" markerHeight="12" refX="1" refY="6" orient="auto" markerUnits="strokeWidth"><rect x="0" y="0" width="2" height="12" fill="#263238"/></marker>',
    ]
    chart = spec.get("chart")
    series_specs = chart.get("series", []) if isinstance(chart, dict) else []
    for index, series in enumerate(series_specs):
        sid = series.get("id", f"series-{index + 1}")
        color = series.get("color", COLORS[index % len(COLORS)])
        pattern = series.get("pattern", ("none", "diagonal", "cross", "dots")[index % 4])
        svg.append(f'<pattern id="pattern-{esc(sid)}" width="10" height="10" patternUnits="userSpaceOnUse">')
        svg.append(f'<rect width="10" height="10" fill="{esc(color)}"/>')
        if pattern == "diagonal":
            svg.append('<path d="M-2 2L2-2M0 10L10 0M8 12L12 8" stroke="#ffffff" stroke-opacity="0.7" stroke-width="1.5"/>')
        elif pattern == "cross":
            svg.append('<path d="M0 0L10 10M10 0L0 10" stroke="#ffffff" stroke-opacity="0.65" stroke-width="1.2"/>')
        elif pattern == "dots":
            svg.append('<circle cx="3" cy="3" r="1.3" fill="#ffffff" fill-opacity="0.8"/>')
        elif pattern != "none":
            errors.append(f"Unsupported series pattern: {pattern}")
        svg.append("</pattern>")
    svg.extend([
        "</defs>",
        '<g id="layer-background"><rect id="background" x="0" y="0" width="100%" height="100%" fill="#FFFFFF"/></g>',
    ])
    title = str(spec.get("title", "Source-bound graphical abstract"))
    title_svg, title_lines = text_block("abstract-title", title, margin, 48, width - 2 * margin, 30, weight=700, family=font)
    if len(title_lines) > 1:
        warnings.append("Title wraps to multiple lines; inspect header clearance")
    svg.append(f'<g id="layer-title">{title_svg}</g>')

    svg.append('<g id="layer-panels">')
    for index, panel_id in enumerate(PANEL_ORDER):
        geo = panel_geometry[panel_id]
        panel = panel_map.get(panel_id, {})
        fill = panel.get("fill", "#F7F9FC" if panel_id != "results" else "#F2F7FB")
        stroke = panel.get("stroke", "#C7D2E0" if panel_id != "results" else "#5B8DB8")
        svg.append(f'<g id="panel-{panel_id}" data-reading-index="{index + 1}">')
        svg.append(f'<rect id="panel-bg-{panel_id}" x="{geo["x"]:g}" y="{geo["y"]:g}" width="{geo["width"]:g}" height="{geo["height"]:g}" rx="16" fill="{esc(fill)}" stroke="{esc(stroke)}" stroke-width="{3 if panel_id == "results" else 1.5}"/>')
        svg.append(f'<circle id="panel-letter-{panel_id}" cx="{geo["x"] + 27:g}" cy="{geo["y"] + 30:g}" r="18" fill="#263238"/>')
        svg.append(f'<text id="panel-letter-text-{panel_id}" x="{geo["x"] + 27:g}" y="{geo["y"] + 37:g}" text-anchor="middle" font-family="{esc(font)}" font-size="20" font-weight="700" fill="#FFFFFF">{chr(65 + index)}</text>')
        heading = str(panel.get("heading", PANEL_TITLES[panel_id]))
        svg.append(f'<text id="panel-heading-{panel_id}" x="{geo["x"] + 55:g}" y="{geo["y"] + 37:g}" font-family="{esc(font)}" font-size="18" font-weight="700" letter-spacing="0.5" fill="#263238">{esc(heading)}</text>')
        svg.append("</g>")
    svg.append("</g>")

    # Statement boxes are text-only; all visible claims require evidence and strength.
    statement_boxes: dict[str, list[tuple[float, float, float, float]]] = {key: [] for key in PANEL_ORDER}
    svg.append('<g id="layer-statements">')
    for panel_id in PANEL_ORDER:
        geo = panel_geometry[panel_id]
        statements = panel_map.get(panel_id, {}).get("statements", [])
        if not statements:
            errors.append(f"Panel {panel_id} lacks a source-backed statement")
            continue
        if len(statements) > 2:
            warnings.append(f"Panel {panel_id} has {len(statements)} statements; move detail to caption_only or omitted")
        local_y = 82.0
        for index, statement in enumerate(statements):
            text = str(statement.get("text", "")).strip()
            if not text or not statement.get("evidence_locator"):
                errors.append(f"{panel_id}.statements[{index}] needs text and evidence_locator")
            strength = statement.get("evidence_strength")
            if strength not in EVIDENCE_STRENGTHS:
                errors.append(f"{panel_id}.statements[{index}] has invalid evidence_strength")
            if len(text) > 240:
                warnings.append(f"{panel_id}.statements[{index}] is too long for a graphical abstract; shorten rather than shrink")
            suffix = " [inferred]" if strength == "inferred" else ""
            if strength == "qualified" and statement.get("qualification"):
                suffix = f' ({statement["qualification"]})'
            block, lines = text_block(f"statement-{panel_id}-{index + 1}", text + suffix, geo["x"] + 20, geo["y"] + local_y, geo["width"] - 40, 20, fill="#17212B" if strength != "inferred" else "#5B4B8A", family=font)
            svg.append(block)
            box_h = len(lines) * 25.6
            statement_boxes[panel_id].append((20, local_y - 20, geo["width"] - 40, box_h))
            local_y += box_h + 18
        if local_y > panel_h - 15:
            errors.append(f"Statements overflow panel {panel_id}; move detail off-canvas")
    svg.append("</g>")

    entities = spec.get("entities", [])
    relations = spec.get("relations", [])
    containers = spec.get("containers", [])
    entity_map = {item.get("id"): item for item in entities if isinstance(item, dict)}
    if len(entity_map) != len(entities) or None in entity_map:
        errors.append("Every entity needs a unique id")

    def global_entity(entity: dict[str, Any]) -> dict[str, Any]:
        panel_id = entity.get("panel")
        if panel_id not in panel_geometry:
            raise ValueError(f"Entity {entity.get('id')} has invalid panel {panel_id}")
        local = dict(entity)
        x, y, w, h = number(entity, ("x", "y", "width", "height"))
        geo = panel_geometry[panel_id]
        if x < 12 or y < 60 or x + w > geo["width"] - 12 or y + h > geo["height"] - 15 or w <= 0 or h <= 0:
            errors.append(f"Entity outside usable panel area: {entity.get('id')}")
        local.update({"x": geo["x"] + x, "y": geo["y"] + y})
        return local

    global_entities: dict[str, dict[str, Any]] = {}
    for entity in entities:
        try:
            global_entities[entity["id"]] = global_entity(entity)
            if not entity.get("label") or not entity.get("evidence_locator"):
                errors.append(f"Entity {entity.get('id')} needs exact label and evidence_locator")
        except (KeyError, ValueError) as exc:
            errors.append(str(exc))
    for index, first in enumerate(entities):
        for second in entities[index + 1:]:
            if first.get("panel") != second.get("panel"):
                continue
            try:
                a = global_entities[first["id"]]
                b = global_entities[second["id"]]
                if max(a["x"], b["x"]) < min(a["x"] + a["width"], b["x"] + b["width"]) and max(a["y"], b["y"]) < min(a["y"] + a["height"], b["y"] + b["height"]):
                    warnings.append(f"Overlapping entities: {first['id']} / {second['id']}")
            except (KeyError, ValueError):
                pass

    svg.append('<g id="layer-containers">')
    for container in containers:
        cid = container.get("id")
        panel_id = container.get("panel")
        if panel_id not in panel_geometry:
            errors.append(f"Container {cid} has invalid panel")
            continue
        try:
            x, y, w, h = number(container, ("x", "y", "width", "height"))
        except ValueError as exc:
            errors.append(str(exc))
            continue
        geo = panel_geometry[panel_id]
        if x < 10 or y < 60 or w <= 0 or h <= 0 or x + w > geo["width"] - 10 or y + h > geo["height"] - 12:
            errors.append(f"Container {cid} extends outside usable panel area")
        gx, gy = geo["x"] + x, geo["y"] + y
        svg.append(f'<rect id="{esc(cid)}" x="{gx:g}" y="{gy:g}" width="{w:g}" height="{h:g}" rx="12" fill="{esc(container.get("fill", "#FFFFFF"))}" fill-opacity="0.55" stroke="#697386" stroke-width="1.5" stroke-dasharray="6 4"/>')
        svg.append(f'<text id="label-{esc(cid)}" x="{gx + 10:g}" y="{gy + 22:g}" font-family="{esc(font)}" font-size="15" fill="#344054">{esc(container.get("label", cid))}</text>')
        members = set(container.get("entity_ids", []))
        for entity_id in members:
            entity = entity_map.get(entity_id)
            if not entity or entity.get("panel") != panel_id:
                errors.append(f"Container {cid} has missing or cross-panel member {entity_id}")
                continue
            ex, ey, ew, eh = number(entity, ("x", "y", "width", "height"))
            if ex < x or ey < y or ex + ew > x + w or ey + eh > y + h:
                errors.append(f"Entity {entity_id} is not geometrically contained in {cid}")
        for entity in entities:
            if entity.get("panel") != panel_id or entity.get("id") in members:
                continue
            ex, ey, ew, eh = number(entity, ("x", "y", "width", "height"))
            if ex >= x and ey >= y and ex + ew <= x + w and ey + eh <= y + h:
                errors.append(f"Entity {entity['id']} is visually but not semantically contained in {cid}")
    svg.append("</g>")

    used_relations: list[str] = []
    svg.append('<g id="layer-relations" fill="none" stroke="#263238" stroke-width="2.3">')
    for index, relation in enumerate(relations):
        rid = relation.get("id", f"relation-{index + 1}")
        edge_id = relation.get("svg_element_id", f"edge-{rid}")
        source_id = relation.get("source_id")
        target_id = relation.get("target_id")
        rtype = str(relation.get("type", "")).lower()
        if source_id not in global_entities or target_id not in global_entities:
            errors.append(f"Relation {rid} has unknown endpoints")
            continue
        if rtype not in RELATIONS:
            errors.append(f"Relation {rid} has unsupported type {rtype!r}")
            continue
        if not relation.get("evidence_locator"):
            errors.append(f"Relation {rid} lacks evidence_locator")
        strength = relation.get("evidence_strength", "direct")
        if strength not in EVIDENCE_STRENGTHS:
            errors.append(f"Relation {rid} has invalid evidence_strength")
        marker, dash, _ = RELATIONS[rtype]
        if strength == "inferred" or rtype == "inferred":
            dash = "7 5"
        try:
            source, target = global_entities[source_id], global_entities[target_id]
            sc = (source["x"] + source["width"] / 2, source["y"] + source["height"] / 2)
            tc = (target["x"] + target["width"] / 2, target["y"] + target["height"] / 2)
            start, end = boundary(source, *tc), boundary(target, *sc)
        except ValueError as exc:
            errors.append(str(exc))
            continue
        marker_attr = f' marker-end="url(#marker-{marker})"' if marker else ""
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        svg.append(f'<path id="{esc(edge_id)}" data-source-id="{esc(source_id)}" data-target-id="{esc(target_id)}" data-relation-type="{esc(rtype)}" data-evidence-strength="{esc(strength)}" d="M{start[0]:g} {start[1]:g}L{end[0]:g} {end[1]:g}"{marker_attr}{dash_attr}/>')
        used_relations.append("inferred" if strength == "inferred" and rtype != "correlation" else rtype)
        if relation.get("label"):
            mx, my = (start[0] + end[0]) / 2, (start[1] + end[1]) / 2
            svg.append(f'<text id="label-{esc(edge_id)}" x="{mx:g}" y="{my - 9:g}" text-anchor="middle" font-family="{esc(font)}" font-size="14" fill="#263238" stroke="none">{esc(relation["label"])}</text>')
    svg.append("</g>")

    svg.append('<g id="layer-entities">')
    for entity in entities:
        eid = entity.get("id")
        if eid not in global_entities:
            continue
        placed = global_entities[eid]
        x, y, w, h = placed["x"], placed["y"], placed["width"], placed["height"]
        fill = entity.get("fill", "#E8F1F8")
        stroke = entity.get("stroke", "#355C7D")
        if entity.get("shape") == "ellipse":
            svg.append(f'<ellipse id="{esc(eid)}" cx="{x + w / 2:g}" cy="{y + h / 2:g}" rx="{w / 2:g}" ry="{h / 2:g}" fill="{esc(fill)}" stroke="{esc(stroke)}" stroke-width="2"/>')
        else:
            svg.append(f'<rect id="{esc(eid)}" x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{esc(entity.get("radius", 10))}" fill="{esc(fill)}" stroke="{esc(stroke)}" stroke-width="2"/>')
    svg.append("</g>")
    svg.append('<g id="layer-entity-labels">')
    for entity in entities:
        eid = entity.get("id")
        if eid not in global_entities:
            continue
        placed = global_entities[eid]
        x, y, w, h = placed["x"], placed["y"], placed["width"], placed["height"]
        block, lines = text_block(f"label-{esc(eid)}", str(entity.get("label", eid)), x + w / 2, y + h / 2 - (len(wrap(str(entity.get("label", eid)), w - 12, 17)) - 1) * 10, w - 12, 17, weight=600, anchor="middle", family=font)
        svg.append(block)
        if len(lines) * 21.8 > h - 5:
            warnings.append(f"Entity label may overflow: {eid}")
    svg.append("</g>")

    chart_report: dict[str, Any] = {"present": bool(chart), "marks": [], "scientific_semantics_checked": None}
    if chart:
        panel_id = chart.get("panel", "results")
        if panel_id not in panel_geometry:
            errors.append("Chart panel is invalid")
            panel_id = "results"
        try:
            cx, cy, cw, ch = number(chart, ("x", "y", "width", "height"))
        except ValueError as exc:
            errors.append(str(exc))
            cx, cy, cw, ch = 20, 200, 300, 300
        geo = panel_geometry[panel_id]
        if cx < 12 or cy < 60 or cw < 160 or ch < 150 or cx + cw > geo["width"] - 12 or cy + ch > geo["height"] - 15:
            errors.append("Chart lies outside usable panel area or is too small")
        categories = chart.get("category_order", [])
        if not categories or len(set(categories)) != len(categories):
            errors.append("chart.category_order must be a nonempty unique list")
        series_ids = [item.get("id") for item in series_specs]
        if not series_ids or len(set(series_ids)) != len(series_ids) or None in series_ids:
            errors.append("chart.series requires unique nonempty IDs")
        rows, data_meta = load_chart(chart, base, errors)
        chart_report["source"] = data_meta
        cat_col = chart.get("category_column", "category")
        ser_col = chart.get("series_column", "series")
        val_col = chart.get("value_column", "value")
        display_col = chart.get("display_value_column")
        error_col = chart.get("error_column")
        values: dict[tuple[str, str], float | None] = {}
        displays: dict[tuple[str, str], str] = {}
        error_values: dict[tuple[str, str], float] = {}
        seen: Counter[tuple[str, str]] = Counter()
        for row_index, row in enumerate(rows, start=2):
            key = (row.get(ser_col, ""), row.get(cat_col, ""))
            seen[key] += 1
            if key[0] not in series_ids or key[1] not in categories:
                errors.append(f"Chart data row {row_index} has category/series outside declared order: {key}")
                continue
            raw_value = row.get(val_col, "").strip()
            if raw_value.upper() in {"", "NA", "N/A", "NAN", "NULL"}:
                values[key] = None
            else:
                try:
                    parsed = float(raw_value)
                    if not math.isfinite(parsed):
                        raise ValueError("non-finite")
                    values[key] = parsed
                except ValueError:
                    errors.append(f"Chart data row {row_index} has invalid numeric value {raw_value!r}")
                    values[key] = None
            displays[key] = row.get(display_col, "").strip() if display_col else ("" if values.get(key) is None else f'{values[key]:g}')
            if error_col and row.get(error_col, "").strip():
                try:
                    error_values[key] = float(row[error_col])
                    if error_values[key] < 0 or not math.isfinite(error_values[key]):
                        raise ValueError("invalid error")
                except ValueError:
                    errors.append(f"Chart data row {row_index} has invalid error value")
        for key, count in seen.items():
            if count > 1:
                errors.append(f"Duplicate chart rows for series/category: {key}")
        for series_id in series_ids:
            for category in categories:
                key = (series_id, category)
                if key not in values:
                    errors.append(f"Missing chart row for {key}; use an explicit source NA row for a true missing value")
        if error_col and not chart.get("error_semantics"):
            errors.append("chart.error_semantics is required when error_column is used (for example SD, SEM or 95% CI from source)")
        numeric_values = [v for v in values.values() if v is not None]
        low = min([0.0] + numeric_values + [values[k] - error_values.get(k, 0.0) for k in values if values[k] is not None])
        high = max([0.0] + numeric_values + [values[k] + error_values.get(k, 0.0) for k in values if values[k] is not None])
        if high == low:
            high = low + 1.0
        ticks = nice_ticks(low, high)
        axis_min, axis_max = ticks[0], ticks[-1]
        if "y_min" in chart:
            axis_min = float(chart["y_min"])
        if "y_max" in chart:
            axis_max = float(chart["y_max"])
        error_extents = [values[k] - error_values.get(k, 0.0) for k in values if values[k] is not None] + [values[k] + error_values.get(k, 0.0) for k in values if values[k] is not None]
        if axis_max <= axis_min or any(v < axis_min or v > axis_max for v in numeric_values + error_extents) or not (axis_min <= 0 <= axis_max):
            errors.append("Chart y-axis bounds must contain zero, all source values and supplied error extents")
        ticks = [v for v in ticks if axis_min <= v <= axis_max]
        if axis_min not in ticks:
            ticks.insert(0, axis_min)
        if axis_max not in ticks:
            ticks.append(axis_max)
        gx, gy = geo["x"] + cx, geo["y"] + cy
        svg.append('<g id="layer-chart">')
        svg.append(f'<rect id="chart-bg" x="{gx:g}" y="{gy:g}" width="{cw:g}" height="{ch:g}" fill="#FFFFFF" stroke="#D4DCE6"/>')
        plot_x, plot_y = gx + 64, gy + 52
        plot_w, plot_h = max(30, cw - 82), max(30, ch - 122)
        if not (axis_min <= 0 <= axis_max):
            errors.append("Bar chart axis must include a zero baseline")
        def sy(value: float) -> float:
            return plot_y + plot_h - (value - axis_min) / (axis_max - axis_min) * plot_h
        for tick in ticks:
            yy = sy(tick)
            svg.append(f'<line id="grid-{tick_label(tick).replace("-", "neg").replace(".", "p")}" x1="{plot_x:g}" y1="{yy:g}" x2="{plot_x + plot_w:g}" y2="{yy:g}" stroke="#DDE3EA" stroke-width="1"/>')
            svg.append(f'<text x="{plot_x - 8:g}" y="{yy + 4:g}" text-anchor="end" font-family="{esc(font)}" font-size="12" fill="#475467">{esc(tick_label(tick))}</text>')
        zero_y = sy(0)
        svg.append(f'<line id="chart-zero-baseline" x1="{plot_x:g}" y1="{zero_y:g}" x2="{plot_x + plot_w:g}" y2="{zero_y:g}" stroke="#263238" stroke-width="1.5"/>')
        svg.append(f'<line id="chart-y-axis" x1="{plot_x:g}" y1="{plot_y:g}" x2="{plot_x:g}" y2="{plot_y + plot_h:g}" stroke="#263238" stroke-width="1.2"/>')
        axis_label = chart.get("axis_label")
        if not axis_label or not chart.get("unit"):
            errors.append("chart.axis_label and chart.unit are required; use unit=dimensionless only when applicable")
        svg.append(f'<text id="chart-axis-label" x="{gx + 16:g}" y="{plot_y + plot_h / 2:g}" transform="rotate(-90 {gx + 16:g} {plot_y + plot_h / 2:g})" text-anchor="middle" font-family="{esc(font)}" font-size="14" fill="#263238">{esc(axis_label)}</text>')
        group_w = plot_w / max(1, len(categories))
        bar_w = group_w * 0.72 / max(1, len(series_specs))
        for ci, category in enumerate(categories):
            center = plot_x + group_w * (ci + 0.5)
            label_svg, _ = text_block(f"category-{ci + 1}", str(category), center, plot_y + plot_h + 21, group_w - 4, 13, anchor="middle", family=font)
            svg.append(label_svg)
            for si, series in enumerate(series_specs):
                sid = series["id"]
                key = (sid, category)
                value = values.get(key)
                mark_id = f"bar-{sid}-{ci + 1}"
                if value is None:
                    svg.append(f'<text id="{esc(mark_id)}-missing" x="{center:g}" y="{zero_y - 7:g}" text-anchor="middle" font-family="{esc(font)}" font-size="12" fill="#667085">NA</text>')
                    continue
                x = center - (len(series_specs) * bar_w) / 2 + si * bar_w
                y_value = sy(value)
                bar_y, bar_h = min(zero_y, y_value), abs(zero_y - y_value)
                svg.append(f'<rect id="{esc(mark_id)}" data-series="{esc(sid)}" data-category="{esc(category)}" data-value="{value:g}" x="{x:g}" y="{bar_y:g}" width="{bar_w * 0.9:g}" height="{bar_h:g}" fill="url(#pattern-{esc(sid)})" stroke="#263238" stroke-width="0.8"/>')
                chart_report["marks"].append({"id": mark_id, "series": sid, "category": category, "value": value, "display": displays.get(key, ""), "source_column": val_col})
                if error_col and key in error_values:
                    err = error_values[key]
                    ey1, ey2 = sy(value - err), sy(value + err)
                    mid = x + bar_w * 0.45
                    svg.append(f'<path id="error-{esc(sid)}-{ci + 1}" d="M{mid:g} {ey1:g}V{ey2:g}M{mid - 4:g} {ey1:g}H{mid + 4:g}M{mid - 4:g} {ey2:g}H{mid + 4:g}" fill="none" stroke="#263238" stroke-width="1"/>')
                label = displays.get(key, "")
                if label:
                    label_y = y_value - 6 if value >= 0 else y_value + 15
                    svg.append(f'<text id="value-{esc(sid)}-{ci + 1}" x="{x + bar_w * 0.45:g}" y="{label_y:g}" text-anchor="middle" font-family="{esc(font)}" font-size="11" fill="#263238">{esc(label)}</text>')
        legend_x = plot_x
        for si, series in enumerate(series_specs):
            sid = series["id"]
            lx = legend_x + si * max(120, plot_w / max(1, len(series_specs)))
            svg.append(f'<rect id="chart-legend-{esc(sid)}" x="{lx:g}" y="{gy + 15:g}" width="18" height="14" fill="url(#pattern-{esc(sid)})" stroke="#263238"/>')
            svg.append(f'<text x="{lx + 24:g}" y="{gy + 27:g}" font-family="{esc(font)}" font-size="13" fill="#263238">{esc(series.get("label", sid))}</text>')
        if error_col:
            svg.append(f'<text id="chart-error-note" x="{gx + cw - 10:g}" y="{gy + ch - 8:g}" text-anchor="end" font-family="{esc(font)}" font-size="11" fill="#475467">Error bars: {esc(chart.get("error_semantics", "unspecified"))}</text>')
        svg.append("</g>")
        chart_report.update({"categories": categories, "series": series_ids, "unit": chart.get("unit"), "axis_label": axis_label, "missing_values": sum(v is None for v in values.values()), "encoding": "bar length from a zero baseline; equal bar widths; no area encoding"})
        # Approximate collision checks use declared layout boxes.
        for entity in entities:
            if entity.get("panel") != panel_id:
                continue
            ex, ey, ew, eh = number(entity, ("x", "y", "width", "height"))
            if max(cx, ex) < min(cx + cw, ex + ew) and max(cy, ey) < min(cy + ch, ey + eh):
                warnings.append(f"Chart overlaps entity {entity['id']}")
        for sx, sy0, sw, sh in statement_boxes[panel_id]:
            if max(cx, sx) < min(cx + cw, sx + sw) and max(cy, sy0) < min(cy + ch, sy0 + sh):
                warnings.append("Chart overlaps a statement; move the chart down or shorten the statement")

    svg.append('<g id="layer-scale-bars">')
    for scale in spec.get("scale_bars", []):
        sid = scale.get("id")
        panel_id = scale.get("panel")
        if not sid or panel_id not in panel_geometry or not scale.get("label") or not scale.get("evidence_locator"):
            errors.append(f"Scale bar {sid} needs id, valid panel, exact label and evidence_locator")
            continue
        try:
            x, y, length = number(scale, ("x", "y", "length"))
        except ValueError as exc:
            errors.append(str(exc))
            continue
        geo = panel_geometry[panel_id]
        if length <= 0 or x < 12 or x + length > geo["width"] - 12 or y < 60 or y > geo["height"] - 20:
            errors.append(f"Scale bar {sid} lies outside usable panel area")
            continue
        gx, gy = geo["x"] + x, geo["y"] + y
        svg.append(f'<path id="{esc(sid)}" d="M{gx:g} {gy - 5:g}V{gy:g}H{gx + length:g}V{gy - 5:g}" fill="none" stroke="#263238" stroke-width="2"/>')
        svg.append(f'<text id="label-{esc(sid)}" x="{gx + length / 2:g}" y="{gy - 10:g}" text-anchor="middle" font-family="{esc(font)}" font-size="13" fill="#263238">{esc(scale["label"])}</text>')
    svg.append("</g>")

    legend_items = list(dict.fromkeys(used_relations))
    svg.append('<g id="layer-relation-legend">')
    lx, ly = margin, height - 76
    for index, rtype in enumerate(legend_items):
        marker, dash, label = RELATIONS[rtype]
        x = lx + index * 205
        marker_attr = f' marker-end="url(#marker-{marker})"' if marker else ""
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        svg.append(f'<path id="legend-{esc(rtype)}" d="M{x:g} {ly:g}H{x + 45:g}" fill="none" stroke="#263238" stroke-width="2.3"{marker_attr}{dash_attr}/>')
        svg.append(f'<text x="{x + 54:g}" y="{ly + 5:g}" font-family="{esc(font)}" font-size="13" fill="#263238">{esc(label)}</text>')
    svg.append("</g>")
    notes = []
    if spec.get("schematic_note"):
        notes.append(str(spec["schematic_note"]))
    if spec.get("abbreviations"):
        notes.append("Abbreviations: " + "; ".join(f'{item["abbr"]} = {item["definition"]}' for item in spec["abbreviations"] if item.get("abbr") and item.get("definition")))
    note_svg, note_lines = text_block("figure-note", " | ".join(notes), margin, height - 40, width - 2 * margin, 13, fill="#475467", family=font)
    svg.append(f'<g id="layer-annotations">{note_svg}</g>')
    if len(note_lines) > 2:
        warnings.append("Footer notes may overflow; move definitions to caption_only")
    svg.append("</svg>")

    all_ids = [item.get("id") for item in entities + containers + relations if isinstance(item, dict)]
    duplicates = sorted(key for key, count in Counter(all_ids).items() if key and count > 1)
    if duplicates:
        errors.append(f"Duplicate scientific element IDs: {duplicates}")
    report = {
        "success": not errors,
        "errors": errors,
        "warnings": warnings,
        "case_id": spec.get("case_id"),
        "reading_order": list(PANEL_ORDER),
        "panel_ids": [f"panel-{item}" for item in PANEL_ORDER],
        "entity_count": len(entities),
        "relation_count": len(relations),
        "scale_bar_count": len(spec.get("scale_bars", [])),
        "chart": chart_report,
        "deterministic_svg": True,
        "scientific_semantics_checked": None,
        "visual_inspection": None,
        "note": "Geometry and mapping checks do not establish scientific correctness. Resolve warnings and inspect rendered output.",
    }
    return "\n".join(svg) + "\n", report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", help="JSON graphical-abstract specification")
    parser.add_argument("--output", required=True, help="Editable layered SVG destination")
    parser.add_argument("--report", required=True, help="Layout/mapping JSON report")
    args = parser.parse_args()
    spec_path = Path(args.spec).resolve()
    report_path = Path(args.report).resolve()
    try:
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        svg, report = render(spec, spec_path.parent)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        if report["errors"]:
            print(json.dumps(report, ensure_ascii=False), file=sys.stderr)
            return 2
        output = Path(args.output).resolve()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(svg, encoding="utf-8", newline="\n")
        print(json.dumps({"success": True, "output": str(output), "report": str(report_path), "warnings": report["warnings"]}, ensure_ascii=False))
        return 0
    except Exception as exc:
        failure = {"success": False, "errors": [f"{type(exc).__name__}: {exc}"], "scientific_semantics_checked": None}
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(failure, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(failure, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
