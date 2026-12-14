#!/usr/bin/env python3
"""Deterministic source-value charts with bidirectional row/SVG mapping.

Standard library only. The renderer transcribes supplied values; it does not
choose statistics, aggregate rows, infer error-bar meaning, or validate science.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
import math
import sys
from collections import Counter
from pathlib import Path
from typing import Any

VERSION = "1.0.0"


def esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json(value: Any, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def number(raw: Any, locator: str) -> float:
    if raw is None or not str(raw).strip():
        raise ValueError(f"Missing numeric value at {locator}")
    try:
        value = float(str(raw).strip())
    except ValueError as exc:
        raise ValueError(f"Non-numeric value {raw!r} at {locator}") from exc
    if not math.isfinite(value):
        raise ValueError(f"Non-finite value at {locator}")
    return value


def load_table(path: Path) -> tuple[list[str], list[dict[str, Any]]]:
    """Read CSV while retaining physical CSV lines and stable source fields."""
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle)
        try:
            header = next(reader)
        except StopIteration as exc:
            raise ValueError("CSV is empty") from exc
        if not header or any(not item.strip() for item in header):
            raise ValueError("CSV header contains an empty field name")
        duplicates = sorted(key for key, count in Counter(header).items() if count > 1)
        if duplicates:
            raise ValueError(f"Duplicate CSV columns: {duplicates}")
        rows: list[dict[str, Any]] = []
        previous_end = reader.line_num
        for values in reader:
            start, end = previous_end + 1, reader.line_num
            previous_end = end
            if not values or all(not value.strip() for value in values):
                continue
            if len(values) != len(header):
                raise ValueError(f"CSV lines {start}-{end}: expected {len(header)} fields, got {len(values)}")
            rows.append({"values": dict(zip(header, values)), "line_start": start, "line_end": end})
    if not rows:
        raise ValueError("CSV contains no data rows")
    return header, rows


def ordered_values(rows: list[dict[str, Any]], column: str) -> list[str]:
    return list(dict.fromkeys(str(row["values"][column]) for row in rows))


def check_order(name: str, requested: Any, observed: list[str]) -> list[str]:
    if requested is None:
        return observed
    if not isinstance(requested, list) or not all(isinstance(item, str) for item in requested):
        raise ValueError(f"{name} must be an array of exact source labels")
    if len(requested) != len(set(requested)) or set(requested) != set(observed):
        raise ValueError(f"{name} must contain each observed label exactly once; observed={observed}")
    return requested


def nice_step(raw: float) -> float:
    if raw <= 0 or not math.isfinite(raw):
        return 1.0
    exponent = math.floor(math.log10(raw))
    fraction = raw / (10 ** exponent)
    nice = 1 if fraction <= 1 else 2 if fraction <= 2 else 2.5 if fraction <= 2.5 else 5 if fraction <= 5 else 10
    return nice * (10 ** exponent)


def ticks(lo: float, hi: float, count: int) -> list[float]:
    step = nice_step((hi - lo) / max(2, count - 1))
    first = math.ceil((lo - step * 1e-9) / step) * step
    result = []
    current = first
    while current <= hi + step * 1e-9 and len(result) < 100:
        result.append(0.0 if abs(current) < step * 1e-10 else current)
        current += step
    if len(result) < 2:
        result = [lo, hi]
    return result


def auto_domain(values: list[float], include_zero: bool, headroom: bool) -> tuple[float, float]:
    lo, hi = min(values), max(values)
    if include_zero:
        lo, hi = min(lo, 0.0), max(hi, 0.0)
    if lo == hi:
        pad = max(1.0, abs(lo) * 0.1)
        lo, hi = lo - pad, hi + pad
    if headroom:
        span = hi - lo
        if hi > 0:
            hi += span * 0.08
        if lo < 0:
            lo -= span * 0.04
    step = nice_step((hi - lo) / 4)
    return math.floor(lo / step) * step, math.ceil(hi / step) * step


def fmt(value: float) -> str:
    if abs(value) >= 1e6 or (value and abs(value) < 1e-3):
        return f"{value:.2e}"
    text = f"{value:.10g}"
    return "0" if text == "-0" else text


def axis_label(axis: dict[str, Any], name: str) -> str:
    label = axis.get("label")
    if not isinstance(label, str) or not label.strip():
        raise ValueError(f"{name}.label is required")
    unit = axis.get("unit", "")
    if not isinstance(unit, str):
        raise ValueError(f"{name}.unit must be a string")
    return f"{label} ({unit})" if unit.strip() else label


def marker_svg(marker: str, x: float, y: float, size: float, fill: str, stroke: str, element_id: str, attrs: str) -> str:
    common = f'id="{element_id}" {attrs} fill="{esc(fill)}" stroke="{esc(stroke)}" stroke-width="1.2"'
    if marker == "square":
        return f'<rect {common} x="{x-size:g}" y="{y-size:g}" width="{2*size:g}" height="{2*size:g}"/>'
    if marker == "triangle":
        points = f"{x:g},{y-size:g} {x-size:g},{y+size:g} {x+size:g},{y+size:g}"
        return f'<polygon {common} points="{points}"/>'
    if marker == "diamond":
        points = f"{x:g},{y-size:g} {x-size:g},{y:g} {x:g},{y+size:g} {x+size:g},{y:g}"
        return f'<polygon {common} points="{points}"/>'
    if marker == "circle":
        return f'<circle {common} cx="{x:g}" cy="{y:g}" r="{size:g}"/>'
    raise ValueError(f"Unsupported marker {marker!r}")


def deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    result = dict(base)
    for key, value in override.items():
        result[key] = deep_merge(result[key], value) if isinstance(value, dict) and isinstance(result.get(key), dict) else value
    return result


DEFAULT_STYLE: dict[str, Any] = {
    "canvas": {"width": 1000, "height": 650, "physical_width": "180mm", "physical_height": "117mm", "background": "#ffffff"},
    "font": {"family": "Arial, Noto Sans CJK SC, Microsoft YaHei, sans-serif", "title_size": 24, "axis_size": 18, "tick_size": 14, "legend_size": 15, "annotation_size": 12},
    "layout": {"left": 115, "right": 40, "top": 85, "bottom": 115},
    "axis": {"stroke": "#222222", "width": 1.5, "tick_count": 5, "grid": True, "grid_color": "#d9dee5"},
    "series": {"palette": ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#F0E442", "#000000"], "markers": ["circle", "square", "triangle", "diamond"], "dashes": ["", "7 4", "2 3", "10 3 2 3"], "overrides": {}, "line_width": 2.5, "marker_size": 6, "bar_opacity": 0.88},
    "labels": {"value_decimals": None, "x_rotation": None},
}


def render_chart(spec: dict[str, Any], data_path: Path, style_path: Path | None) -> tuple[str, dict[str, Any]]:
    if not isinstance(spec.get("case_id"), str) or not spec["case_id"].strip():
        raise ValueError("case_id must be a nonempty string copied from the actual case")
    chart_type = spec.get("chart_type")
    if chart_type not in {"bar", "line", "scatter"}:
        raise ValueError("chart_type must be bar, line, or scatter")
    data_spec = spec.get("data")
    if not isinstance(data_spec, dict):
        raise ValueError("data must be an object")
    x_column, y_column = data_spec.get("x_column"), data_spec.get("y_column")
    if not isinstance(x_column, str) or not isinstance(y_column, str):
        raise ValueError("data.x_column and data.y_column are required")
    series_column = data_spec.get("series_column")
    if series_column is not None and not isinstance(series_column, str):
        raise ValueError("data.series_column must be a string")
    error_column = data_spec.get("error_column")
    low_column, high_column = data_spec.get("error_low_column"), data_spec.get("error_high_column")
    if error_column and (low_column or high_column):
        raise ValueError("Use either error_column or error_low_column/error_high_column, not both")
    if bool(low_column) != bool(high_column):
        raise ValueError("Asymmetric errors require both error_low_column and error_high_column")
    n_column = data_spec.get("n_column")
    source_row_column = data_spec.get("source_row_column")
    error_spec = spec.get("error", {})
    if (error_column or low_column) and (not isinstance(error_spec, dict) or not isinstance(error_spec.get("kind"), str) or not error_spec["kind"].strip()):
        raise ValueError("A string error.kind is required when an error column is used; never infer SD/SEM/CI")
    if not isinstance(error_spec, dict):
        raise ValueError("error must be an object")
    if n_column and (not isinstance(spec.get("sample_size"), dict) or not isinstance(spec["sample_size"].get("meaning"), str) or not spec["sample_size"]["meaning"].strip()):
        raise ValueError("sample_size.meaning is required when n_column is used; state 'not specified in source' when appropriate")
    x_axis, y_axis = spec.get("x_axis"), spec.get("y_axis")
    if not isinstance(x_axis, dict) or not isinstance(y_axis, dict):
        raise ValueError("x_axis and y_axis objects are required")
    if y_axis.get("scale", "linear") != "linear" or x_axis.get("scale", "linear") != "linear":
        raise ValueError("Only linear axes are supported; transform/log axes require an explicit reviewed extension")
    x_type = x_axis.get("type", "category" if chart_type == "bar" else "number")
    if x_type not in {"category", "number"}:
        raise ValueError("x_axis.type must be category or number")
    if chart_type == "bar" and x_type != "category":
        raise ValueError("Bar charts require categorical x values")

    header, rows = load_table(data_path)
    data_hash = sha256(data_path)
    required = [x_column, y_column] + [item for item in [series_column, error_column, low_column, high_column, n_column, source_row_column] if item]
    missing = [column for column in required if column not in header]
    if missing:
        raise ValueError(f"Missing source columns: {missing}")

    style = dict(DEFAULT_STYLE)
    if style_path:
        loaded_style = json.loads(style_path.read_text(encoding="utf-8"))
        if not isinstance(loaded_style, dict):
            raise ValueError("Style must be a JSON object")
        style = deep_merge(DEFAULT_STYLE, loaded_style)
    canvas, font, layout, axis_style, series_style = (style[key] for key in ["canvas", "font", "layout", "axis", "series"])
    width, height = number(canvas.get("width"), "style.canvas.width"), number(canvas.get("height"), "style.canvas.height")
    left, right = number(layout.get("left"), "layout.left"), number(layout.get("right"), "layout.right")
    top, bottom = number(layout.get("top"), "layout.top"), number(layout.get("bottom"), "layout.bottom")
    plot_left, plot_right = left, width - right
    plot_top, plot_bottom = top, height - bottom
    if min(width, height, plot_right - plot_left, plot_bottom - plot_top) <= 0:
        raise ValueError("Canvas/layout leaves no positive plot area")

    series_labels = ordered_values(rows, series_column) if series_column else [str(spec.get("series_label", y_column))]
    series_labels = check_order("series_order", spec.get("series_order"), series_labels)
    categories = ordered_values(rows, x_column) if x_type == "category" else []
    if categories:
        categories = check_order("category_order", spec.get("category_order"), categories)
    palette = series_style.get("palette", [])
    markers = series_style.get("markers", [])
    dashes = series_style.get("dashes", [])
    overrides = series_style.get("overrides", {})
    if not isinstance(overrides, dict):
        raise ValueError("series.overrides must be an object keyed by exact series label")
    unknown_overrides = sorted(set(overrides) - set(series_labels))
    if unknown_overrides:
        raise ValueError(f"Style overrides name unknown series: {unknown_overrides}")
    series_info: dict[str, dict[str, Any]] = {}
    for index, label in enumerate(series_labels):
        override = overrides.get(label, {})
        if not isinstance(override, dict):
            raise ValueError(f"Style override for series {label!r} must be an object")
        color = override.get("color", palette[index % len(palette)])
        marker = override.get("marker", "square" if chart_type == "bar" else markers[index % len(markers)])
        dash = override.get("dash", dashes[index % len(dashes)] if chart_type == "line" else "")
        unknown_override_fields = sorted(set(override) - {"color", "marker", "dash"})
        if unknown_override_fields:
            raise ValueError(f"Style override for series {label!r} has unsupported fields: {unknown_override_fields}")
        series_info[label] = {"index": index, "label": label, "color": color, "marker": marker, "dash": dash,
                              "legend_id": f"legend-series-{index}", "path_id": f"series-path-{index}" if chart_type == "line" else None, "mark_ids": []}

    parsed_rows: list[dict[str, Any]] = []
    seen_bar_keys: set[tuple[str, str]] = set()
    for index, row in enumerate(rows, 1):
        raw = row["values"]
        locator = f"CSV lines {row['line_start']}-{row['line_end']}"
        series = str(raw[series_column]) if series_column else series_labels[0]
        x_raw = str(raw[x_column])
        if not x_raw.strip():
            raise ValueError(f"Missing x value at {locator}")
        x: float | str = number(x_raw, f"{locator}, column {x_column}") if x_type == "number" else x_raw
        if x_type == "category" and x not in categories:
            raise ValueError(f"Unknown category at {locator}")
        if series not in series_info:
            raise ValueError(f"Unknown series at {locator}")
        if chart_type == "bar":
            key = (str(x), series)
            if key in seen_bar_keys:
                raise ValueError(f"Duplicate bar category/series row at {locator}; aggregate only when explicitly requested")
            seen_bar_keys.add(key)
        y = number(raw[y_column], f"{locator}, column {y_column}")
        if error_column:
            low = high = number(raw[error_column], f"{locator}, column {error_column}")
        elif low_column:
            low = number(raw[low_column], f"{locator}, column {low_column}")
            high = number(raw[high_column], f"{locator}, column {high_column}")
        else:
            low = high = None
        if low is not None and (low < 0 or high < 0):
            raise ValueError(f"Error magnitudes must be nonnegative at {locator}")
        n_value: int | None = None
        if n_column:
            n_number = number(raw[n_column], f"{locator}, column {n_column}")
            if n_number < 0 or not n_number.is_integer():
                raise ValueError(f"Sample size must be a nonnegative integer at {locator}")
            n_value = int(n_number)
        original_row = str(raw[source_row_column]).strip() if source_row_column else None
        if source_row_column and not original_row:
            raise ValueError(f"Empty original source row at {locator}")
        parsed_rows.append({"index": index, "row": row, "series": series, "x": x, "x_raw": x_raw, "y_raw": str(raw[y_column]),
                            "y": y, "error_low": low, "error_high": high, "n": n_value, "original_row": original_row})

    y_values = [row["y"] for row in parsed_rows]
    y_extent = y_values + [row["y"] + sign * row[key] for row in parsed_rows if row["error_low"] is not None for key, sign in [("error_low", -1), ("error_high", 1)]]
    show_values = bool(spec.get("show_values", chart_type == "bar"))
    show_n = bool(spec.get("show_n", n_column is not None))
    y_min, y_max = auto_domain(y_extent, chart_type == "bar", show_values or show_n)
    if "min" in y_axis and y_axis["min"] is not None:
        y_min = number(y_axis["min"], "y_axis.min")
    if "max" in y_axis and y_axis["max"] is not None:
        y_max = number(y_axis["max"], "y_axis.max")
    if y_min >= y_max:
        raise ValueError("y_axis min must be less than max")
    if min(y_extent) < y_min - 1e-9 or max(y_extent) > y_max + 1e-9:
        raise ValueError("Explicit y-axis limits clip a value or error bar; adjust limits or disclose a requested alternative")
    if chart_type == "bar" and not (y_min <= 0 <= y_max):
        raise ValueError("Bar chart domain must include the zero baseline")
    if x_type == "number":
        x_values = [float(row["x"]) for row in parsed_rows]
        x_min, x_max = auto_domain(x_values, False, False)
        if x_axis.get("min") is not None:
            x_min = number(x_axis["min"], "x_axis.min")
        if x_axis.get("max") is not None:
            x_max = number(x_axis["max"], "x_axis.max")
        if x_min >= x_max or min(x_values) < x_min or max(x_values) > x_max:
            raise ValueError("Invalid or clipping numeric x-axis limits")
    else:
        x_min = x_max = None

    def y_pix(value: float) -> float:
        return plot_bottom - (value - y_min) / (y_max - y_min) * (plot_bottom - plot_top)

    def x_pix(value: float) -> float:
        assert x_min is not None and x_max is not None
        return plot_left + (value - x_min) / (x_max - x_min) * (plot_right - plot_left)

    y_ticks = ticks(y_min, y_max, int(axis_style.get("tick_count", 5)))
    x_ticks = ticks(x_min, x_max, int(axis_style.get("tick_count", 5))) if x_type == "number" else []
    title = str(spec.get("title", y_axis.get("label")))
    font_family = font.get("family")
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{esc(canvas.get("physical_width", width))}" height="{esc(canvas.get("physical_height", height))}" viewBox="0 0 {width:g} {height:g}" role="img" aria-labelledby="figure-title figure-desc">',
           f'<title id="figure-title">{esc(title)}</title><desc id="figure-desc">Source-value chart. Every mark has data-mapping-id; see data_mapping.json. Data SHA-256: {data_hash}</desc>',
           f'<g id="layer-background"><rect id="background" x="0" y="0" width="{width:g}" height="{height:g}" fill="{esc(canvas.get("background"))}"/></g>',
           f'<g id="layer-title"><text id="chart-title" x="{width/2:g}" y="38" text-anchor="middle" font-family="{esc(font_family)}" font-size="{number(font.get("title_size"), "font.title_size"):g}" fill="#17212b">{esc(title)}</text></g>',
           '<g id="layer-grid">']
    for tick in y_ticks:
        y = y_pix(tick)
        if axis_style.get("grid"):
            svg.append(f'<line id="grid-y-{fmt(tick)}" x1="{plot_left:g}" y1="{y:g}" x2="{plot_right:g}" y2="{y:g}" stroke="{esc(axis_style.get("grid_color"))}" stroke-width="0.8"/>')
    svg.append('</g><g id="layer-axes">')
    svg.append(f'<line id="axis-y" x1="{plot_left:g}" y1="{plot_top:g}" x2="{plot_left:g}" y2="{plot_bottom:g}" stroke="{esc(axis_style.get("stroke"))}" stroke-width="{number(axis_style.get("width"), "axis.width"):g}"/>')
    svg.append(f'<line id="axis-x" x1="{plot_left:g}" y1="{plot_bottom:g}" x2="{plot_right:g}" y2="{plot_bottom:g}" stroke="{esc(axis_style.get("stroke"))}" stroke-width="{number(axis_style.get("width"), "axis.width"):g}"/>')
    svg.append('</g><g id="layer-axis-labels">')
    tick_size = number(font.get("tick_size"), "font.tick_size")
    for tick in y_ticks:
        y = y_pix(tick)
        svg.append(f'<text id="tick-y-{fmt(tick)}" x="{plot_left-10:g}" y="{y+5:g}" text-anchor="end" font-family="{esc(font_family)}" font-size="{tick_size:g}" fill="#222222">{fmt(tick)}</text>')
    category_band = (plot_right - plot_left) / len(categories) if categories else None
    for index, category in enumerate(categories):
        assert category_band is not None
        x = plot_left + (index + 0.5) * category_band
        rotation = style.get("labels", {}).get("x_rotation")
        if rotation is None:
            rotation = -25 if len(category) * tick_size * 0.6 > category_band * 0.9 else 0
        transform = f' transform="rotate({number(rotation, "labels.x_rotation"):g} {x:g} {plot_bottom+25:g})"' if rotation else ""
        anchor = "end" if number(rotation, "labels.x_rotation") < 0 else "middle"
        svg.append(f'<text id="tick-x-category-{index}" x="{x:g}" y="{plot_bottom+25:g}" text-anchor="{anchor}" font-family="{esc(font_family)}" font-size="{tick_size:g}" fill="#222222"{transform}>{esc(category)}</text>')
    for tick in x_ticks:
        x = x_pix(tick)
        svg.append(f'<text id="tick-x-{fmt(tick)}" x="{x:g}" y="{plot_bottom+25:g}" text-anchor="middle" font-family="{esc(font_family)}" font-size="{tick_size:g}" fill="#222222">{fmt(tick)}</text>')
    x_text, y_text = axis_label(x_axis, "x_axis"), axis_label(y_axis, "y_axis")
    svg.append(f'<text id="label-x-axis" x="{(plot_left+plot_right)/2:g}" y="{height-52:g}" text-anchor="middle" font-family="{esc(font_family)}" font-size="{number(font.get("axis_size"), "font.axis_size"):g}" fill="#17212b">{esc(x_text)}</text>')
    svg.append(f'<text id="label-y-axis" x="25" y="{(plot_top+plot_bottom)/2:g}" text-anchor="middle" transform="rotate(-90 25 {(plot_top+plot_bottom)/2:g})" font-family="{esc(font_family)}" font-size="{number(font.get("axis_size"), "font.axis_size"):g}" fill="#17212b">{esc(y_text)}</text>')
    svg.append('</g>')

    if x_type == "category":
        assert category_band is not None
        group_band = category_band * 0.82
        bar_width = group_band / len(series_labels) if chart_type == "bar" else 0

        def row_x(row: dict[str, Any]) -> float:
            category_index = categories.index(str(row["x"]))
            center = plot_left + (category_index + 0.5) * category_band
            if chart_type == "bar":
                series_index = series_info[row["series"]]["index"]
                return center - group_band / 2 + (series_index + 0.5) * bar_width
            return center
    else:
        bar_width = 0

        def row_x(row: dict[str, Any]) -> float:
            return x_pix(float(row["x"]))

    svg.append('<g id="layer-series-lines">')
    if chart_type == "line":
        for series in series_labels:
            points = [(row_x(row), y_pix(row["y"])) for row in parsed_rows if row["series"] == series]
            path = "M" + " L".join(f"{x:g} {y:g}" for x, y in points)
            info = series_info[series]
            dash = f' stroke-dasharray="{esc(info["dash"])}"' if info["dash"] else ""
            svg.append(f'<path id="{info["path_id"]}" data-series="{esc(series)}" d="{path}" fill="none" stroke="{esc(info["color"])}" stroke-width="{number(series_style.get("line_width"), "series.line_width"):g}"{dash}/>')
    svg.append('</g><g id="layer-marks">')
    forward: list[dict[str, Any]] = []
    reverse: dict[str, str] = {}
    source_row_index: dict[str, list[str]] = {}
    svg_errors: list[str] = []
    svg_labels: list[str] = []
    annotation_size = number(font.get("annotation_size"), "font.annotation_size")
    value_decimals = style.get("labels", {}).get("value_decimals")
    for row in parsed_rows:
        index, series = row["index"], row["series"]
        info = series_info[series]
        mapping_id, mark_id = f"map-{index:04d}", f"mark-{index:04d}"
        x, y = row_x(row), y_pix(row["y"])
        attrs = f'data-mapping-id="{mapping_id}" data-source-row="{row["row"]["line_start"]}" data-series="{esc(series)}" data-x="{esc(row["x_raw"])}" data-y="{esc(row["y_raw"])}"'
        geometry: dict[str, Any]
        if chart_type == "bar":
            baseline = y_pix(0)
            rect_y, rect_height = min(y, baseline), abs(baseline - y)
            geometry = {"type": "rect", "x": x - bar_width / 2, "y": rect_y, "width": bar_width, "height": rect_height, "baseline_y": baseline}
            mark = f'<rect id="{mark_id}" {attrs} x="{x-bar_width/2:g}" y="{rect_y:g}" width="{bar_width:g}" height="{rect_height:g}" fill="{esc(info["color"])}" fill-opacity="{number(series_style.get("bar_opacity"), "series.bar_opacity"):g}" stroke="{esc(info["color"])}" stroke-width="1"/>'
        else:
            size = number(series_style.get("marker_size"), "series.marker_size")
            geometry = {"type": info["marker"], "cx": x, "cy": y, "size": size}
            mark = marker_svg(info["marker"], x, y, size, info["color"], info["color"], mark_id, attrs)
        svg.append(mark)
        info["mark_ids"].append(mark_id)
        source_fields: dict[str, Any] = {"x": {"column": x_column, "raw": row["x_raw"]}, "y": {"column": y_column, "raw": row["y_raw"]}}
        if series_column:
            source_fields["series"] = {"column": series_column, "raw": series}
        if error_column:
            source_fields["error_symmetric"] = {"column": error_column, "raw": row["row"]["values"][error_column]}
        if low_column:
            source_fields["error_low"] = {"column": low_column, "raw": row["row"]["values"][low_column]}
            source_fields["error_high"] = {"column": high_column, "raw": row["row"]["values"][high_column]}
        if n_column:
            source_fields["sample_size"] = {"column": n_column, "raw": row["row"]["values"][n_column]}
        if source_row_column:
            source_fields["original_row"] = {"column": source_row_column, "raw": row["original_row"]}
        source = {"file": str(data_path.resolve()), "sha256": data_hash, "csv_line_start": row["row"]["line_start"], "csv_line_end": row["row"]["line_end"], "original_row": row["original_row"], "fields": source_fields}
        svg_mapping: dict[str, Any] = {"mark_id": mark_id, "geometry": geometry}
        reverse[mark_id] = mapping_id
        if row["error_low"] is not None:
            error_id = f"error-{index:04d}"
            low_y, high_y = y_pix(row["y"] - row["error_low"]), y_pix(row["y"] + row["error_high"])
            cap = min(7.0, bar_width * 0.25 if chart_type == "bar" else 7.0)
            svg_errors.append(f'<g id="{error_id}" data-mapping-id="{mapping_id}" stroke="{esc(info["color"])}" stroke-width="1.4"><line x1="{x:g}" y1="{low_y:g}" x2="{x:g}" y2="{high_y:g}"/><line x1="{x-cap:g}" y1="{low_y:g}" x2="{x+cap:g}" y2="{low_y:g}"/><line x1="{x-cap:g}" y1="{high_y:g}" x2="{x+cap:g}" y2="{high_y:g}"/></g>')
            reverse[error_id] = mapping_id
            svg_mapping["error_id"] = error_id
            svg_mapping["error_geometry"] = {"low_y": low_y, "high_y": high_y, "cap_width": cap}
        label_y = y - 10 if row["y"] >= 0 else y + 18
        if row["error_high"] is not None:
            label_y = y_pix(row["y"] + row["error_high"]) - 8 if row["y"] >= 0 else y_pix(row["y"] - row["error_low"]) + 18
        if show_values:
            value_id = f"value-{index:04d}"
            value_text = f'{row["y"]:.{value_decimals}f}' if value_decimals is not None else row["y_raw"]
            svg_labels.append(f'<text id="{value_id}" data-mapping-id="{mapping_id}" x="{x:g}" y="{label_y:g}" text-anchor="middle" font-family="{esc(font_family)}" font-size="{annotation_size:g}" fill="#222222">{esc(value_text)}</text>')
            reverse[value_id] = mapping_id
            svg_mapping["value_text_id"] = value_id
        if show_n and row["n"] is not None:
            n_id = f"n-{index:04d}"
            n_y = label_y - annotation_size - 3 if row["y"] >= 0 else label_y + annotation_size + 3
            svg_labels.append(f'<text id="{n_id}" data-mapping-id="{mapping_id}" x="{x:g}" y="{n_y:g}" text-anchor="middle" font-family="{esc(font_family)}" font-size="{annotation_size:g}" font-style="italic" fill="#444444">n={row["n"]}</text>')
            reverse[n_id] = mapping_id
            svg_mapping["n_text_id"] = n_id
        forward.append({"mapping_id": mapping_id, "source": source, "parsed": {"series": series, "x": row["x"], "y": row["y"], "error_low": row["error_low"], "error_high": row["error_high"], "n": row["n"]}, "svg": svg_mapping})
        keys = [f'csv-line:{row["row"]["line_start"]}']
        if row["original_row"] is not None:
            keys.append(f'original-row:{row["original_row"]}')
        for key in keys:
            source_row_index.setdefault(key, []).append(mapping_id)
    svg.append('</g><g id="layer-errors">' + "".join(svg_errors) + '</g>')
    svg.append('<g id="layer-data-labels">' + "".join(svg_labels) + '</g>')

    svg.append('<g id="layer-legend">')
    legend_y = height - 24
    legend_width = (plot_right - plot_left) / max(1, len(series_labels))
    legend_size = number(font.get("legend_size"), "font.legend_size")
    for series in series_labels:
        info = series_info[series]
        index = info["index"]
        x = plot_left + index * legend_width + 10
        dash = f' stroke-dasharray="{esc(info["dash"])}"' if info["dash"] else ""
        if chart_type == "bar":
            glyph = f'<rect x="{x:g}" y="{legend_y-12:g}" width="20" height="14" fill="{esc(info["color"])}" fill-opacity="{number(series_style.get("bar_opacity"), "series.bar_opacity"):g}" stroke="{esc(info["color"])}"/>'
        else:
            line = f'<line x1="{x:g}" y1="{legend_y-5:g}" x2="{x+28:g}" y2="{legend_y-5:g}" stroke="{esc(info["color"])}" stroke-width="{number(series_style.get("line_width"), "series.line_width"):g}"{dash}/>' if chart_type == "line" else ""
            glyph = line + marker_svg(info["marker"], x + 14, legend_y - 5, number(series_style.get("marker_size"), "series.marker_size"), info["color"], info["color"], f'legend-glyph-{index}', "")
        svg.append(f'<g id="{info["legend_id"]}" data-series="{esc(series)}">{glyph}<text x="{x+36:g}" y="{legend_y:g}" font-family="{esc(font_family)}" font-size="{legend_size:g}" fill="#222222">{esc(series)}</text></g>')
    svg.append('</g>')
    note_parts = ["Source-supplied values; no aggregation"]
    if error_column or low_column:
        note_parts.append(f'Error bars: {error_spec["kind"]}' + (f' — {error_spec["description"]}' if error_spec.get("description") else ""))
    if n_column:
        note_parts.append(f'n transcribed from {n_column}' if show_n else f'Sample size source: {n_column}')
    if spec.get("note"):
        note_parts.append(str(spec["note"]))
    note = "; ".join(note_parts)
    svg.append(f'<g id="layer-annotations"><text id="chart-note" x="{plot_left:g}" y="{plot_top-18:g}" font-family="{esc(font_family)}" font-size="{annotation_size:g}" fill="#4b5563">{esc(note)}</text></g></svg>')

    mappings = {
        "schema_version": VERSION, "case_id": spec.get("case_id"), "success": True,
        "chart_type": chart_type,
        "source_data": {"path": str(data_path.resolve()), "sha256": data_hash, "columns": header, "data_row_count": len(rows)},
        "spec_sha256": sha256(Path(spec["__spec_path"])) if "__spec_path" in spec else None,
        "style_sha256": sha256(style_path) if style_path else None,
        "declared_origin": spec.get("source"),
        "axes": {"x": {"label": x_axis.get("label"), "unit": x_axis.get("unit", ""), "type": x_type, "scale": "linear", "domain": [x_min, x_max] if x_type == "number" else categories, "ticks": x_ticks if x_type == "number" else categories}, "y": {"label": y_axis.get("label"), "unit": y_axis.get("unit", ""), "scale": "linear", "domain": [y_min, y_max], "ticks": y_ticks, "data_column": y_column}, "plot_box": {"left": plot_left, "right": plot_right, "top": plot_top, "bottom": plot_bottom}, "y_encoder": "y_px = bottom - (value-domain_min)/(domain_max-domain_min)*(bottom-top)"},
        "series": list(series_info.values()),
        "legend_check": {"one_entry_per_series": len(series_info) == len(series_labels), "series_order": series_labels, "encoding_source": "same series_info used for marks and legend", "pass": True},
        "error_bars": {"kind": error_spec.get("kind"), "description": error_spec.get("description"), "symmetric_column": error_column, "low_column": low_column, "high_column": high_column, "unit": y_axis.get("unit", "")},
        "sample_size": {"column": n_column, "shown_per_mark": show_n, "meaning": spec.get("sample_size", {}).get("meaning") if isinstance(spec.get("sample_size"), dict) else None},
        "forward_mappings": forward, "reverse_mappings": reverse, "source_row_index": source_row_index,
        "style_used": style, "notes": [note],
        "scientific_semantics_checked": None, "visual_inspection": None,
        "limitations": ["Linear axes only; no implicit aggregation, smoothing, normalization, log scaling, or statistical inference.", "Structural/mapping checks do not replace native source and rendered-image review."],
    }
    return "\n".join(svg) + "\n", mappings


def load_spec(path: Path) -> dict[str, Any]:
    spec = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(spec, dict):
        raise ValueError("Chart specification must be a JSON object")
    spec["__spec_path"] = str(path.resolve())
    return spec


def render_command(args: argparse.Namespace) -> int:
    spec = load_spec(Path(args.spec).resolve())
    data, style = Path(args.data).resolve(), Path(args.style).resolve() if args.style else None
    svg, mapping = render_chart(spec, data, style)
    output = Path(args.output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(svg, encoding="utf-8")
    write_json(mapping, Path(args.mapping).resolve())
    if args.style_output:
        write_json(mapping["style_used"], Path(args.style_output).resolve())
    print(json.dumps({"success": True, "svg": str(output), "mapping": str(Path(args.mapping).resolve()), "marks": len(mapping["forward_mappings"])}, ensure_ascii=False))
    return 0


def audit_command(args: argparse.Namespace) -> int:
    report_path = Path(args.report).resolve()
    try:
        spec = load_spec(Path(args.spec).resolve())
        data, style = Path(args.data).resolve(), Path(args.style).resolve() if args.style else None
        expected_svg, expected_mapping = render_chart(spec, data, style)
        svg_path, mapping_path = Path(args.svg).resolve(), Path(args.mapping).resolve()
        actual_svg = svg_path.read_text(encoding="utf-8")
        actual_mapping = json.loads(mapping_path.read_text(encoding="utf-8"))
        svg_match = actual_svg == expected_svg
        mapping_match = actual_mapping == expected_mapping
        forward = actual_mapping.get("forward_mappings", []) if isinstance(actual_mapping, dict) else []
        reverse = actual_mapping.get("reverse_mappings", {}) if isinstance(actual_mapping, dict) else {}
        mapping_ids = {item.get("mapping_id") for item in forward}
        bijection = len(mapping_ids) == len(forward) and set(reverse.values()) == mapping_ids and len(reverse) == len(set(reverse))
        checks = {"svg_exact_redraw_match": svg_match, "mapping_exact_redraw_match": mapping_match, "forward_reverse_bijection": bijection,
                  "one_legend_per_series": bool(actual_mapping.get("legend_check", {}).get("pass")), "axis_units_recorded": all("unit" in actual_mapping.get("axes", {}).get(axis, {}) for axis in ["x", "y"]),
                  "error_and_n_provenance_recorded": all("fields" in item.get("source", {}) for item in forward)}
        success = all(checks.values())
        report = {"schema_version": VERSION, "success": success, "checks": checks, "svg_sha256": sha256(svg_path), "mapping_sha256": sha256(mapping_path), "source_data_sha256": sha256(data),
                  "expected_svg_sha256": hashlib.sha256(expected_svg.encode("utf-8")).hexdigest(), "errors": [] if success else [name for name, passed in checks.items() if not passed],
                  "scientific_semantics_checked": None, "visual_inspection": None,
                  "note": "Exact deterministic redraw detects stale/tampered SVG, mapping, data, spec, or style. It does not prove the chosen chart or scientific annotations are appropriate."}
        write_json(report, report_path)
        print(json.dumps({"success": success, "report": str(report_path)}, ensure_ascii=False))
        return 0 if success else 2
    except Exception as exc:
        report = {"schema_version": VERSION, "success": False, "errors": [f"{type(exc).__name__}: {exc}"], "scientific_semantics_checked": None}
        write_json(report, report_path)
        print(json.dumps(report, ensure_ascii=False), file=sys.stderr)
        return 2


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description=__doc__)
    sub = result.add_subparsers(dest="command", required=True)
    render = sub.add_parser("render", help="Render editable SVG and bidirectional mapping")
    for name in ["spec", "data", "output", "mapping"]:
        render.add_argument(f"--{name}", required=True)
    render.add_argument("--style")
    render.add_argument("--style-output")
    render.set_defaults(handler=render_command)
    audit = sub.add_parser("audit", help="Verify exact redraw and mapping consistency")
    for name in ["spec", "data", "svg", "mapping", "report"]:
        audit.add_argument(f"--{name}", required=True)
    audit.add_argument("--style")
    audit.set_defaults(handler=audit_command)
    return result


def main() -> int:
    args = parser().parse_args()
    try:
        return int(args.handler(args))
    except Exception as exc:
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        if args.command == "render" and getattr(args, "mapping", None):
            write_json({"schema_version": VERSION, "success": False, "errors": [f"{type(exc).__name__}: {exc}"]}, Path(args.mapping).resolve())
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
