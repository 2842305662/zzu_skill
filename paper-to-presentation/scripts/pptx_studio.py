#!/usr/bin/env python3
"""Build, inspect and surgically edit real PPTX files with python-pptx.

Runtime dependency: Python >=3.9 and python-pptx==1.0.2 (Pillow/lxml are
installed transitively). Static pptx_audit.py remains usable without it.
This module does not render slides and does not validate scientific truth.
All binary decks, images and version snapshots belong in runtime work/output
folders, never in the text-only Skill submission.
"""
from __future__ import annotations

import argparse
import copy
import datetime as dt
import hashlib
import json
import os
import posixpath
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

try:
    import pptx as _pptx
    from pptx import Presentation
    from pptx.util import Inches
except ImportError as exc:  # Audit-only installations remain functional.
    _pptx = None
    Presentation = None
    Inches = None
    _PPTX_IMPORT_ERROR = exc
else:
    _PPTX_IMPORT_ERROR = None

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
import pptx_audit  # noqa: E402
import result_guard  # noqa: E402

ENGINE_VERSION = "2.0.0"
REQUIRED_PPTX_VERSION = "1.0.2"
SUPPORTED_OPERATIONS = {"set_text", "set_notes", "replace_image"}
TEMPLATE_RE = re.compile(
    r"ppt/(?:slideMasters|slideLayouts|theme)/(?:_rels/)?[^/]+\.(?:xml|rels)$"
)


class StudioError(RuntimeError):
    """A user/actionable input, dependency, or preservation failure."""


def require_pptx():
    if _pptx is None:
        raise StudioError(
            "python-pptx is unavailable. Install exactly python-pptx==1.0.2 "
            "in the runtime (pip install python-pptx==1.0.2). inspect/build/edit/"
            "rollback are not emulated; pptx_audit.py and result_guard.py still "
            "run using only the standard library. Original error: "
            + str(_PPTX_IMPORT_ERROR)
        )
    if getattr(_pptx, "__version__", None) != REQUIRED_PPTX_VERSION:
        raise StudioError(
            f"python-pptx {getattr(_pptx, '__version__', 'unknown')} detected; "
            f"this tested engine requires {REQUIRED_PPTX_VERSION}."
        )


def load_json(path: Path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise StudioError(f"Cannot read JSON {path}: {type(exc).__name__}: {exc}") from exc


def write_json(path: Path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def sha256(path: Path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def norm_text(value):
    return re.sub(r"\s+", " ", str(value or "")).strip()


def placeholder_record(shape):
    if not getattr(shape, "is_placeholder", False):
        return None
    fmt = shape.placeholder_format
    return {
        "idx": str(fmt.idx),
        "type": str(fmt.type),
        "name": shape.name,
    }


def shape_record(shape):
    record = {
        "shape_id": shape.shape_id,
        "name": shape.name,
        "shape_type": str(shape.shape_type),
        "has_text_frame": bool(shape.has_text_frame),
        "text": shape.text if shape.has_text_frame else None,
        "box_emu": [shape.left, shape.top, shape.width, shape.height],
        "placeholder": placeholder_record(shape),
    }
    return record


def notes_text(slide):
    if not slide.has_notes_slide:
        return ""
    frame = slide.notes_slide.notes_text_frame
    return frame.text if frame is not None else ""


def inspect_deck(path: Path):
    require_pptx()
    path = Path(path)
    prs = Presentation(str(path))
    masters = []
    for master_index, master in enumerate(prs.slide_masters):
        layouts = []
        for layout_index, layout in enumerate(master.slide_layouts):
            layouts.append({
                "master_layout_index": layout_index,
                "name": layout.name,
                "part": str(layout.part.partname),
                "placeholders": [placeholder_record(s) for s in layout.placeholders],
            })
        masters.append({
            "master_index": master_index,
            "part": str(master.part.partname),
            "layouts": layouts,
            "placeholders": [placeholder_record(s) for s in master.placeholders],
        })
    slides = []
    for number, slide in enumerate(prs.slides, 1):
        slides.append({
            "slide": number,
            "slide_id": slide.slide_id,
            "layout_name": slide.slide_layout.name,
            "layout_part": str(slide.slide_layout.part.partname),
            "shapes": [shape_record(s) for s in slide.shapes],
            "notes": notes_text(slide),
        })
    # Global layout indices are the ones accepted by build.
    layouts = [{
        "layout_index": i,
        "name": layout.name,
        "part": str(layout.part.partname),
        "placeholders": [placeholder_record(s) for s in layout.placeholders],
    } for i, layout in enumerate(prs.slide_layouts)]
    return {
        "schema_version": "pptx_studio.inspect/v2",
        "engine_version": ENGINE_VERSION,
        "python_pptx_version": _pptx.__version__,
        "file": str(path),
        "sha256": sha256(path),
        "slide_width_emu": prs.slide_width,
        "slide_height_emu": prs.slide_height,
        "slide_count": len(prs.slides),
        "masters": masters,
        "layouts": layouts,
        "slides": slides,
        "template_part_hashes": pptx_audit.snapshot(path)["parts"],
        "rendering_performed": False,
    }


def resolve_layout(prs, spec):
    selector = spec.get("layout", spec.get("layout_name", spec.get("layout_index")))
    if selector is None:
        # Prefer a real title-and-content layout, never recreate a theme.
        for i, layout in enumerate(prs.slide_layouts):
            types = " ".join(str(s.placeholder_format.type) for s in layout.placeholders)
            if "TITLE" in types and ("BODY" in types or "OBJECT" in types):
                return layout
        if not len(prs.slide_layouts):
            raise StudioError("Template contains no slide layouts")
        return prs.slide_layouts[0]
    if isinstance(selector, dict):
        if "index" in selector:
            selector = selector["index"]
        else:
            selector = selector.get("name")
    if isinstance(selector, int):
        try:
            return prs.slide_layouts[selector]
        except IndexError as exc:
            raise StudioError(f"Unknown zero-based layout_index {selector}") from exc
    matches = [layout for layout in prs.slide_layouts if layout.name == selector]
    if len(matches) != 1:
        raise StudioError(f"Layout name {selector!r} matched {len(matches)} layouts; use layout_index")
    return matches[0]


def find_shape(slide, target):
    if isinstance(target, str):
        matches = [shape for shape in slide.shapes if shape.name == target]
    elif isinstance(target, int) and not isinstance(target, bool):
        matches = [s for s in slide.shapes if s.is_placeholder and s.placeholder_format.idx == target]
    elif isinstance(target, dict):
        matches = list(slide.shapes)
        if "shape_id" in target:
            matches = [s for s in matches if s.shape_id == target["shape_id"]]
        if "name" in target:
            matches = [s for s in matches if s.name == target["name"]]
        if "idx" in target:
            matches = [s for s in matches if s.is_placeholder and str(s.placeholder_format.idx) == str(target["idx"])]
        if "placeholder" in target:
            wanted = str(target["placeholder"]).upper()
            matches = [s for s in matches if s.is_placeholder and wanted in str(s.placeholder_format.type).upper()]
        if not any(k in target for k in ("shape_id", "name", "idx", "placeholder")):
            raise StudioError("Shape target requires shape_id, name, idx or placeholder")
    else:
        raise StudioError(f"Invalid shape target: {target!r}")
    if len(matches) != 1:
        raise StudioError(f"Shape target {target!r} matched {len(matches)} shapes; expected exactly one")
    return matches[0]


def find_or_clone_layout_shape(slide, layout, target):
    """Clone an explicitly requested latent footer placeholder from its layout."""
    try:
        return find_shape(slide, target)
    except StudioError as slide_error:
        try:
            source = find_shape(layout, target)
        except StudioError:
            raise slide_error
        if not source.is_placeholder:
            raise slide_error
        element = copy.deepcopy(source.element)
        slide.shapes._spTree.insert_element_before(element, "p:extLst")
        return find_shape(slide, target)


def default_body(slide):
    candidates = []
    for shape in slide.placeholders:
        if shape == slide.shapes.title or not shape.has_text_frame:
            continue
        kind = str(shape.placeholder_format.type).upper()
        if any(word in kind for word in ("BODY", "OBJECT", "CONTENT", "SUBTITLE")):
            candidates.append(shape)
    if len(candidates) == 1:
        return candidates[0]
    if len(candidates) > 1:
        body_named = [s for s in candidates if any(x in s.name.lower() for x in ("body", "content", "正文"))]
        if len(body_named) == 1:
            return body_named[0]
    raise StudioError(
        f"Slide {slide.slide_id} needs body_placeholder (idx/name); "
        f"default body matched {len(candidates)} placeholders"
    )


def set_shape_text(shape, text):
    if not shape.has_text_frame:
        raise StudioError(f"Shape {shape.name!r} has no editable text frame")
    before = shape.text
    lines = str(text).split("\n")
    frame = shape.text_frame
    frame.clear()
    frame.paragraphs[0].text = lines[0]
    for line in lines[1:]:
        frame.add_paragraph().text = line
    return before, shape.text


def set_slide_notes(slide, text):
    before = notes_text(slide)
    frame = slide.notes_slide.notes_text_frame
    if frame is None:
        raise StudioError(f"Slide {slide.slide_id} has no notes body placeholder")
    frame.text = str(text)
    return before, notes_text(slide)


def validate_plan(plan):
    if not isinstance(plan, dict) or not isinstance(plan.get("slides"), list) or not plan["slides"]:
        raise StudioError("slide_plan must be an object with a nonempty slides array")
    slides = plan["slides"]
    expected = plan.get("expected_slide_count", plan.get("slide_count"))
    if expected is not None and (not isinstance(expected, int) or expected != len(slides)):
        raise StudioError(f"Page assertion failed: expected_slide_count={expected!r}, planned={len(slides)}")
    duration = plan.get("duration_seconds", plan.get("expected_duration_seconds"))
    if duration is not None:
        try:
            actual = sum(float(s.get("time_seconds", 0)) for s in slides)
            tolerance = float(plan.get("duration_tolerance_seconds", 0))
        except (TypeError, ValueError) as exc:
            raise StudioError("Duration values and tolerance must be numeric") from exc
        if abs(actual - float(duration)) > tolerance:
            raise StudioError(f"Duration assertion failed: planned={actual}, expected={duration}, tolerance={tolerance}")
    seen_ids = set()
    for index, slide in enumerate(slides, 1):
        if not isinstance(slide, dict):
            raise StudioError(f"Slide {index} is not an object")
        slide_id = slide.get("slide_id", index)
        if slide_id in seen_ids:
            raise StudioError(f"Duplicate slide_id: {slide_id}")
        seen_ids.add(slide_id)
        evidence = slide.get("evidence")
        if not isinstance(evidence, list) or not evidence:
            raise StudioError(f"Evidence assertion failed on slide {index}: evidence must be nonempty")
        for item in evidence:
            if not isinstance(item, dict) or not all(norm_text(item.get(k)) for k in ("source_file", "locator", "supports")):
                raise StudioError(
                    f"Evidence assertion failed on slide {index}: every item needs source_file, locator, supports"
                )
        title = str(slide.get("title", ""))
        body = str(slide.get("on_slide_text", slide.get("body", "")))
        notes = str(slide.get("speaker_notes", ""))
        if not norm_text(notes):
            raise StudioError(f"Slide {index} has empty speaker_notes")
        if norm_text(notes) in {norm_text(title), norm_text(body), norm_text(title + " " + body)}:
            raise StudioError(f"Slide {index} speaker_notes repeat page text")
        if not isinstance(slide.get("time_seconds"), (int, float)) or slide["time_seconds"] < 0:
            raise StudioError(f"Slide {index} needs nonnegative numeric time_seconds")


def evidence_document(plan, deck_path):
    entries = []
    for number, slide in enumerate(plan["slides"], 1):
        evidence = copy.deepcopy(slide["evidence"])
        fact_ids = []
        for item in evidence:
            for fact_id in item.get("fact_ids", []):
                fact_ids.append(fact_id)
            if item.get("fact_id") is not None:
                fact_ids.append(item["fact_id"])
        entries.append({
            "slide": number,
            "slide_id": slide.get("slide_id", number),
            "claim": slide.get("claim", slide.get("title", "")),
            "narrative_role": slide.get("narrative_role"),
            "fact_ids": fact_ids,
            "sources": evidence,
            "visual_binding": slide.get("visual", {"images": slide.get("images", [])}),
            "notes_binding": slide.get("speaker_notes"),
            "time_seconds": slide["time_seconds"],
            "uncertainties": slide.get("uncertainties", []),
        })
    return {
        "schema_version": "pptx_studio.evidence_map/v2",
        "case_id": plan.get("case_id"),
        "deck": str(deck_path),
        "slide_count": len(entries),
        "duration_seconds": sum(s["time_seconds"] for s in plan["slides"]),
        "slides": entries,
    }


def image_box(slide, spec):
    if "placeholder" in spec or "target" in spec:
        shape = find_shape(slide, spec.get("target", spec.get("placeholder")))
        return [shape.left, shape.top, shape.width, shape.height]
    values = spec.get("box_inches")
    if not isinstance(values, list) or len(values) != 4:
        raise StudioError("Image needs target/placeholder or box_inches=[left,top,width,height]")
    try:
        box = [int(Inches(float(v))) for v in values]
    except (TypeError, ValueError) as exc:
        raise StudioError("box_inches values must be numeric") from exc
    if box[2] <= 0 or box[3] <= 0:
        raise StudioError("Image box width and height must be positive")
    return box


def image_pixel_size(path):
    require_pptx()
    from pptx.parts.image import Image
    return Image.from_file(str(path)).size


def cover_crop(native_size, box):
    native_ratio = native_size[0] / native_size[1]
    box_ratio = box[2] / box[3]
    if native_ratio > box_ratio:
        total = 1.0 - box_ratio / native_ratio
        return total / 2, 0.0, total / 2, 0.0
    total = 1.0 - native_ratio / box_ratio
    return 0.0, total / 2, 0.0, total / 2


def contain_box(native_size, box):
    scale = min(box[2] / native_size[0], box[3] / native_size[1])
    width, height = int(native_size[0] * scale), int(native_size[1] * scale)
    return [int(box[0] + (box[2] - width) / 2), int(box[1] + (box[3] - height) / 2), width, height]


def apply_picture_fit(picture, native_size, original_box, fit):
    if fit not in ("contain", "cover"):
        raise StudioError("Image fit must be contain or cover")
    picture.crop_left = picture.crop_right = picture.crop_top = picture.crop_bottom = 0.0
    if fit == "contain":
        box = contain_box(native_size, original_box)
        picture.left, picture.top, picture.width, picture.height = box
    else:
        picture.left, picture.top, picture.width, picture.height = original_box
        picture.crop_left, picture.crop_top, picture.crop_right, picture.crop_bottom = cover_crop(native_size, original_box)
    return {
        "fit": fit,
        "native_pixels": list(native_size),
        "requested_box_emu": list(original_box),
        "actual_box_emu": [picture.left, picture.top, picture.width, picture.height],
        "crop": [picture.crop_left, picture.crop_top, picture.crop_right, picture.crop_bottom],
    }


def add_image(slide, spec, plan_dir):
    raw_path = spec.get("path")
    if not raw_path:
        raise StudioError("Image entry needs path")
    path = Path(raw_path)
    if not path.is_absolute():
        path = plan_dir / path
    if not path.is_file():
        raise StudioError(f"Image not found: {path}")
    box = image_box(slide, spec)
    native = image_pixel_size(path)
    fit = spec.get("fit", "contain")
    # Insert natively editable picture; final crop/geometry is explicitly set below.
    picture = slide.shapes.add_picture(str(path), box[0], box[1], box[2], box[3])
    record = apply_picture_fit(picture, native, box, fit)
    record.update({"path": str(path), "shape_id": picture.shape_id, "name": picture.name})
    return record


def replace_picture(picture, spec, operation_dir):
    if str(picture.shape_type).upper().startswith("PICTURE") is False:
        raise StudioError(f"replace_image target {picture.name!r} is not a native picture")
    raw_path = spec.get("path") or spec.get("image")
    if not raw_path:
        raise StudioError("replace_image needs path")
    path = Path(raw_path)
    if not path.is_absolute():
        path = operation_dir / path
    if not path.is_file():
        raise StudioError(f"Replacement image not found: {path}")
    slide = picture.part.slide
    old_box = [picture.left, picture.top, picture.width, picture.height]
    image_part, rid = slide.part.get_or_add_image_part(str(path))
    picture._pic.blipFill.blip.embed = rid
    record = apply_picture_fit(picture, image_part.image.size, old_box, spec.get("fit", "contain"))
    record.update({"path": str(path), "shape_id": picture.shape_id, "name": picture.name})
    return record


def remove_template_slides(prs):
    # Template masters/layouts/themes stay attached; only ordered template slides go.
    for slide_id in list(prs.slides._sldIdLst):
        prs.part.drop_rel(slide_id.rId)
        prs.slides._sldIdLst.remove(slide_id)


def restore_template_parts(before, after):
    """Restore only pre-existing immutable template parts after serialization."""
    with zipfile.ZipFile(before) as bz:
        originals = {info.filename: bz.read(info.filename) for info in bz.infolist()
                     if TEMPLATE_RE.fullmatch(info.filename)}
        fd, temp_name = tempfile.mkstemp(prefix=after.stem + "-", suffix=".pptx", dir=str(after.parent))
        os.close(fd)
        temp = Path(temp_name)
        try:
            with zipfile.ZipFile(after) as az, zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as oz:
                after_names = set(az.namelist())
                for info in az.infolist():
                    oz.writestr(info, originals.get(info.filename, az.read(info.filename)))
                for info in bz.infolist():
                    if info.filename in originals and info.filename not in after_names:
                        oz.writestr(info, originals[info.filename])
            os.replace(temp, after)
        finally:
            if temp.exists():
                temp.unlink()


def removable_template_media(path):
    """Return media used by deleted slides and by no surviving package part."""
    with zipfile.ZipFile(path) as zf:
        slides, _, errors = pptx_audit.ordered_slides(zf)
        if errors:
            raise StudioError("Invalid template: " + "; ".join(errors))
        deleted_rels = {pptx_audit.rels_name(part) for part in slides}
        candidates = set()
        for part in slides:
            for rel in pptx_audit.relationships(zf, part).values():
                target = rel.get("ResolvedTarget", "")
                if target.startswith("ppt/media/"):
                    candidates.add(target)
        protected = set()
        for name in zf.namelist():
            if not name.endswith(".rels") or name in deleted_rels:
                continue
            owner = posixpath.join(posixpath.dirname(posixpath.dirname(name)),
                                   posixpath.basename(name)[:-5])
            for rel in pptx_audit.relationships(zf, owner).values():
                target = rel.get("ResolvedTarget", "")
                if target.startswith("ppt/media/"):
                    protected.add(target)
        return candidates - protected


def preservation_report(before_path, after_path, untouched_slide_parts=(), allowed_removed_media=()):
    before = pptx_audit.snapshot(before_path)
    after = pptx_audit.snapshot(after_path)
    template_changes = pptx_audit.changed_keys(before["parts"], after["parts"])
    media_changes = pptx_audit.changed_keys(before["media"], after["media"])
    allowed_removed = set(allowed_removed_media) & set(media_changes["removed"])
    errors = []
    if template_changes["removed"] or template_changes["changed"]:
        errors.append("Existing master/layout/theme parts changed or disappeared")
    if set(media_changes["removed"]) - allowed_removed or media_changes["changed"]:
        errors.append("Existing media parts changed or disappeared")
    with zipfile.ZipFile(before_path) as bz, zipfile.ZipFile(after_path) as az:
        after_names = set(az.namelist())
        for part in untouched_slide_parts:
            if part not in after_names or bz.read(part) != az.read(part):
                errors.append(f"Unauthorized slide XML changed: {part}")
    return {
        "template_part_changes": template_changes,
        "media_changes": media_changes,
        "allowed_removed_media": sorted(allowed_removed),
        "untouched_slide_parts": list(untouched_slide_parts),
        "errors": errors,
        "passed": not errors,
    }


def output_paths(args, deck):
    output = Path(deck)
    parent = output.parent
    return {
        "evidence": Path(getattr(args, "evidence_map", None) or parent / "evidence_map.json"),
        "changes": Path(getattr(args, "changes", None) or parent / "changes.json"),
        "versions": Path(getattr(args, "versions", None) or parent / "versions.json"),
        "audit": Path(getattr(args, "audit", None) or parent / "pptx_audit.json"),
        "diff": Path(getattr(args, "diff", None) or parent / "source_diff.json"),
    }


def update_result(args, deck, paths, changes, version):
    case_path = getattr(args, "case", None)
    result_path = getattr(args, "result", None)
    if not case_path and not result_path:
        return None
    if not case_path or not result_path:
        raise StudioError("--case and --result must be supplied together")
    case = load_json(Path(case_path))
    result_path = Path(result_path)
    result = load_json(result_path) if result_path.exists() else result_guard.scaffold(case)
    result["case_id"] = result_guard.case_id(case)
    if "deck" in result:
        result["deck"] = str(deck)
    evidence_data = load_json(paths["evidence"])
    if "evidence" in result and isinstance(result["evidence"], list) and "slides" in evidence_data:
        result["evidence"] = evidence_data["slides"]
    artifacts = result.setdefault("artifacts", {})
    artifacts.update({
        "deck": str(deck), "evidence_map": str(paths["evidence"]),
        "changes": str(paths["changes"]), "versions": str(paths["versions"]),
        "pptx_audit": str(paths["audit"]),
    })
    if paths["diff"].is_file():
        artifacts["source_diff"] = str(paths["diff"])
    records_key = next((k for k in ("change_records", "changes", "version_history") if k in result), "change_records")
    result.setdefault(records_key, []).append({"version": version, "changes": changes})
    # Keep partial even if an older result was marked complete before this revision.
    status_key = "status" if "status" in result or "run_status" not in result else "run_status"
    if isinstance(result.get(status_key), dict):
        result[status_key]["state"] = "partial"
    else:
        result[status_key] = "partial"
    write_json(result_path, result)
    report = result_guard.check(case, result, [Path(deck), paths["evidence"]])
    report_path = result_path.with_name("result_check.json")
    write_json(report_path, report)
    return report


def build_deck(template, plan_path, output, args=None):
    require_pptx()
    template, plan_path, output = Path(template), Path(plan_path), Path(output)
    plan = load_json(plan_path)
    validate_plan(plan)
    allowed_removed_media = removable_template_media(template)
    prs = Presentation(str(template))
    remove_template_slides(prs)
    image_records = []
    for number, spec in enumerate(plan["slides"], 1):
        layout = resolve_layout(prs, spec)
        slide = prs.slides.add_slide(layout)
        title_spec = spec.get("title_placeholder")
        title_shape = find_shape(slide, title_spec) if title_spec is not None else slide.shapes.title
        if title_shape is None:
            raise StudioError(f"Slide {number} has no title placeholder; set title_placeholder")
        if "title" in spec:
            set_shape_text(title_shape, spec["title"])
        body_text = spec.get("on_slide_text", spec.get("body"))
        if body_text is not None:
            body_spec = spec.get("body_placeholder")
            body_shape = find_shape(slide, body_spec) if body_spec is not None else default_body(slide)
            set_shape_text(body_shape, body_text)
        if spec.get("footer") is not None:
            if spec.get("footer_placeholder") is None:
                raise StudioError(f"Slide {number} footer requires footer_placeholder idx/name")
            footer_shape = find_or_clone_layout_shape(slide, layout, spec["footer_placeholder"])
            set_shape_text(footer_shape, spec["footer"])
        set_slide_notes(slide, spec["speaker_notes"])
        for image in spec.get("images", []):
            image_records.append({"slide": number, **add_image(slide, image, plan_path.parent)})
    if len(prs.slides) != len(plan["slides"]):
        raise StudioError("Generated page count differs from plan")
    output.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(output))
    restore_template_parts(template, output)
    paths = output_paths(args, output) if args is not None else {
        "evidence": output.parent / "evidence_map.json",
        "changes": output.parent / "changes.json",
        "versions": output.parent / "versions.json",
        "audit": output.parent / "pptx_audit.json",
        "diff": output.parent / "source_diff.json",
    }
    evidence = evidence_document(plan, output)
    write_json(paths["evidence"], evidence)
    preserve = preservation_report(template, output, allowed_removed_media=allowed_removed_media)
    audit = pptx_audit.audit(output, expected=len(plan["slides"]), baseline=template)
    write_json(paths["audit"], audit)
    version = getattr(args, "version", None) or "v01"
    changes = [{
        "version": version, "slide": s.get("slide_id", i),
        "operation": "build", "layout": s.get("layout", s.get("layout_name", s.get("layout_index", "auto"))),
        "reason": s.get("narrative_role", "planned paper narrative"),
        "fact_ids": evidence["slides"][i - 1]["fact_ids"],
    } for i, s in enumerate(plan["slides"], 1)]
    change_doc = {
        "schema_version": "pptx_studio.changes/v2", "version": version,
        "created_at": now(), "operations": changes, "images": image_records,
        "preservation": preserve,
    }
    write_json(paths["changes"], change_doc)
    versioned_changes = paths["changes"].with_name(f"{paths['changes'].stem}_{version}{paths['changes'].suffix}")
    write_json(versioned_changes, change_doc)
    versions = {
        "schema_version": "pptx_studio.versions/v2", "current_version": version,
        "versions": [{"version": version, "parent_version": None, "file": str(output),
                      "sha256": sha256(output), "template": str(template),
                      "rollback_file": None, "changes": str(versioned_changes)}],
    }
    write_json(paths["versions"], versions)
    errors = list(audit["errors"]) + list(preserve["errors"])
    if errors:
        raise StudioError("Post-build audit failed: " + "; ".join(errors))
    result_report = update_result(args, output, paths, changes, version) if args is not None else None
    return {"deck": str(output), "slide_count": len(prs.slides), "audit_errors": audit["errors"],
            "audit_warnings": audit["warnings"], "preservation": preserve,
            "evidence_map": str(paths["evidence"]), "changes": str(paths["changes"]),
            "versions": str(paths["versions"]), "result_check": result_report}


def original_slide_parts(path):
    with zipfile.ZipFile(path) as zf:
        slides, _, errors = pptx_audit.ordered_slides(zf)
        if errors:
            raise StudioError("Invalid starting deck: " + "; ".join(errors))
        return slides


def preserve_unspecified_parts(before, after, target_numbers):
    """Reinstate every unauthorized original part, including raw slide XML.

    python-pptx remains responsible for the actual edits. This final OPC pass
    prevents serializer/package side effects outside the explicit edit scope.
    New parts (notes, media and relationships) from the edited deck survive.
    """
    original_slides = original_slide_parts(before)
    authorized = {"[Content_Types].xml"}
    with zipfile.ZipFile(before) as zf:
        for number in target_numbers:
            part = original_slides[number - 1]
            authorized.add(part)
            authorized.add(pptx_audit.rels_name(part))
            for rel in pptx_audit.relationships(zf, part).values():
                if rel.get("Type", "").endswith("/notesSlide"):
                    notes = rel.get("ResolvedTarget")
                    if notes:
                        authorized.add(notes)
                        authorized.add(pptx_audit.rels_name(notes))
        # A first notes slide creates a presentation-level notesMaster relationship.
        # Keep the regenerated presentation and its rels only for that new linkage;
        # all unrelated original parts are still restored byte-for-byte below.
        before_notes_master = any(rel.get("Type", "").endswith("/notesMaster")
                                  for rel in pptx_audit.relationships(zf, "ppt/presentation.xml").values())
        with zipfile.ZipFile(after) as az:
            after_notes_master = next((rel for rel in pptx_audit.relationships(az, "ppt/presentation.xml").values()
                                       if rel.get("Type", "").endswith("/notesMaster")), None)
        new_notes_master_rid = None
        if after_notes_master and not before_notes_master:
            new_notes_master_rid = after_notes_master["Id"]
            authorized.update({"ppt/presentation.xml", "ppt/_rels/presentation.xml.rels"})
        untouched = [p for i, p in enumerate(original_slides, 1) if i not in target_numbers]
        fd, temp_name = tempfile.mkstemp(prefix=after.stem + "-", suffix=".pptx", dir=str(after.parent))
        os.close(fd)
        temp = Path(temp_name)
        try:
            with zipfile.ZipFile(after) as az, zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as oz:
                after_names = set(az.namelist())
                for info in az.infolist():
                    data = az.read(info.filename)
                    if info.filename in zf.namelist() and info.filename not in authorized:
                        data = zf.read(info.filename)
                    if info.filename == "ppt/presentation.xml" and new_notes_master_rid:
                        root = ET.fromstring(data)
                        notes_ids = root.find("p:notesMasterIdLst", pptx_audit.NS)
                        if notes_ids is None:
                            notes_ids = ET.Element("{%s}notesMasterIdLst" % pptx_audit.NS["p"])
                            master_ids = root.find("p:sldMasterIdLst", pptx_audit.NS)
                            root.insert(list(root).index(master_ids) + 1 if master_ids is not None else 0, notes_ids)
                        if not list(notes_ids):
                            notes_id = ET.SubElement(notes_ids, "{%s}notesMasterId" % pptx_audit.NS["p"])
                            notes_id.set(pptx_audit.RID, new_notes_master_rid)
                        data = ET.tostring(root, encoding="utf-8", xml_declaration=True)
                    oz.writestr(info, data)
                for info in zf.infolist():
                    if info.filename not in after_names and info.filename not in authorized:
                        oz.writestr(info, zf.read(info.filename))
            os.replace(temp, after)
        finally:
            if temp.exists():
                temp.unlink()
    return untouched


def edit_deck(before, operations_path, output, args=None):
    require_pptx()
    before, operations_path, output = Path(before), Path(operations_path), Path(output)
    document = load_json(operations_path)
    operations = document.get("operations") if isinstance(document, dict) else document
    if not isinstance(operations, list) or not operations:
        raise StudioError("Edit input must be an operations array or {operations:[...]} object")
    for op in operations:
        if not isinstance(op, dict) or op.get("op") not in SUPPORTED_OPERATIONS:
            raise StudioError(f"Unsupported operation; whitelist={sorted(SUPPORTED_OPERATIONS)}: {op!r}")
        if not isinstance(op.get("slide"), int) or isinstance(op.get("slide"), bool):
            raise StudioError("Every edit operation needs a 1-based integer slide")
    prs = Presentation(str(before))
    slide_count = len(prs.slides)
    targets = {op["slide"] for op in operations}
    if any(number < 1 or number > slide_count for number in targets):
        raise StudioError(f"Unknown slide target; valid range is 1..{slide_count}")
    changes = []
    for op in operations:
        number = op["slide"]
        slide = prs.slides[number - 1]
        operation = op["op"]
        base = {
            "op_id": op.get("op_id"), "slide": number, "slide_id": slide.slide_id,
            "operation": operation, "reason": op.get("reason", ""),
            "fact_ids": op.get("fact_ids", []),
        }
        if operation == "set_notes":
            before_value, after_value = set_slide_notes(slide, op.get("notes", op.get("text", "")))
            page_text = norm_text(" ".join(s.text for s in slide.shapes if s.has_text_frame))
            if not norm_text(after_value) or norm_text(after_value) in {
                    page_text, norm_text(slide.shapes.title.text if slide.shapes.title else "")}:
                raise StudioError(f"Slide {number} set_notes must be nonempty and not repeat page text")
            changes.append({**base, "before": before_value, "after": after_value,
                            "changed": before_value != after_value})
            continue
        target = op.get("target")
        if target is None:
            raise StudioError(f"{operation} on slide {number} needs an explicit target")
        shape = find_shape(slide, target)
        base["target"] = {"shape_id": shape.shape_id, "name": shape.name,
                          "placeholder": placeholder_record(shape)}
        if operation == "set_text":
            before_value, after_value = set_shape_text(shape, op.get("text", ""))
            changes.append({**base, "before": before_value, "after": after_value,
                            "changed": before_value != after_value})
        else:
            before_value = {"shape_id": shape.shape_id, "box_emu": [shape.left, shape.top, shape.width, shape.height]}
            image = replace_picture(shape, op, operations_path.parent)
            after_value = {"path": image["path"], "box_emu": image["actual_box_emu"], "fit": image["fit"]}
            changes.append({**base, "before": before_value, "after": after_value,
                            "changed": True, "image": image})
    output.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(output))
    untouched = preserve_unspecified_parts(before, output, targets)
    paths = output_paths(args, output) if args is not None else {
        "evidence": output.parent / "evidence_map.json", "changes": output.parent / "changes.json",
        "versions": output.parent / "versions.json", "audit": output.parent / "pptx_audit.json",
        "diff": output.parent / "source_diff.json",
    }
    difference = pptx_audit.diff(before, output)
    preserve = preservation_report(before, output, untouched)
    audit = pptx_audit.audit(output, expected=slide_count, baseline=before)
    write_json(paths["diff"], difference)
    write_json(paths["audit"], audit)
    versions_path = paths["versions"]
    versions = load_json(versions_path) if versions_path.exists() else {
        "schema_version": "pptx_studio.versions/v2", "versions": []}
    requested_version = getattr(args, "version", None)
    version = requested_version or f"v{len(versions['versions']) + 1:02d}"
    if any(v.get("version") == version for v in versions["versions"]):
        raise StudioError(f"Version already exists; choose a new --version: {version}")
    change_doc = {
        "schema_version": "pptx_studio.changes/v2", "version": version,
        "parent_deck": str(before), "created_at": now(), "operations": changes,
        "preservation": preserve, "before_after_diff": str(paths["diff"]),
    }
    write_json(paths["changes"], change_doc)
    versioned_changes = paths["changes"].with_name(f"{paths['changes'].stem}_{version}{paths['changes'].suffix}")
    write_json(versioned_changes, change_doc)
    edit_plan = getattr(args, "plan", None)
    if not edit_plan and isinstance(document, dict) and document.get("slide_plan"):
        edit_plan = operations_path.parent / document["slide_plan"]
    if edit_plan:
        plan = load_json(Path(edit_plan))
        validate_plan(plan)
        if len(plan["slides"]) != slide_count:
            raise StudioError("Edit slide_plan page count differs from starting/final deck")
        evidence = evidence_document(plan, output)
        evidence["changed_slide_evidence"] = [
            {"slide": c["slide"], "fact_ids": c["fact_ids"]} for c in changes]
    else:
        evidence = {
            "schema_version": "pptx_studio.evidence_map/v2", "deck": str(output),
            "changed_slide_evidence": [{"slide": c["slide"], "fact_ids": c["fact_ids"]} for c in changes],
            "uncertainties": ["No --plan supplied: full per-slide source locators were not regenerated."],
        }
    write_json(paths["evidence"], evidence)
    parent_version = getattr(args, "parent_version", None)
    version_record = {
        "version": version, "parent_version": parent_version, "file": str(output),
        "sha256": sha256(output), "rollback_file": str(before),
        "rollback_file_sha256": sha256(before), "changes": str(versioned_changes),
    }
    versions["versions"].append(version_record)
    versions["current_version"] = version
    write_json(versions_path, versions)
    errors = list(audit["errors"]) + list(preserve["errors"])
    if "error" in difference:
        errors.append(difference["error"])
    if errors:
        raise StudioError("Post-edit audit failed: " + "; ".join(errors))
    result_report = update_result(args, output, paths, changes, version) if args is not None else None
    return {"deck": str(output), "slide_count": slide_count, "operations": len(changes),
            "changed_operations": sum(c["changed"] for c in changes),
            "audit_errors": audit["errors"], "audit_warnings": audit["warnings"],
            "preservation": preserve, "source_diff": str(paths["diff"]),
            "evidence_map": str(paths["evidence"]), "changes": str(paths["changes"]),
            "versions": str(paths["versions"]), "result_check": result_report}


def rollback_version(versions_path, version, output):
    require_pptx()
    versions_path, output = Path(versions_path), Path(output)
    document = load_json(versions_path)
    matches = [v for v in document.get("versions", []) if v.get("version") == version]
    if len(matches) != 1:
        raise StudioError(f"Version {version!r} matched {len(matches)} records")
    record = matches[0]
    source = Path(record["file"])
    if not source.is_file():
        raise StudioError(f"Recorded version file is unavailable: {source}")
    if record.get("sha256") and sha256(source) != record["sha256"]:
        raise StudioError(f"Recorded version hash mismatch: {source}")
    # Verify readability before calling this a rollback.
    count = len(Presentation(str(source)).slides)
    output.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, output)
    document["current_version"] = version
    document.setdefault("rollbacks", []).append({"version": version, "restored_to": str(output), "at": now()})
    write_json(versions_path, document)
    return {"restored_version": version, "output": str(output), "slide_count": count, "sha256": sha256(output)}


def add_common(parser):
    parser.add_argument("--evidence-map", type=Path)
    parser.add_argument("--changes", type=Path)
    parser.add_argument("--versions", type=Path)
    parser.add_argument("--audit", type=Path)
    parser.add_argument("--diff", type=Path)
    parser.add_argument("--version")
    parser.add_argument("--case", type=Path, help="Actual case.json for result_guard integration")
    parser.add_argument("--result", type=Path, help="Existing/new result.json; remains partial")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    inspect_parser = sub.add_parser("inspect", help="Inspect actual masters/layouts/placeholders and slides")
    inspect_parser.add_argument("pptx", type=Path)
    inspect_parser.add_argument("--output", type=Path, required=True)
    build = sub.add_parser("build", help="Build editable deck from a complete slide_plan JSON")
    build.add_argument("--template", type=Path, required=True)
    build.add_argument("--plan", type=Path, required=True)
    build.add_argument("--output", type=Path, required=True)
    add_common(build)
    edit = sub.add_parser("edit", help="Apply whitelist operations to a copy of a starting deck")
    edit.add_argument("--before", type=Path, required=True)
    edit.add_argument("--operations", type=Path, required=True)
    edit.add_argument("--output", type=Path, required=True)
    edit.add_argument("--parent-version")
    edit.add_argument("--plan", type=Path, help="Full actual slide_plan; regenerates per-slide evidence map")
    add_common(edit)
    rollback = sub.add_parser("rollback", help="Restore a hash-checked recorded version")
    rollback.add_argument("--versions", type=Path, required=True)
    rollback.add_argument("--version", required=True)
    rollback.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "inspect":
            result = inspect_deck(args.pptx)
            write_json(args.output, result)
        elif args.command == "build":
            result = build_deck(args.template, args.plan, args.output, args)
        elif args.command == "edit":
            result = edit_deck(args.before, args.operations, args.output, args)
        else:
            result = rollback_version(args.versions, args.version, args.output)
        print(json.dumps(result, ensure_ascii=False, default=str))
        return 0
    except (StudioError, OSError, ValueError, KeyError, IndexError, zipfile.BadZipFile) as exc:
        error = {"status": "failed", "error_type": type(exc).__name__, "error": str(exc),
                 "dependency": f"python-pptx=={REQUIRED_PPTX_VERSION}",
                 "rendering_performed": False}
        output = getattr(args, "output", None)
        if output is not None and str(output).lower().endswith(".json"):
            try:
                write_json(Path(output), error)
            except OSError:
                pass
        print(json.dumps(error, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
