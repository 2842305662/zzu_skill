#!/usr/bin/env python3
"""Validate, preserve, render, and audit source-bound scientific figures.

The tool checks contracts, structure, provenance completeness, and real exports.
It never certifies scientific meaning or visual quality; those remain separate
source-to-figure and rendered-image reviews.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import importlib.util
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import uuid
import xml.etree.ElementTree as ET
import zlib
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

SCHEMA_VERSION = "2.0.0"
ARTIFACT_SUFFIXES = {".svg", ".png", ".pdf", ".json", ".csv", ".tsv", ".xlsx", ".pptx", ".py", ".tif", ".tiff"}


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def file_record(path: Path) -> dict[str, Any]:
    return {"path": str(path.resolve()), "name": path.name, "size_bytes": path.stat().st_size, "sha256": sha256_file(path)}


def atomic_write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def write_json(data: dict[str, Any], destination: str | None, quiet: bool = True) -> None:
    text = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if destination:
        output = Path(destination)
        atomic_write_bytes(output, text.encode("utf-8"))
        if quiet:
            print(json.dumps({"report_path": str(output), "success": data.get("success")}, ensure_ascii=False))
            return
    print(text, end="")


def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def finite_numbers(value: str) -> list[float]:
    result: list[float] = []
    for item in re.findall(r"[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?", value):
        parsed = float(item)
        if math.isfinite(parsed):
            result.append(parsed)
    return result


def run_command(command: list[str], timeout: float = 40) -> dict[str, Any]:
    try:
        completed = subprocess.run(
            command, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=max(0.1, timeout), check=False,
        )
        return {
            "command": command, "returncode": completed.returncode,
            "stdout": completed.stdout.strip(), "stderr": completed.stderr.strip(),
        }
    except subprocess.TimeoutExpired as exc:
        return {"command": command, "returncode": None, "error": f"Timeout after {exc.timeout} seconds"}
    except OSError as exc:
        return {"command": command, "returncode": None, "error": str(exc)}


def audit_svg(path: Path) -> dict[str, Any]:
    record = file_record(path)
    try:
        root = ET.parse(path).getroot()
    except (ET.ParseError, OSError) as exc:
        record.update({"valid": False, "structural_valid": False, "error": str(exc)})
        return record

    elements = list(root.iter())
    ids = [element.attrib["id"] for element in elements if "id" in element.attrib]
    id_counts = Counter(ids)
    duplicate_ids = sorted(key for key, count in id_counts.items() if count > 1)
    known_ids = set(ids)
    texts = ["".join(element.itertext()).strip() for element in elements if local_name(element.tag) == "text"]
    texts = [text for text in texts if text]
    groups = [element.attrib.get("id", "") for element in elements if local_name(element.tag) == "g"]
    images = [element for element in elements if local_name(element.tag) == "image"]
    shapes = [element for element in elements if local_name(element.tag) in {
        "path", "rect", "circle", "ellipse", "line", "polyline", "polygon",
    }]

    references: list[str] = []
    external_references: list[str] = []
    style_texts: list[str] = []
    for element in elements:
        if local_name(element.tag) == "style" and element.text:
            style_texts.append(element.text)
        for key, value in element.attrib.items():
            style_texts.append(value) if key == "style" else None
            for url in re.findall(r"url\(\s*['\"]?([^\)'\"]+)\s*\)", value, flags=re.I):
                if url.strip().startswith("#"):
                    references.append(url.strip()[1:])
                elif not url.strip().startswith("data:"):
                    external_references.append(url.strip())
            if local_name(key) == "href":
                if value.startswith("#"):
                    references.append(value[1:])
                elif not value.startswith("data:"):
                    external_references.append(value)
    for style in style_texts:
        for url in re.findall(r"url\(\s*['\"]?([^\)'\"]+)\s*\)", style, flags=re.I):
            if url.strip().startswith("#"):
                references.append(url.strip()[1:])
            elif not url.strip().startswith("data:"):
                external_references.append(url.strip())
        if re.search(r"@import\b", style, flags=re.I):
            external_references.append("CSS @import")
    unresolved = sorted(set(references) - known_ids)

    raw_font_sizes: list[str] = []
    font_families: set[str] = set()
    for element in elements:
        style = element.attrib.get("style", "")
        size = element.attrib.get("font-size")
        if not size:
            match = re.search(r"(?:^|;)\s*font-size\s*:\s*([^;]+)", style)
            size = match.group(1).strip() if match else None
        if size:
            raw_font_sizes.append(size)
        family = element.attrib.get("font-family")
        if not family:
            match = re.search(r"(?:^|;)\s*font-family\s*:\s*([^;]+)", style)
            family = match.group(1).strip() if match else None
        if family:
            font_families.add(family)

    view_box = root.attrib.get("viewBox", "")
    view_box_values = finite_numbers(view_box)
    view_box_valid = not view_box or (len(view_box_values) == 4 and all(value > 0 for value in view_box_values[2:]))
    root_valid = local_name(root.tag) == "svg"
    structural_valid = root_valid and view_box_valid and not duplicate_ids and not unresolved
    self_contained = not external_references
    editable = bool(texts and groups and shapes)
    warnings: list[str] = []
    if not view_box:
        warnings.append("No viewBox; physical scaling may be ambiguous.")
    if not view_box_valid:
        warnings.append("Invalid or non-finite viewBox.")
    if not texts:
        warnings.append("No selectable SVG text elements.")
    if not groups:
        warnings.append("No grouped layers.")
    if images and len(shapes) < 3:
        warnings.append("The SVG may be predominantly raster content.")
    if duplicate_ids:
        warnings.append("Duplicate IDs break structural validity.")
    if unresolved:
        warnings.append("Unresolved internal references break structural validity.")
    if external_references:
        warnings.append("External references violate self-contained delivery by default.")

    record.update({
        "valid": structural_valid,
        "structural_valid": structural_valid,
        "self_contained": self_contained,
        "editability_pass": editable,
        "width": root.attrib.get("width"), "height": root.attrib.get("height"),
        "viewBox": view_box or None,
        "viewBox_size": view_box_values[2:4] if len(view_box_values) == 4 else None,
        "text_element_count": len(texts), "text_content": texts,
        "group_count": len(groups), "group_ids": [group for group in groups if group],
        "vector_shape_count": len(shapes), "embedded_image_count": len(images),
        "element_ids": ids, "duplicate_ids": duplicate_ids,
        "unresolved_internal_references": unresolved,
        "external_references": sorted(set(external_references)),
        "font_families": sorted(font_families), "raw_font_sizes": raw_font_sizes,
        "warnings": warnings, "scientific_semantics_checked": None,
        "note": "Raw font sizes are not unit-normalized. Structure does not validate science or visual quality.",
    })
    return record


def png_details(path: Path) -> dict[str, Any]:
    record = file_record(path)
    try:
        data = path.read_bytes()
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("Invalid PNG signature")
        offset = 8
        seen_ihdr = seen_idat = seen_iend = False
        width = height = bit_depth = color_type = None
        dpi_x = dpi_y = None
        while offset < len(data):
            if offset + 12 > len(data):
                raise ValueError("Truncated PNG chunk header")
            length = struct.unpack(">I", data[offset:offset + 4])[0]
            kind = data[offset + 4:offset + 8]
            end = offset + 12 + length
            if end > len(data):
                raise ValueError(f"Truncated PNG chunk: {kind!r}")
            payload = data[offset + 8:offset + 8 + length]
            stored_crc = struct.unpack(">I", data[offset + 8 + length:end])[0]
            if zlib.crc32(kind + payload) & 0xFFFFFFFF != stored_crc:
                raise ValueError(f"PNG CRC mismatch: {kind!r}")
            if kind == b"IHDR":
                if length != 13 or seen_ihdr:
                    raise ValueError("Invalid PNG IHDR")
                width, height, bit_depth, color_type = struct.unpack(">IIBB", payload[:10])
                seen_ihdr = True
            elif kind == b"IDAT":
                seen_idat = True
            elif kind == b"pHYs" and length == 9:
                x_ppu, y_ppu, unit = struct.unpack(">IIB", payload)
                if unit == 1:
                    dpi_x, dpi_y = x_ppu * 0.0254, y_ppu * 0.0254
            elif kind == b"IEND":
                seen_iend = True
                offset = end
                break
            offset = end
        if not (seen_ihdr and seen_idat and seen_iend):
            raise ValueError("PNG requires IHDR, IDAT, and IEND")
        record.update({
            "structural_valid": True, "width_px": width, "height_px": height,
            "bit_depth": bit_depth, "png_color_type": color_type,
            "dpi_x": dpi_x, "dpi_y": dpi_y, "trailing_bytes": len(data) - offset,
        })
    except (OSError, ValueError, struct.error) as exc:
        record.update({"valid": False, "structural_valid": False, "error": str(exc)})
        return record

    try:
        from PIL import Image  # type: ignore
        try:
            with Image.open(path) as image:
                image.verify()
            with Image.open(path) as image:
                image.load()
                record["color_mode"] = image.mode
            record["decode_valid"] = True
        except Exception as exc:
            record["decode_valid"] = False
            record["decode_error"] = str(exc)
    except ImportError:
        record["decode_valid"] = None
        record["decode_status"] = "unverified: Pillow unavailable"
    record["valid"] = bool(record["structural_valid"] and record.get("decode_valid") is not False)
    return record


def pdf_details(path: Path) -> dict[str, Any]:
    record = file_record(path)
    try:
        data = path.read_bytes()
        signature_valid = data.startswith(b"%PDF-")
        eof_valid = b"%%EOF" in data[-4096:]
        xref_valid = b"startxref" in data[-8192:]
        structural_valid = signature_valid and eof_valid and xref_valid and len(data) > 100
        record.update({"signature_valid": signature_valid, "eof_valid": eof_valid, "startxref_present": xref_valid,
                       "structural_valid": structural_valid})
    except OSError as exc:
        record.update({"valid": False, "structural_valid": False, "error": str(exc)})
        return record

    parse_valid: bool | None = None
    if structural_valid and shutil.which("pdfinfo"):
        result = run_command(["pdfinfo", str(path)], timeout=15)
        record["pdfinfo_returncode"] = result.get("returncode")
        if result.get("returncode") == 0:
            info: dict[str, str] = {}
            for line in result.get("stdout", "").splitlines():
                if ":" in line:
                    key, value = line.split(":", 1)
                    info[key.strip()] = value.strip()
            record["pdfinfo"] = info
            parse_valid = number_from_text(info.get("Pages", "")) > 0 if "Pages" in info else True
        else:
            parse_valid = False
            record["pdfinfo_error"] = result.get("stderr") or result.get("error")
    elif structural_valid:
        try:
            from pypdf import PdfReader  # type: ignore
            reader = PdfReader(str(path), strict=True)
            record["page_count"] = len(reader.pages)
            record["page_boxes"] = [list(map(float, page.mediabox)) for page in reader.pages]
            parse_valid = len(reader.pages) > 0
        except ImportError:
            record["parse_status"] = "unverified: neither pdfinfo nor pypdf is available"
        except Exception as exc:
            parse_valid = False
            record["parse_error"] = str(exc)
    record["parse_valid"] = parse_valid
    record["valid"] = bool(structural_valid and parse_valid is not False)

    if record["valid"] and shutil.which("pdffonts"):
        result = run_command(["pdffonts", str(path)], timeout=15)
        record["pdffonts_returncode"] = result.get("returncode")
        lines = result.get("stdout", "").splitlines() if result.get("returncode") == 0 else []
        record["pdffonts"] = lines
        embedding: list[bool] = []
        for line in lines[2:]:
            match = re.search(r"\s+(yes|no)\s+(yes|no)\s+(yes|no)\s+\d+\s+\d+\s*$", line)
            if match:
                embedding.append(match.group(1) == "yes")
        record["font_embedding_pass"] = all(embedding) if embedding else None
        if result.get("returncode") != 0:
            record["pdffonts_error"] = result.get("stderr") or result.get("error")
    else:
        record["font_embedding_pass"] = None
    return record


def number_from_text(value: str) -> float:
    matches = finite_numbers(value)
    return matches[0] if matches else 0.0


def audit_any(path: Path) -> dict[str, Any]:
    suffix = path.suffix.lower()
    if suffix == ".svg":
        return audit_svg(path)
    if suffix == ".png":
        return png_details(path)
    if suffix == ".pdf":
        return pdf_details(path)
    record = file_record(path)
    record.update({"supported": False, "valid": None, "error": "Unsupported audit type; use hash for inventory only."})
    return record


def set_png_dpi(path: Path, dpi: int) -> None:
    """Write a standards-compliant pHYs chunk using only the standard library."""
    data = path.read_bytes()
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Cannot set DPI on an invalid PNG")
    chunks: list[bytes] = []
    offset = 8
    inserted = False
    ppu = round(dpi / 0.0254)
    payload = struct.pack(">IIB", ppu, ppu, 1)
    phys = struct.pack(">I", 9) + b"pHYs" + payload + struct.pack(">I", zlib.crc32(b"pHYs" + payload) & 0xFFFFFFFF)
    while offset < len(data):
        length = struct.unpack(">I", data[offset:offset + 4])[0]
        end = offset + 12 + length
        chunk = data[offset:end]
        kind = data[offset + 4:offset + 8]
        if kind != b"pHYs":
            chunks.append(chunk)
        if kind == b"IHDR" and not inserted:
            chunks.append(phys)
            inserted = True
        offset = end
        if kind == b"IEND":
            break
    if not inserted:
        raise ValueError("PNG IHDR not found")
    atomic_write_bytes(path, data[:8] + b"".join(chunks))


def cairo_worker(args: argparse.Namespace) -> int:
    try:
        import cairosvg  # type: ignore
        cairosvg.svg2png(url=args.svg, write_to=args.png, output_width=args.width_px, dpi=args.dpi)
        cairosvg.svg2pdf(url=args.svg, write_to=args.pdf, dpi=args.dpi)
        print(getattr(cairosvg, "__version__", "unknown"))
        return 0
    except Exception as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


def export_figure(args: argparse.Namespace) -> int:
    started = time.monotonic()
    run_id = uuid.uuid4().hex
    svg = Path(args.svg).resolve()
    output_dir = Path(args.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    final_png, final_pdf = output_dir / f"{svg.stem}.png", output_dir / f"{svg.stem}.pdf"
    report: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION, "mode": "export", "run_id": run_id,
        "started_at": utc_now(), "success": False, "input_svg": str(svg),
        "requested": {"width_px": args.width_px, "height_px": args.height_px, "dpi": args.dpi},
        "attempts": [], "errors": [], "scientific_semantics_checked": None,
        "visual_inspection": None, "color_space_pass": None,
    }
    try:
        if not svg.is_file():
            raise FileNotFoundError(f"SVG does not exist: {svg}")
        report["input_svg_sha256"] = sha256_file(svg)
        svg_audit = audit_svg(svg)
        structure_pass = bool(svg_audit.get("structural_valid"))
        if not args.allow_external_references:
            structure_pass = structure_pass and bool(svg_audit.get("self_contained"))
        editability_pass = bool(svg_audit.get("vector_shape_count", 0) > 0)
        if not args.allow_outlined_text:
            editability_pass = editability_pass and bool(svg_audit.get("text_element_count", 0) > 0)
        if not args.allow_ungrouped:
            editability_pass = editability_pass and bool(svg_audit.get("group_count", 0) > 0)
        if not (structure_pass and editability_pass):
            raise ValueError("SVG preflight failed structural, self-containment, or editability requirements; run audit for details")
        report["svg_preflight"] = svg_audit
        deadline = started + args.max_seconds
        selected_backend = None
        with tempfile.TemporaryDirectory(prefix="figure-export-", dir=output_dir) as temporary_root:
            root = Path(temporary_root)
            for backend_name in ("CairoSVG", "Inkscape", "librsvg"):
                remaining = deadline - time.monotonic()
                if remaining <= 1:
                    report["errors"].append("Export deadline reached before all backends were tried.")
                    break
                attempt_dir = root / f"{selected_backend or 'pending'}-{len(report['attempts'])}"
                attempt_dir.mkdir()
                png, pdf = attempt_dir / "figure.png", attempt_dir / "figure.pdf"
                attempt: dict[str, Any] = {"backend": backend_name, "status": "started"}
                report["attempts"].append(attempt)
                timeout = min(args.timeout_per_backend, max(0.1, remaining))
                if backend_name == "CairoSVG":
                    if importlib.util.find_spec("cairosvg") is None:
                        attempt.update({"status": "unavailable", "error": "cairosvg module not found"})
                        continue
                    render = run_command([
                        sys.executable, str(Path(__file__).resolve()), "_cairo-worker", str(svg), str(png), str(pdf),
                        str(args.width_px), str(args.dpi),
                    ], timeout=timeout)
                    attempt["render"] = render
                    render_ok = render.get("returncode") == 0
                elif backend_name == "Inkscape":
                    executable = shutil.which("inkscape")
                    if not executable:
                        attempt.update({"status": "unavailable", "error": "inkscape not found"})
                        continue
                    png_run = run_command([
                        executable, str(svg), "--export-type=png", f"--export-filename={png}", f"--export-width={args.width_px}",
                    ], timeout=timeout)
                    remaining = deadline - time.monotonic()
                    pdf_run = run_command([
                        executable, str(svg), "--export-type=pdf", f"--export-filename={pdf}",
                    ], timeout=min(timeout, max(0.1, remaining))) if remaining > 0 else {"returncode": None, "error": "Deadline reached"}
                    attempt.update({"png_render": png_run, "pdf_render": pdf_run})
                    render_ok = png_run.get("returncode") == 0 and pdf_run.get("returncode") == 0
                else:
                    executable = shutil.which("rsvg-convert")
                    if not executable:
                        attempt.update({"status": "unavailable", "error": "rsvg-convert not found"})
                        continue
                    png_run = run_command([executable, "-f", "png", "-w", str(args.width_px), "-o", str(png), str(svg)], timeout=timeout)
                    remaining = deadline - time.monotonic()
                    pdf_run = run_command([executable, "-f", "pdf", "-o", str(pdf), str(svg)], timeout=min(timeout, max(0.1, remaining))) if remaining > 0 else {"returncode": None, "error": "Deadline reached"}
                    attempt.update({"png_render": png_run, "pdf_render": pdf_run})
                    render_ok = png_run.get("returncode") == 0 and pdf_run.get("returncode") == 0
                if not render_ok:
                    attempt["status"] = "render_failed"
                    continue
                try:
                    set_png_dpi(png, args.dpi)
                    png_audit, pdf_audit = png_details(png), pdf_details(pdf)
                    width_pass = png_audit.get("width_px") == args.width_px
                    height_pass = args.height_px is None or png_audit.get("height_px") == args.height_px
                    tolerance = max(0.01, args.dpi * 0.001)
                    dpi_x, dpi_y = png_audit.get("dpi_x"), png_audit.get("dpi_y")
                    dpi_pass = dpi_x is not None and dpi_y is not None and abs(dpi_x - args.dpi) <= tolerance and abs(dpi_y - args.dpi) <= tolerance
                    integrity_pass = bool(png_audit.get("valid") and pdf_audit.get("valid"))
                    attempt.update({
                        "png": png_audit, "pdf": pdf_audit, "dimensions_pass": width_pass and height_pass,
                        "dpi_pass": dpi_pass, "file_integrity_pass": integrity_pass,
                    })
                    validation_errors: list[str] = []
                    if not integrity_pass:
                        validation_errors.append("PNG/PDF integrity validation failed")
                    if not (width_pass and height_pass):
                        validation_errors.append("PNG dimensions do not match the request")
                    if not dpi_pass:
                        validation_errors.append("PNG DPI metadata does not match the request")
                    if validation_errors:
                        attempt.update({"status": "validation_failed", "validation_errors": validation_errors})
                        continue
                    os.replace(png, final_png)
                    os.replace(pdf, final_pdf)
                    attempt["status"] = "success"
                    selected_backend = backend_name
                    break
                except (OSError, ValueError, struct.error) as exc:
                    attempt.update({"status": "validation_failed", "validation_errors": [str(exc)]})

        report["backend"] = selected_backend
        report["artifacts"] = {
            "svg": audit_svg(svg),
            "png": png_details(final_png) if final_png.exists() else {"valid": False, "error": "Not produced by this run"},
            "pdf": pdf_details(final_pdf) if final_pdf.exists() else {"valid": False, "error": "Not produced by this run"},
        }
        report["render_success"] = selected_backend is not None
        report["file_integrity_pass"] = bool(selected_backend and report["artifacts"]["png"].get("valid") and report["artifacts"]["pdf"].get("valid"))
        report["editability_pass"] = editability_pass
        report["dimensions_pass"] = bool(selected_backend and report["artifacts"]["png"].get("width_px") == args.width_px and (args.height_px is None or report["artifacts"]["png"].get("height_px") == args.height_px))
        final_dpi = report["artifacts"]["png"]
        tolerance = max(0.01, args.dpi * 0.001)
        report["dpi_pass"] = bool(selected_backend and final_dpi.get("dpi_x") is not None and final_dpi.get("dpi_y") is not None and abs(final_dpi["dpi_x"] - args.dpi) <= tolerance and abs(final_dpi["dpi_y"] - args.dpi) <= tolerance)
        report["font_embedding_pass"] = report["artifacts"]["pdf"].get("font_embedding_pass")
        report["success"] = bool(report["render_success"] and report["file_integrity_pass"] and report["editability_pass"] and report["dimensions_pass"] and report["dpi_pass"])
        if not report["success"] and not report["errors"]:
            report["errors"].append("No backend passed rendering, integrity, dimensions, DPI, and editability checks; inspect attempts.")
    except Exception as exc:
        report["errors"].append(f"{type(exc).__name__}: {exc}")
    report["finished_at"] = utc_now()
    report["duration_seconds"] = round(time.monotonic() - started, 3)
    report["note"] = "success means basic export checks only. Font/color checks may be null. Science and visual inspection require separate review; stale files must not be used when their hashes differ from this run."
    write_json(report, args.report)
    return 0 if report["success"] else 2


def expand_inputs(inputs: Iterable[str]) -> list[Path]:
    unique: dict[str, Path] = {}
    for raw in inputs:
        path = Path(raw).expanduser()
        if not path.exists():
            raise FileNotFoundError(f"Input does not exist: {path}")
        candidates = [p for p in sorted(path.rglob("*")) if p.is_file()] if path.is_dir() else [path]
        for candidate in candidates:
            unique[str(candidate.resolve())] = candidate
    if not unique:
        raise ValueError("No files found to hash")
    return list(unique.values())


def hash_command(args: argparse.Namespace) -> int:
    paths = expand_inputs(args.inputs)
    manifest = {"schema_version": SCHEMA_VERSION, "generated_at": utc_now(), "file_count": len(paths),
                "files": [file_record(path) for path in paths], "hash_algorithm": "SHA-256"}
    write_json(manifest, args.json)
    return 0


def audit_command(args: argparse.Namespace) -> int:
    records = [audit_any(Path(raw).resolve()) for raw in args.files]
    report = {"schema_version": SCHEMA_VERSION, "mode": "audit", "generated_at": utc_now(),
              "success": all(record.get("valid") is True for record in records), "artifacts": records,
              "scientific_semantics_checked": None, "visual_inspection": None,
              "note": "Audit success covers file integrity only; it does not certify editability, requested dimensions, science, data mapping, or visual quality."}
    write_json(report, args.json)
    return 0 if report["success"] else 2


def contract_schema(case: dict[str, Any]) -> dict[str, Any]:
    contract = case.get("output_contract", case.get("outputContract"))
    if not isinstance(contract, dict):
        raise ValueError("case.json has no object-valued output_contract")
    if isinstance(contract.get("properties"), dict):
        return contract
    fields = contract.get("fields")
    properties: dict[str, Any] = {}
    required: list[str] = []
    if isinstance(fields, list):
        for item in fields:
            if isinstance(item, str):
                name, spec, is_required = item, {}, True
            elif isinstance(item, dict):
                name = item.get("name", item.get("key", item.get("field")))
                if not isinstance(name, str):
                    raise ValueError("A contract field lacks a string name/key/field")
                raw_schema = item.get("schema", {k: v for k, v in item.items() if k not in {"name", "key", "field", "required", "description"}})
                spec = raw_schema if isinstance(raw_schema, dict) else {}
                is_required = item.get("required", True) is not False
            else:
                raise ValueError("Unsupported entry in output_contract.fields")
            properties[name] = spec
            if is_required:
                required.append(name)
    elif isinstance(fields, dict):
        properties = {str(k): (v if isinstance(v, dict) else {}) for k, v in fields.items()}
        required = [name for name, spec in properties.items() if spec.get("required", True) is not False]
    else:
        reserved = {"description", "required", "additionalProperties", "$schema", "type"}
        properties = {k: (v if isinstance(v, dict) else {}) for k, v in contract.items() if k not in reserved}
        raw_required = contract.get("required")
        required = raw_required if isinstance(raw_required, list) else list(properties)
    return {"type": "object", "properties": properties, "required": required,
            "additionalProperties": contract.get("additionalProperties", True)}


def default_for_schema(schema: dict[str, Any]) -> Any:
    if "enum" in schema and isinstance(schema["enum"], list):
        return "partial" if "partial" in schema["enum"] else None
    kind = schema.get("type")
    if kind == "object":
        return {}
    if kind == "array":
        return []
    if kind == "string":
        return ""
    return None


def init_result_command(args: argparse.Namespace) -> int:
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    schema = contract_schema(case)
    case_id = case.get("case_id", case.get("id"))
    if case_id is None:
        raise ValueError("case.json lacks case_id/id")
    result = {name: default_for_schema(spec) for name, spec in schema["properties"].items()}
    result["case_id"] = case_id
    if "status" in schema["properties"] and not result["status"]:
        status_schema = schema["properties"]["status"]
        result["status"] = "partial" if status_schema.get("type") == "string" and "enum" not in status_schema else default_for_schema(status_schema)
    report_path = Path(args.output)
    if report_path.exists() and not args.force:
        raise FileExistsError(f"Refusing to overwrite existing {report_path}; use --force only after preserving prior work")
    atomic_write_bytes(report_path, (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    print(json.dumps({"success": True, "result_path": str(report_path), "case_id": case_id,
                      "note": "Skeleton only; null/empty fields require actual evidence and artifacts."}, ensure_ascii=False))
    return 0


def validate_value(value: Any, schema: dict[str, Any], path: str, errors: list[str]) -> None:
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: value is not in enum {schema['enum']}")
    kind = schema.get("type")
    kinds = kind if isinstance(kind, list) else [kind] if kind else []
    if kinds and not any(check_json_type(value, item) for item in kinds):
        errors.append(f"{path}: expected type {kind}, got {type(value).__name__}")
        return
    if isinstance(value, dict):
        properties = schema.get("properties", {})
        for name in schema.get("required", []):
            if name not in value:
                errors.append(f"{path}.{name}: required field missing")
        if schema.get("additionalProperties") is False:
            for name in value:
                if name not in properties:
                    errors.append(f"{path}.{name}: additional field forbidden")
        for name, child in properties.items():
            if name in value and isinstance(child, dict):
                validate_value(value[name], child, f"{path}.{name}", errors)
    if isinstance(value, list) and isinstance(schema.get("items"), dict):
        for index, item in enumerate(value):
            validate_value(item, schema["items"], f"{path}[{index}]", errors)


def check_json_type(value: Any, kind: str) -> bool:
    return {
        "object": lambda: isinstance(value, dict), "array": lambda: isinstance(value, list),
        "string": lambda: isinstance(value, str), "boolean": lambda: isinstance(value, bool),
        "number": lambda: isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value),
        "integer": lambda: isinstance(value, int) and not isinstance(value, bool),
        "null": lambda: value is None,
    }.get(kind, lambda: True)()


def validate_result_command(args: argparse.Namespace) -> int:
    errors: list[str] = []
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    result = json.loads(Path(args.result).read_text(encoding="utf-8"))
    schema = contract_schema(case)
    expected_id = case.get("case_id", case.get("id"))
    if result.get("case_id") != expected_id:
        errors.append(f"case_id: expected {expected_id!r}, got {result.get('case_id')!r}")
    local_schema = dict(schema)
    if local_schema.get("additionalProperties") is False:
        properties = dict(local_schema.get("properties", {}))
        properties.setdefault("case_id", {})
        local_schema["properties"] = properties
        required = list(local_schema.get("required", []))
        if "case_id" not in required:
            required.append("case_id")
        local_schema["required"] = required
    validate_value(result, local_schema, "result", errors)
    output_dir = Path(args.output_dir).resolve()
    artifact_references: list[dict[str, Any]] = []

    def walk(value: Any, path: str, in_output_section: bool = False) -> None:
        if isinstance(value, dict):
            for key, child in value.items():
                key_lower = key.lower()
                is_output = in_output_section or key_lower in {
                    "editable_source", "exports", "export", "artifacts", "deliverables", "outputs", "output_files", "previews",
                }
                walk(child, f"{path}.{key}", is_output)
        elif isinstance(value, list):
            for index, child in enumerate(value):
                walk(child, f"{path}[{index}]", in_output_section)
        elif isinstance(value, str) and in_output_section and "\n" not in value:
            candidate = Path(value)
            if candidate.suffix.lower() not in ARTIFACT_SUFFIXES:
                return
            resolved = candidate.resolve() if candidate.is_absolute() else (output_dir / candidate).resolve()
            reference: dict[str, Any] = {"field": path, "value": value, "resolved": str(resolved)}
            try:
                inside = resolved == output_dir or output_dir in resolved.parents
            except OSError:
                inside = False
            reference["inside_output"] = inside
            reference["exists_nonempty"] = inside and resolved.is_file() and resolved.stat().st_size > 0
            if not inside:
                errors.append(f"{path}: artifact path is outside {output_dir}")
            elif not reference["exists_nonempty"]:
                errors.append(f"{path}: artifact is missing or empty: {resolved}")
            artifact_references.append(reference)

    walk(result, "result")
    report = {"schema_version": SCHEMA_VERSION, "mode": "validate-result", "generated_at": utc_now(),
              "success": not errors, "case_id": expected_id, "errors": errors,
              "artifact_references": artifact_references,
              "note": "Contract and path validation do not certify scientific correctness or visual quality."}
    write_json(report, args.json)
    return 0 if report["success"] else 2


def svg_snapshot(path: Path) -> tuple[dict[str, Any], dict[str, Any], int]:
    root = ET.parse(path).getroot()
    parents = {child: parent for parent in root.iter() for child in parent}
    elements: dict[str, Any] = {}
    unidentified = 0

    def visit(element: ET.Element, location: str, parent_id: str | None) -> None:
        nonlocal unidentified
        element_id = element.attrib.get("id")
        key = f"id:{element_id}" if element_id else f"path:{location}"
        if not element_id:
            unidentified += 1
        elements[key] = {
            "tag": local_name(element.tag),
            "text": element.text or "",
            "tail": element.tail or "",
            "attributes": dict(element.attrib),
            "parent_id": parent_id,
        }
        next_parent_id = element_id or parent_id
        counts: Counter[str] = Counter()
        for child in element:
            tag = local_name(child.tag)
            counts[tag] += 1
            visit(child, f"{location}/{tag}[{counts[tag]}]", next_parent_id)

    root_key = f"id:{root.attrib['id']}" if "id" in root.attrib else f"path:/{local_name(root.tag)}[1]"
    visit(root, f"/{local_name(root.tag)}[1]", None)
    elements.pop(root_key, None)  # root attributes are compared separately; avoid duplicate whole-document changes
    return dict(root.attrib), elements, unidentified


def diff_svg_command(args: argparse.Namespace) -> int:
    original, edited = Path(args.original).resolve(), Path(args.edited).resolve()
    original_root, original_elements, original_unidentified = svg_snapshot(original)
    edited_root, edited_elements, edited_unidentified = svg_snapshot(edited)
    original_ids, edited_ids = set(original_elements), set(edited_elements)
    added = sorted(edited_ids - original_ids)
    removed = sorted(original_ids - edited_ids)
    changed = sorted(element_id for element_id in original_ids & edited_ids if original_elements[element_id] != edited_elements[element_id])
    root_changes = {key: {"before": original_root.get(key), "after": edited_root.get(key)}
                    for key in sorted(set(original_root) | set(edited_root)) if original_root.get(key) != edited_root.get(key)}
    allowed_ids = set(args.allow_id or [])
    allowed_root = set(args.allow_root_attr or [])

    def authorized(key: str, snapshot: dict[str, Any]) -> bool:
        current_key = key
        visited: set[str] = set()
        while current_key and current_key not in visited:
            visited.add(current_key)
            if current_key.startswith("id:") and current_key[3:] in allowed_ids:
                return True
            record = snapshot.get(current_key)
            parent_id = record.get("parent_id") if record else None
            if parent_id in allowed_ids:
                return True
            current_key = f"id:{parent_id}" if parent_id else ""
        return False

    unauthorized = {
        "added": [item for item in added if not authorized(item, edited_elements)],
        "removed": [item for item in removed if not authorized(item, original_elements)],
        "changed": [item for item in changed if not authorized(item, edited_elements)],
        "root_attributes": [key for key in root_changes if key not in allowed_root],
    }
    errors: list[str] = []
    if any(unauthorized.values()):
        errors.append("Unauthorized structural changes detected")
    report = {"schema_version": SCHEMA_VERSION, "mode": "diff-svg", "generated_at": utc_now(),
              "success": not errors, "preservation_pass": not errors,
              "original": file_record(original), "edited": file_record(edited),
              "allowed_ids": sorted(allowed_ids), "allowed_root_attributes": sorted(allowed_root),
              "added_ids": added, "removed_ids": removed, "changed_ids": changed,
              "changes": {item: {"before": original_elements.get(item), "after": edited_elements.get(item)} for item in sorted(set(added + removed + changed))},
              "root_attribute_changes": root_changes, "unauthorized_changes": unauthorized,
              "allowed_ids_without_detected_change": sorted(allowed_ids - {item[3:] for item in added + removed + changed if item.startswith("id:")}),
              "original_unidentified_elements": original_unidentified, "edited_unidentified_elements": edited_unidentified,
              "errors": errors, "note": "Compare this machine diff with changes.json. Preservation does not certify that the requested scientific edit is correct."}
    write_json(report, args.json)
    return 0 if report["success"] else 2


def check_spec_command(args: argparse.Namespace) -> int:
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    svg = audit_svg(Path(args.svg).resolve())
    errors: list[str] = []
    entities = spec.get("entities", [])
    relations = spec.get("relations", [])
    entity_ids = [item.get("id") for item in entities if isinstance(item, dict)]
    duplicates = sorted(key for key, count in Counter(entity_ids).items() if count > 1)
    if duplicates:
        errors.append(f"Duplicate entity IDs: {duplicates}")
    known_entities = set(entity_ids)
    svg_ids = set(svg.get("element_ids", []))
    evidence_keys = {"evidence", "evidence_locator", "source_refs", "sources", "provenance"}

    def has_evidence(item: dict[str, Any]) -> bool:
        for key in evidence_keys:
            value = item.get(key)
            if isinstance(value, str) and value.strip():
                return True
            if isinstance(value, (list, dict)) and bool(value):
                return True
        return False

    for index, entity in enumerate(entities):
        if not entity.get("id") or not entity.get("label"):
            errors.append(f"entities[{index}] requires id and exact label")
        if not has_evidence(entity):
            errors.append(f"entities[{index}] lacks nonempty evidence/source reference")
        entity_svg_id = entity.get("svg_element_id", entity.get("id"))
        if entity_svg_id and entity_svg_id not in svg_ids:
            errors.append(f"entities[{index}] SVG element is absent: {entity_svg_id}")
    for index, relation in enumerate(relations):
        source = relation.get("source_id", relation.get("source"))
        target = relation.get("target_id", relation.get("target"))
        for field, value in (("source", source), ("target", target), ("type", relation.get("type")), ("svg_element_id", relation.get("svg_element_id"))):
            if not value:
                errors.append(f"relations[{index}] lacks {field}")
        if source and source not in known_entities:
            errors.append(f"relations[{index}] references unknown source {source}")
        if target and target not in known_entities:
            errors.append(f"relations[{index}] references unknown target {target}")
        if not has_evidence(relation):
            errors.append(f"relations[{index}] lacks nonempty evidence/source reference")
        if relation.get("svg_element_id") and relation["svg_element_id"] not in svg_ids:
            errors.append(f"relations[{index}] SVG element is absent: {relation['svg_element_id']}")
    for index, mapping in enumerate(spec.get("data_mappings", [])):
        if not evidence_keys.intersection(mapping) and not mapping.get("source_file"):
            errors.append(f"data_mappings[{index}] lacks source_file/evidence")
        for svg_id in mapping.get("svg_element_ids", []):
            if svg_id not in svg_ids:
                errors.append(f"data_mappings[{index}] SVG element is absent: {svg_id}")
    report = {"schema_version": SCHEMA_VERSION, "mode": "check-spec", "generated_at": utc_now(),
              "success": not errors and bool(svg.get("structural_valid")), "case_id": spec.get("case_id"),
              "entity_count": len(entities), "relation_count": len(relations),
              "data_mapping_count": len(spec.get("data_mappings", [])), "errors": errors,
              "svg_structural_valid": svg.get("structural_valid"),
              "note": "This cross-check verifies identifiers and evidence-field completeness only; scientific meaning still requires native source review."}
    write_json(report, args.json)
    return 0 if report["success"] else 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    hash_parser = subparsers.add_parser("hash", help="Hash source files or all files in directories")
    hash_parser.add_argument("inputs", nargs="+")
    hash_parser.add_argument("--json")
    hash_parser.set_defaults(handler=hash_command)

    audit_parser = subparsers.add_parser("audit", help="Audit final SVG/PNG/PDF integrity")
    audit_parser.add_argument("files", nargs="+")
    audit_parser.add_argument("--json")
    audit_parser.set_defaults(handler=audit_command)

    export_parser = subparsers.add_parser("export", help="Render SVG to fresh PNG/PDF with atomic delivery")
    export_parser.add_argument("svg")
    export_parser.add_argument("--output-dir", required=True)
    export_parser.add_argument("--width-px", type=int, default=2400)
    export_parser.add_argument("--height-px", type=int)
    export_parser.add_argument("--dpi", type=int, default=300)
    export_parser.add_argument("--report")
    export_parser.add_argument("--max-seconds", type=float, default=120)
    export_parser.add_argument("--timeout-per-backend", type=float, default=40)
    export_parser.add_argument("--allow-outlined-text", action="store_true")
    export_parser.add_argument("--allow-ungrouped", action="store_true")
    export_parser.add_argument("--allow-external-references", action="store_true")
    export_parser.set_defaults(handler=export_figure)

    init_parser = subparsers.add_parser("init-result", help="Create a contract-derived result.json skeleton")
    init_parser.add_argument("--case", required=True)
    init_parser.add_argument("--output", required=True)
    init_parser.add_argument("--force", action="store_true")
    init_parser.set_defaults(handler=init_result_command)

    result_parser = subparsers.add_parser("validate-result", help="Validate result.json against the actual case contract")
    result_parser.add_argument("--case", required=True)
    result_parser.add_argument("--result", required=True)
    result_parser.add_argument("--output-dir", required=True)
    result_parser.add_argument("--json")
    result_parser.set_defaults(handler=validate_result_command)

    diff_parser = subparsers.add_parser("diff-svg", help="Verify source-preserving edits against an allowlist")
    diff_parser.add_argument("original")
    diff_parser.add_argument("edited")
    diff_parser.add_argument("--allow-id", action="append")
    diff_parser.add_argument("--allow-root-attr", action="append")
    diff_parser.add_argument("--json")
    diff_parser.set_defaults(handler=diff_svg_command)

    spec_parser = subparsers.add_parser("check-spec", help="Cross-check spec entity/relation IDs and SVG mappings")
    spec_parser.add_argument("--spec", required=True)
    spec_parser.add_argument("--svg", required=True)
    spec_parser.add_argument("--json")
    spec_parser.set_defaults(handler=check_spec_command)

    worker = subparsers.add_parser("_cairo-worker", help=argparse.SUPPRESS)
    worker.add_argument("svg")
    worker.add_argument("png")
    worker.add_argument("pdf")
    worker.add_argument("width_px", type=int)
    worker.add_argument("dpi", type=int)
    worker.set_defaults(handler=cairo_worker)
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    for name in ("width_px", "height_px", "dpi", "max_seconds", "timeout_per_backend"):
        value = getattr(args, name, None)
        if value is not None and value <= 0:
            parser.error(f"{name.replace('_', '-')} must be positive")
    try:
        return int(args.handler(args))
    except Exception as exc:
        if getattr(args, "command", None) == "export" and getattr(args, "report", None):
            failure = {"schema_version": SCHEMA_VERSION, "mode": "export", "run_id": uuid.uuid4().hex,
                       "generated_at": utc_now(), "success": False, "render_success": False,
                       "errors": [f"{type(exc).__name__}: {exc}"], "scientific_semantics_checked": None}
            write_json(failure, args.report)
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
