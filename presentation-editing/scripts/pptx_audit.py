#!/usr/bin/env python3
"""Dependency-free PPTX OPC/XML audit, source diff, and renderer-output check.

This tool never renders slides and never certifies scientific correctness. Text
overflow is a heuristic risk report; PDF/PNG checks require files really produced
by an external Office renderer.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import posixpath
import re
import struct
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "pr": "http://schemas.openxmlformats.org/package/2006/relationships",
}
RID = "{%s}id" % NS["r"]
REMBED = "{%s}embed" % NS["r"]
EMU_PER_PT = 12700


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def xml(zf: zipfile.ZipFile, name: str):
    return ET.fromstring(zf.read(name))


def rels_name(part: str) -> str:
    return posixpath.join(posixpath.dirname(part), "_rels", posixpath.basename(part) + ".rels")


def resolve(part: str, target: str) -> str:
    return posixpath.normpath(posixpath.join(posixpath.dirname(part), target)).lstrip("/")


def relationships(zf: zipfile.ZipFile, part: str):
    name = rels_name(part)
    if name not in zf.namelist():
        return {}
    root = xml(zf, name)
    result = {}
    for rel in root.findall("pr:Relationship", NS):
        item = dict(rel.attrib)
        if item.get("TargetMode") != "External":
            item["ResolvedTarget"] = resolve(part, item.get("Target", ""))
        result[item.get("Id", "")] = item
    return result


def texts(root) -> list[str]:
    return [(node.text or "") for node in root.findall(".//a:t", NS)]


def placeholders(root):
    result = []
    for shape in root.findall(".//p:sp", NS):
        ph = shape.find("p:nvSpPr/p:nvPr/p:ph", NS)
        if ph is None:
            continue
        name = shape.find("p:nvSpPr/p:cNvPr", NS)
        result.append({"idx": ph.get("idx", "0"), "type": ph.get("type", "body"),
                       "name": name.get("name", "") if name is not None else ""})
    return result


def notes_body_text(root):
    """Exclude slide image, slide number, date, header and footer placeholders."""
    kept = []
    for shape in root.findall(".//p:sp", NS):
        ph = shape.find("p:nvSpPr/p:nvPr/p:ph", NS)
        if ph is not None and ph.get("type", "body") not in ("body",):
            continue
        kept.extend(texts(shape))
    return kept


def image_size(data: bytes):
    """Return intrinsic pixel dimensions for common formats, else None."""
    try:
        if data.startswith(b"\x89PNG\r\n\x1a\n") and len(data) >= 24:
            return struct.unpack(">II", data[16:24])
        if data[:6] in (b"GIF87a", b"GIF89a") and len(data) >= 10:
            return struct.unpack("<HH", data[6:10])
        if data.startswith(b"\xff\xd8"):
            pos = 2
            while pos + 9 < len(data):
                if data[pos] != 0xFF:
                    pos += 1
                    continue
                while pos < len(data) and data[pos] == 0xFF:
                    pos += 1
                marker = data[pos]
                pos += 1
                if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
                    continue
                length = struct.unpack(">H", data[pos:pos + 2])[0]
                if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                              0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                    h, w = struct.unpack(">HH", data[pos + 3:pos + 7])
                    return w, h
                pos += length
        if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
            if data[12:16] == b"VP8X" and len(data) >= 30:
                w = 1 + int.from_bytes(data[24:27], "little")
                h = 1 + int.from_bytes(data[27:30], "little")
                return w, h
            if data[12:16] == b"VP8 " and len(data) >= 30:
                # Lossy VP8 frame header: 3-byte tag, sync code, then dimensions.
                sync = data.find(b"\x9d\x01\x2a", 20, 30)
                if sync >= 0 and sync + 7 <= len(data):
                    w, h = struct.unpack("<HH", data[sync + 3:sync + 7])
                    return w & 0x3FFF, h & 0x3FFF
    except (IndexError, struct.error, ValueError):
        return None
    return None


def ordered_slides(zf: zipfile.ZipFile):
    pres = "ppt/presentation.xml"
    root = xml(zf, pres)
    rels = relationships(zf, pres)
    slides, errors = [], []
    for node in root.findall("p:sldIdLst/p:sldId", NS):
        rid = node.get(RID, "")
        rel = rels.get(rid)
        if not rel:
            errors.append("presentation slide relationship missing: " + rid)
            continue
        target = rel.get("ResolvedTarget", "")
        if target not in zf.namelist():
            errors.append("slide part missing: " + target)
            continue
        slides.append(target)
    size = root.find("p:sldSz", NS)
    dims = (int(size.get("cx")), int(size.get("cy"))) if size is not None else (12192000, 6858000)
    return slides, dims, errors


def geometry(shape):
    xfrm = shape.find("p:spPr/a:xfrm", NS)
    if xfrm is None:
        xfrm = shape.find("p:xfrm", NS)
    if xfrm is None:
        return None
    off, ext = xfrm.find("a:off", NS), xfrm.find("a:ext", NS)
    if off is None or ext is None:
        return None
    try:
        return tuple(int(v) for v in (off.get("x"), off.get("y"), ext.get("cx"), ext.get("cy")))
    except (TypeError, ValueError):
        return None


def overflow_risk(shape, slide_dims):
    """Conservative text-box estimate; it is deliberately not a renderer result."""
    body = shape.find("p:txBody", NS)
    if body is None:
        return None
    text = "".join(texts(body)).strip()
    if not text:
        return None
    box = geometry(shape)
    if box is None:
        return {"text": text[:100], "risk": "unknown", "reason": "missing shape transform"}
    x, y, cx, cy = box
    body_pr = body.find("a:bodyPr", NS)
    attrs = body_pr.attrib if body_pr is not None else {}
    ins = {k: int(attrs.get(k, default)) for k, default in
           (("lIns", 91440), ("rIns", 91440), ("tIns", 45720), ("bIns", 45720))}
    width = max(1, cx - ins["lIns"] - ins["rIns"])
    height = max(1, cy - ins["tIns"] - ins["bIns"])
    estimated = 0.0
    sizes = []
    paragraphs = body.findall("a:p", NS)
    for para in paragraphs or [body]:
        ptext = "".join((n.text or "") for n in para.findall(".//a:t", NS))
        psizes = [int(n.get("sz")) / 100 for n in para.findall(".//*[@sz]", NS)
                  if (n.get("sz") or "").isdigit()]
        font = max(psizes) if psizes else 18.0
        sizes.extend(psizes)
        logical_lines = ptext.split("\n") or [""]
        lines = 0
        for line in logical_lines:
            units = sum(1.0 if ord(ch) > 0x2E7F else (0.28 if ch.isspace() else 0.56)
                        for ch in line)
            lines += max(1, math.ceil(units * font / max(width / EMU_PER_PT, 1)))
        estimated += lines * font * 1.22 * EMU_PER_PT
    ratio = estimated / height
    reasons = []
    if ratio > 1.0:
        reasons.append("estimated text height exceeds box")
    if x < 0 or y < 0 or x + cx > slide_dims[0] or y + cy > slide_dims[1]:
        reasons.append("shape crosses slide bounds")
    if sizes and min(sizes) < 1200:
        reasons.append("explicit font below 12 pt")
    if body_pr is not None and body_pr.find("a:normAutofit", NS) is not None and ratio > 0.85:
        reasons.append("autofit may shrink dense text")
    if not reasons:
        return None
    return {
        "text": text[:160], "risk": "review", "reasons": reasons,
        "estimated_height_ratio": round(ratio, 3), "box_emu": [x, y, cx, cy],
        "note": "heuristic only; inspect the real Office-rendered page",
    }


def audit(path: Path, expected=None, baseline=None):
    report = {
        "file": str(path), "audit_type": "static_opc_xml", "errors": [], "warnings": [],
        "rendering": {"performed": False, "reason": "use the evaluator-provided Office renderer; this is not a visual check"},
        "slides": [],
    }
    if not path.is_file():
        report["errors"].append("PPTX not found: " + str(path))
        return report
    try:
        with zipfile.ZipFile(path) as zf:
            bad = zf.testzip()
            if bad:
                report["errors"].append("ZIP CRC failure: " + bad)
            names = set(zf.namelist())
            for required in ("[Content_Types].xml", "ppt/presentation.xml", "_rels/.rels"):
                if required not in names:
                    report["errors"].append("required OPC part missing: " + required)
            if "ppt/presentation.xml" not in names:
                return report
            slides, dims, errors = ordered_slides(zf)
            report["errors"].extend(errors)
            report["slide_count"] = len(slides)
            if not slides:
                report["errors"].append("presentation contains no ordered slides")
            report["slide_size_emu"] = list(dims)
            if expected is not None and len(slides) != expected:
                report["errors"].append(f"slide count {len(slides)} != expected {expected}")
            media = sorted(n for n in names if n.startswith("ppt/media/") and not n.endswith("/"))
            report["media"] = [{"part": n, "sha256": sha(zf.read(n))} for n in media]
            report["template_parts"] = {
                "masters": sorted(n for n in names if re.fullmatch(r"ppt/slideMasters/slideMaster\d+\.xml", n)),
                "layouts": sorted(n for n in names if re.fullmatch(r"ppt/slideLayouts/slideLayout\d+\.xml", n)),
                "themes": sorted(n for n in names if re.fullmatch(r"ppt/theme/theme\d+\.xml", n)),
            }
            for index, part in enumerate(slides, 1):
                root = xml(zf, part)
                rels = relationships(zf, part)
                entry = {"index": index, "part": part, "text": "\n".join(texts(root)),
                         "placeholders": placeholders(root), "overflow_risks": [],
                         "image_risks": [], "relationship_errors": []}
                layout = next((r for r in rels.values() if r.get("Type", "").endswith("/slideLayout")), None)
                if not layout or layout.get("ResolvedTarget") not in names:
                    entry["relationship_errors"].append("slide has no valid slideLayout relationship")
                else:
                    entry["layout"] = layout["ResolvedTarget"]
                    entry["layout_placeholders"] = placeholders(xml(zf, entry["layout"]))
                    layout_indices = {p["idx"] for p in entry["layout_placeholders"]}
                    entry["unmatched_placeholder_indices"] = [
                        p["idx"] for p in entry["placeholders"]
                        if p["idx"] not in layout_indices and p["type"] not in ("dt", "ftr", "sldNum")]
                    lrels = relationships(zf, entry["layout"])
                    master = next((r for r in lrels.values() if r.get("Type", "").endswith("/slideMaster")), None)
                    if not master or master.get("ResolvedTarget") not in names:
                        entry["relationship_errors"].append("layout has no valid slideMaster relationship")
                    else:
                        entry["master"] = master["ResolvedTarget"]
                        mrels = relationships(zf, entry["master"])
                        theme = next((r for r in mrels.values() if r.get("Type", "").endswith("/theme")), None)
                        if theme and theme.get("ResolvedTarget") in names:
                            entry["theme"] = theme["ResolvedTarget"]
                        else:
                            entry["relationship_errors"].append("master has no valid theme relationship")
                notes = next((r for r in rels.values() if r.get("Type", "").endswith("/notesSlide")), None)
                entry["has_notes_relationship"] = bool(notes)
                entry["notes_text"] = ""
                if notes and notes.get("ResolvedTarget") in names:
                    entry["notes_text"] = "\n".join(notes_body_text(xml(zf, notes["ResolvedTarget"]))).strip()
                for shape in root.findall(".//p:sp", NS):
                    risk = overflow_risk(shape, dims)
                    if risk:
                        entry["overflow_risks"].append(risk)
                for pic in root.findall(".//p:pic", NS):
                    box = geometry(pic)
                    blip = pic.find(".//a:blip", NS)
                    if not box or blip is None:
                        continue
                    rel = rels.get(blip.get(REMBED, ""))
                    if not rel or rel.get("ResolvedTarget") not in names:
                        entry["image_risks"].append({"risk": "missing image relationship"})
                        continue
                    target = rel["ResolvedTarget"]
                    intrinsic = image_size(zf.read(target))
                    if not intrinsic or not intrinsic[0] or not intrinsic[1] or not box[2] or not box[3]:
                        continue
                    if pic.find(".//a:srcRect", NS) is not None:
                        continue  # Cropping can intentionally change the displayed ratio.
                    native = intrinsic[0] / intrinsic[1]
                    shown = box[2] / box[3]
                    if abs(shown / native - 1) > 0.02:
                        entry["image_risks"].append({
                            "risk": "possible_aspect_distortion", "part": target,
                            "native_ratio": round(native, 4), "shown_ratio": round(shown, 4),
                            "note": "rotation/group transforms and intentional cropping need visual review",
                        })
                for key in ("relationship_errors", "overflow_risks", "image_risks", "unmatched_placeholder_indices"):
                    if entry.get(key):
                        report["warnings"].append(f"slide {index}: {key}={len(entry[key])}")
                report["slides"].append(entry)
            report["notes_slide_count"] = sum(bool(s["notes_text"]) for s in report["slides"])
            report["template_relationships_complete"] = all(
                s.get("layout") and s.get("master") and s.get("theme") for s in report["slides"])
    except (zipfile.BadZipFile, ET.ParseError, KeyError, ValueError) as exc:
        report["errors"].append(f"unreadable PPTX/XML: {type(exc).__name__}: {exc}")
    if baseline:
        report["source_diff"] = diff(baseline, path)
    return report


def snapshot(path: Path):
    result = {"file": str(path), "parts": {}, "media": {}, "slides": []}
    with zipfile.ZipFile(path) as zf:
        names = set(zf.namelist())
        for name in names:
            if (re.fullmatch(r"ppt/(slideMasters|slideLayouts|theme)/[^/]+\.xml", name)
                    or re.fullmatch(r"ppt/(slideMasters|slideLayouts)/_rels/[^/]+\.rels", name)):
                result["parts"][name] = sha(zf.read(name))
            if name.startswith("ppt/media/") and not name.endswith("/"):
                result["media"][name] = sha(zf.read(name))
        if "ppt/presentation.xml" in names:
            slides, _, _ = ordered_slides(zf)
            for part in slides:
                root = xml(zf, part)
                rels = relationships(zf, part)
                layout = next((r.get("ResolvedTarget") for r in rels.values()
                               if r.get("Type", "").endswith("/slideLayout")), None)
                result["slides"].append({"part": part, "text": texts(root), "layout": layout})
    return result


def changed_keys(before: dict, after: dict):
    b, a = set(before), set(after)
    return {
        "added": sorted(a - b),
        "removed": sorted(b - a),
        "changed": sorted(k for k in a & b if before[k] != after[k]),
    }


def diff(before_path, after_path):
    """Compare source preservation by part hash and ordered slide text."""
    before_path, after_path = Path(before_path), Path(after_path)
    try:
        before, after = snapshot(before_path), snapshot(after_path)
        template = changed_keys(before["parts"], after["parts"])
        media = changed_keys(before["media"], after["media"])
        slide_changes = []
        for idx in range(max(len(before["slides"]), len(after["slides"]))):
            b = before["slides"][idx] if idx < len(before["slides"]) else None
            a = after["slides"][idx] if idx < len(after["slides"]) else None
            if b != a:
                slide_changes.append({"index": idx + 1,
                                      "before_part": b and b["part"], "after_part": a and a["part"],
                                      "text_changed": (b and b["text"]) != (a and a["text"]),
                                      "layout_before": b and b["layout"], "layout_after": a and a["layout"]})
        preserved = not (template["removed"] or template["changed"] or media["removed"] or media["changed"])
        return {
            "before": str(before_path), "after": str(after_path),
            "before_slide_count": len(before["slides"]), "after_slide_count": len(after["slides"]),
            "template_part_changes": template, "media_changes": media,
            "changed_slide_positions": slide_changes,
            "unchanged_source_parts_preserved": preserved,
            "interpretation": "Hash/text diff only. Added slides and intentional edits are not automatically errors; review all changes against the instruction.",
        }
    except (OSError, zipfile.BadZipFile, ET.ParseError, KeyError, ValueError) as exc:
        return {"before": str(before_path), "after": str(after_path),
                "error": f"diff failed: {type(exc).__name__}: {exc}",
                "unchanged_source_parts_preserved": None}


def render_check(pdf: Path, png_dir: Path, expected=None):
    report = {"rendering": {"mode": "audit_of_external_renderer_outputs",
                            "external_renderer_required": True,
                            "renderer_identity_verified": False,
                            "visual_review_performed": False},
              "errors": [], "warnings": []}
    if not pdf.is_file() or pdf.stat().st_size < 8:
        report["errors"].append("renderer PDF missing or empty: " + str(pdf))
        report["pdf"] = {"path": str(pdf), "exists": False}
    else:
        data = pdf.read_bytes()
        valid_header = data.startswith(b"%PDF-")
        valid_eof = b"%%EOF" in data[-4096:]
        # Uncompressed page objects are countable in typical Office PDFs. Unknown is honest.
        count = len(re.findall(rb"/Type\s*/Page(?!s)\b", data))
        report["pdf"] = {"path": str(pdf), "exists": True, "bytes": len(data),
                         "valid_header": valid_header, "has_eof": valid_eof,
                         "detected_page_count": count or None}
        if not valid_header or not valid_eof:
            report["errors"].append("PDF signature/EOF check failed")
        if count == 0:
            report["warnings"].append("PDF pages not statically countable; use a provided PDF inspector")
        if expected is not None and count and count != expected:
            report["errors"].append(f"PDF pages {count} != expected {expected}")
    pages = []
    if not png_dir.is_dir():
        report["errors"].append("renderer PNG directory missing: " + str(png_dir))
    else:
        for file in sorted(png_dir.glob("*.png")):
            data = file.read_bytes()
            item = {"file": str(file), "bytes": len(data), "valid_png": False}
            if len(data) >= 24 and data.startswith(b"\x89PNG\r\n\x1a\n") and data[12:16] == b"IHDR":
                item["width"], item["height"] = struct.unpack(">II", data[16:24])
                item["valid_png"] = item["width"] > 0 and item["height"] > 0
            if not item["valid_png"]:
                report["errors"].append("invalid/empty PNG: " + str(file))
            pages.append(item)
        if not pages:
            report["errors"].append("no per-slide PNG files found")
        if expected is not None and len(pages) != expected:
            report["errors"].append(f"PNG pages {len(pages)} != expected {expected}")
    report["png_pages"] = pages
    report["next_required_step"] = "Visually inspect every renderer-produced page for clipping, font substitution, missing images and consistency; record actual findings separately."
    return report


def save(data, output):
    if output:
        Path(output).parent.mkdir(parents=True, exist_ok=True)
        Path(output).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"errors": len(data.get("errors", [])),
                      "warnings": len(data.get("warnings", [])),
                      "output": str(output) if output else None}, ensure_ascii=False))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    a = sub.add_parser("audit", help="Audit PPTX ZIP/XML, text risks, notes, template and images")
    a.add_argument("pptx", type=Path)
    a.add_argument("--expected-slides", type=int)
    a.add_argument("--baseline", type=Path, help="Starting/template deck for source-preservation diff")
    a.add_argument("--output", type=Path, required=True)
    d = sub.add_parser("diff", help="Compare a starting deck with an edited deck")
    d.add_argument("before", type=Path)
    d.add_argument("after", type=Path)
    d.add_argument("--output", type=Path, required=True)
    r = sub.add_parser("render-check", help="Validate actual external renderer PDF and per-page PNGs")
    r.add_argument("--pdf", type=Path, required=True)
    r.add_argument("--png-dir", type=Path, required=True)
    r.add_argument("--expected-slides", type=int)
    r.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "audit":
        result = audit(args.pptx, args.expected_slides, args.baseline)
    elif args.command == "diff":
        result = diff(args.before, args.after)
        result["errors"] = [result["error"]] if "error" in result else []
        result["warnings"] = []
    else:
        result = render_check(args.pdf, args.png_dir, args.expected_slides)
    save(result, args.output)
    return 2 if result.get("errors") else 0


if __name__ == "__main__":
    sys.exit(main())
