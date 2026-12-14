#!/usr/bin/env python3
"""Real python-pptx end-to-end tests; temporary binaries are auto-deleted."""
import copy
import importlib.util
import json
import struct
import sys
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

studio = load("pptx_studio")
audit = load("pptx_audit")
try:
    import pptx
    from pptx import Presentation
    from pptx.util import Inches
except ImportError:
    pptx = None


def png(width=400, height=200):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    raw = b"".join(b"\x00" + b"\x40\x80\xc0\xff" * width for _ in range(height))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def evidence(number):
    return [{"fact_id": f"F{number}", "source_file": "synthetic_source.txt",
             "locator": f"Section S{number}, sentence 1", "supports": "synthetic claim"}]


def slide_spec(number, with_image=False, fit="contain"):
    spec = {
        "slide_id": f"S{number:02d}", "title": f"Claim {number}",
        "narrative_role": "evidence", "claim": f"Synthetic claim {number}",
        "layout_name": "Title and Content", "on_slide_text": f"Evidence line {number}",
        "footer": "Synthetic source / S1", "footer_placeholder": {"idx": 30},
        "speaker_notes": f"Point to the condition, then transition to page {number + 1}.",
        "time_seconds": 30, "evidence": evidence(number), "uncertainties": [],
    }
    if with_image:
        spec["images"] = [{"path": "wide.png", "fit": fit, "box_inches": [1, 2.2, 5, 3]}]
        spec["visual"] = {"actual_figure": "Synthetic Fig. 1", "caption_conditions": "C"}
    return spec


@unittest.skipIf(pptx is None, "python-pptx==1.0.2 required for studio integration tests")
class StudioEndToEndTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "wide.png").write_bytes(png())
        self.template = self.root / "template.pptx"
        prs = Presentation()
        # Two initial slides prove build removes template slides, not master/theme.
        for _ in range(2):
            slide = prs.slides.add_slide(prs.slide_layouts[1])
            slide.shapes.title.text = "Template slide"
        layout = prs.slide_layouts[1]
        # Add a real latent footer placeholder to the real layout XML.
        from pptx.oxml.xmlchemy import OxmlElement
        source = copy.deepcopy(layout.placeholders[1].element)
        c_nv_pr = source.nvSpPr.cNvPr
        c_nv_pr.set("id", "99")
        c_nv_pr.set("name", "Synthetic Footer")
        ph = source.nvSpPr.nvPr.ph
        ph.set("type", "ftr")
        ph.set("idx", "30")
        layout.shapes._spTree.insert_element_before(source, "p:extLst")
        prs.save(self.template)

    def tearDown(self):
        self.temp.cleanup()

    def plan(self, count=2, fit="contain"):
        return {"case_id": "SYNTHETIC-E2E", "expected_slide_count": count,
                "duration_seconds": count * 30,
                "slides": [slide_spec(i + 1, with_image=True, fit=fit) for i in range(count)]}

    def write_plan(self, value, name="plan.json"):
        path = self.root / name
        path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
        return path

    def test_inspect_real_template_master_layout_placeholders(self):
        report = studio.inspect_deck(self.template)
        self.assertEqual(report["slide_count"], 2)
        self.assertTrue(report["masters"])
        self.assertTrue(report["layouts"])
        footer = [p for layout in report["layouts"] for p in layout["placeholders"] if p and p["idx"] == "30"]
        self.assertTrue(footer)
        self.assertTrue(report["template_part_hashes"])
        self.assertFalse(report["rendering_performed"])

    def test_build_writes_native_text_notes_footer_and_preserves_template(self):
        out = self.root / "built.pptx"
        result = studio.build_deck(self.template, self.write_plan(self.plan()), out)
        self.assertEqual(result["slide_count"], 2)
        self.assertTrue(result["preservation"]["passed"])
        prs = Presentation(out)
        self.assertEqual(len(prs.slides), 2)
        self.assertEqual(prs.slides[0].shapes.title.text, "Claim 1")
        body = [s for s in prs.slides[0].placeholders if s.placeholder_format.idx == 1][0]
        self.assertEqual(body.text, "Evidence line 1")
        footer = [s for s in prs.slides[0].placeholders if s.placeholder_format.idx == 30][0]
        self.assertEqual(footer.text, "Synthetic source / S1")
        self.assertIn("transition", studio.notes_text(prs.slides[0]))
        report = audit.audit(out, expected=2)
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["notes_slide_count"], 2)
        self.assertFalse(any(s["image_risks"] for s in report["slides"]))
        evidence_map = json.loads((self.root / "evidence_map.json").read_text(encoding="utf-8"))
        self.assertEqual(evidence_map["slides"][1]["fact_ids"], ["F2"])

    def test_contain_and_cover_keep_native_picture_and_ratio(self):
        for fit in ("contain", "cover"):
            out = self.root / f"{fit}.pptx"
            studio.build_deck(self.template, self.write_plan(self.plan(1, fit), f"{fit}.json"), out)
            picture = [s for s in Presentation(out).slides[0].shapes if str(s.shape_type).startswith("PICTURE")][0]
            if fit == "contain":
                self.assertAlmostEqual(picture.width / picture.height, 2.0, places=2)
                self.assertEqual(picture.crop_left, 0)
            else:
                self.assertGreater(picture.crop_left + picture.crop_top + picture.crop_right + picture.crop_bottom, 0)
                self.assertAlmostEqual(picture.width / picture.height, 5 / 3, places=2)

    def test_evidence_page_duration_and_notes_fail_before_output(self):
        bad_values = []
        missing = self.plan(1)
        missing["slides"][0]["evidence"] = []
        bad_values.append(missing)
        pages = self.plan(1)
        pages["expected_slide_count"] = 2
        bad_values.append(pages)
        duration = self.plan(1)
        duration["duration_seconds"] = 31
        bad_values.append(duration)
        repeated = self.plan(1)
        repeated["slides"][0]["speaker_notes"] = repeated["slides"][0]["title"]
        bad_values.append(repeated)
        for i, value in enumerate(bad_values):
            out = self.root / f"must-not-exist-{i}.pptx"
            with self.assertRaises(studio.StudioError):
                studio.build_deck(self.template, self.write_plan(value, f"bad-{i}.json"), out)
            self.assertFalse(out.exists())

    def test_edit_target_notes_and_untouched_raw_slide_xml(self):
        built = self.root / "source.pptx"
        studio.build_deck(self.template, self.write_plan(self.plan()), built)
        before_slide2 = audit.original_slide_parts if False else None  # no private test fixture dependency
        with __import__("zipfile").ZipFile(built) as zf:
            parts, _, _ = audit.ordered_slides(zf)
            raw_untouched = zf.read(parts[1])
        operations = {"operations": [
            {"op_id": "E1", "op": "set_text", "slide": 1, "target": {"idx": 0},
             "text": "Edited claim", "reason": "synthetic instruction", "fact_ids": ["F1"]},
            {"op_id": "E2", "op": "set_notes", "slide": 1,
             "notes": "Emphasize scope and answer the expected reviewer question."},
        ]}
        op_path = self.write_plan(operations, "operations.json")
        edited = self.root / "edited.pptx"
        result = studio.edit_deck(built, op_path, edited)
        self.assertTrue(result["preservation"]["passed"])
        prs = Presentation(edited)
        self.assertEqual(prs.slides[0].shapes.title.text, "Edited claim")
        self.assertIn("reviewer", studio.notes_text(prs.slides[0]))
        self.assertEqual(prs.slides[1].shapes.title.text, "Claim 2")
        with __import__("zipfile").ZipFile(edited) as zf:
            self.assertEqual(zf.read(parts[1]), raw_untouched)
        changes = json.loads((self.root / "changes.json").read_text(encoding="utf-8"))
        self.assertEqual(changes["operations"][0]["before"], "Claim 1")
        self.assertEqual(changes["operations"][0]["after"], "Edited claim")

    def test_replace_image_and_unknown_target_fail(self):
        built = self.root / "replace-source.pptx"
        studio.build_deck(self.template, self.write_plan(self.plan(1)), built)
        (self.root / "tall.png").write_bytes(png(200, 400))
        op_path = self.write_plan({"operations": [{"op": "replace_image", "slide": 1,
            "target": {"name": "Picture 4"}, "path": "tall.png", "fit": "contain"}]}, "replace.json")
        # Discover the actual native picture name instead of relying on a fixed ID.
        picture = [s for s in Presentation(built).slides[0].shapes if str(s.shape_type).startswith("PICTURE")][0]
        document = json.loads(op_path.read_text(encoding="utf-8"))
        document["operations"][0]["target"] = {"shape_id": picture.shape_id}
        op_path.write_text(json.dumps(document), encoding="utf-8")
        edited = self.root / "replaced.pptx"
        studio.edit_deck(built, op_path, edited)
        picture = [s for s in Presentation(edited).slides[0].shapes if str(s.shape_type).startswith("PICTURE")][0]
        self.assertAlmostEqual(picture.width / picture.height, 0.5, places=2)
        bad = self.write_plan({"operations": [{"op": "set_text", "slide": 1,
            "target": {"name": "DOES NOT EXIST"}, "text": "x"}]}, "unknown.json")
        with self.assertRaises(studio.StudioError):
            studio.edit_deck(built, bad, self.root / "unknown.pptx")
        self.assertFalse((self.root / "unknown.pptx").exists())
        disallowed = self.write_plan({"operations": [{"op": "delete_slide", "slide": 1}]}, "disallowed.json")
        with self.assertRaises(studio.StudioError):
            studio.edit_deck(built, disallowed, self.root / "disallowed.pptx")

    def test_edit_idempotence_and_hash_checked_rollback(self):
        built = self.root / "rollback-source.pptx"
        studio.build_deck(self.template, self.write_plan(self.plan(1)), built)
        operations = self.write_plan({"operations": [{"op": "set_text", "slide": 1,
            "target": {"idx": 0}, "text": "Stable edited title"}]}, "stable.json")
        first, second = self.root / "first.pptx", self.root / "second.pptx"
        studio.edit_deck(built, operations, first)
        studio.edit_deck(first, operations, second)
        self.assertEqual(Presentation(first).slides[0].shapes.title.text,
                         Presentation(second).slides[0].shapes.title.text)
        changes = json.loads((self.root / "changes.json").read_text(encoding="utf-8"))
        self.assertFalse(changes["operations"][0]["changed"])
        # Build and both edit generations were recorded without version collisions.
        versions = self.root / "versions.json"
        version_doc = json.loads(versions.read_text(encoding="utf-8"))
        self.assertEqual([v["version"] for v in version_doc["versions"]], ["v01", "v02", "v03"])
        for version_record in version_doc["versions"]:
            snapshot = json.loads(Path(version_record["changes"]).read_text(encoding="utf-8"))
            self.assertEqual(snapshot["version"], version_record["version"])
        restored = self.root / "restored.pptx"
        result = studio.rollback_version(versions, "v03", restored)
        self.assertEqual(result["restored_version"], "v03")
        self.assertEqual(Presentation(restored).slides[0].shapes.title.text, "Stable edited title")
        record = version_doc["versions"][-1]
        Path(record["file"]).write_bytes(b"corrupt")
        with self.assertRaises(studio.StudioError):
            studio.rollback_version(versions, "v03", self.root / "corrupt-restore.pptx")

    def test_office_xml_declarations_do_not_change_24_template_parts(self):
        # Ten layouts + one master/two themes and 11 master/layout rels make 24 parts.
        prs = Presentation(self.template)
        unused = prs.slide_layouts[-1]
        master = unused.slide_master
        layout_id = next(node for node in master.element.sldLayoutIdLst
                         if master.part.related_part(node.rId) is unused.part)
        master.part.drop_rel(layout_id.rId)
        master.element.sldLayoutIdLst.remove(layout_id)
        prs.save(self.template)
        office_declaration = b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n'
        with zipfile.ZipFile(self.template) as source:
            infos = source.infolist()
            payloads = {info.filename: source.read(info.filename) for info in infos}
        payloads["ppt/theme/theme2.xml"] = payloads["ppt/theme/theme1.xml"]
        for name, data in payloads.items():
            if studio.TEMPLATE_RE.fullmatch(name):
                payloads[name] = office_declaration + __import__("re").sub(
                    br"^<\?xml[^>]*\?>\s*", b"", data, count=1)
        with zipfile.ZipFile(self.template, "w", zipfile.ZIP_DEFLATED) as target:
            for info in infos:
                target.writestr(info, payloads[info.filename])
            target.writestr("ppt/theme/theme2.xml", payloads["ppt/theme/theme2.xml"])
        original = audit.snapshot(self.template)["parts"]
        self.assertEqual(len(original), 24)
        out = self.root / "office-declarations.pptx"
        result = studio.build_deck(self.template, self.write_plan(self.plan(1), "office.json"), out)
        self.assertTrue(result["preservation"]["passed"], result["preservation"])
        self.assertEqual(result["preservation"]["template_part_changes"]["changed"], [])
        with zipfile.ZipFile(self.template) as before, zipfile.ZipFile(out) as after:
            for name in original:
                self.assertEqual(after.read(name), before.read(name), name)

    def test_build_removes_only_slide_exclusive_media_and_preserves_layout_media(self):
        (self.root / "tall.png").write_bytes(png(200, 400))
        prs = Presentation(self.template)
        slide = prs.slides[0]
        layout = prs.slide_layouts[1]
        slide.shapes.add_picture(str(self.root / "wide.png"), Inches(1), Inches(1))
        picture = slide.shapes.add_picture(str(self.root / "tall.png"), Inches(7), Inches(1))
        layout_picture = copy.deepcopy(picture.element)
        _, rid = layout.part.get_or_add_image_part(str(self.root / "tall.png"))
        layout_picture.blipFill.blip.embed = rid
        layout.shapes._spTree.insert_element_before(layout_picture, "p:extLst")
        picture.element.getparent().remove(picture.element)
        prs.save(self.template)
        with zipfile.ZipFile(self.template) as zf:
            slide_part = audit.ordered_slides(zf)[0][0]
            slide_media = next(r["ResolvedTarget"] for r in audit.relationships(zf, slide_part).values()
                               if r.get("ResolvedTarget", "").startswith("ppt/media/"))
            layout_part = str(layout.part.partname).lstrip("/")
            layout_media = next(r["ResolvedTarget"] for r in audit.relationships(zf, layout_part).values()
                                if r.get("ResolvedTarget", "").startswith("ppt/media/"))
            protected_bytes = zf.read(layout_media)
        self.assertNotEqual(slide_media, layout_media)
        plan = self.plan(1)
        plan["slides"][0].pop("images")
        out = self.root / "media-policy.pptx"
        result = studio.build_deck(self.template, self.write_plan(plan, "media.json"), out)
        preserve = result["preservation"]
        self.assertTrue(preserve["passed"], preserve)
        self.assertEqual(preserve["allowed_removed_media"], [slide_media])
        self.assertEqual(preserve["media_changes"]["removed"], [slide_media])
        with zipfile.ZipFile(out) as zf:
            self.assertNotIn(slide_media, zf.namelist())
            self.assertEqual(zf.read(layout_media), protected_bytes)

    def test_first_notes_edit_without_notes_master_keeps_complete_relationships(self):
        source = self.root / "without-notes-master.pptx"
        prs = Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = "Direct source"
        prs.save(source)
        with zipfile.ZipFile(source) as zf:
            infos = zf.infolist()
            payloads = {info.filename: zf.read(info.filename) for info in infos}
        pres_rels = ET.fromstring(payloads["ppt/_rels/presentation.xml.rels"])
        notes_rel = next((r for r in pres_rels if r.get("Type", "").endswith("/notesMaster")), None)
        removed = set()
        if notes_rel is not None:
            notes_part = audit.resolve("ppt/presentation.xml", notes_rel.get("Target"))
            pres_rels.remove(notes_rel)
            payloads["ppt/_rels/presentation.xml.rels"] = ET.tostring(pres_rels, encoding="utf-8", xml_declaration=True)
            content_types = ET.fromstring(payloads["[Content_Types].xml"])
            for node in list(content_types):
                if node.get("PartName") == "/" + notes_part:
                    content_types.remove(node)
            payloads["[Content_Types].xml"] = ET.tostring(content_types, encoding="utf-8", xml_declaration=True)
            removed = {notes_part, audit.rels_name(notes_part)}
        presentation = ET.fromstring(payloads["ppt/presentation.xml"])
        notes_list = presentation.find("p:notesMasterIdLst", audit.NS)
        if notes_list is not None:
            presentation.remove(notes_list)
        payloads["ppt/presentation.xml"] = ET.tostring(presentation, encoding="utf-8", xml_declaration=True)
        with zipfile.ZipFile(source, "w", zipfile.ZIP_DEFLATED) as zf:
            for info in infos:
                if info.filename not in removed:
                    zf.writestr(info, payloads[info.filename])
        operations = self.write_plan({"operations": [{"op": "set_notes", "slide": 1,
            "notes": "First direct notes edit creates the missing notes infrastructure."}]}, "first-notes.json")
        out = self.root / "first-notes.pptx"
        result = studio.edit_deck(source, operations, out)
        self.assertTrue(result["preservation"]["passed"], result["preservation"])
        self.assertIn("First direct notes", studio.notes_text(Presentation(out).slides[0]))
        with zipfile.ZipFile(out) as zf:
            names = set(zf.namelist())
            master_rels = [r for r in audit.relationships(zf, "ppt/presentation.xml").values()
                           if r.get("Type", "").endswith("/notesMaster")]
            self.assertEqual(len(master_rels), 1)
            self.assertIn(master_rels[0]["ResolvedTarget"], names)
            master_ids = audit.xml(zf, "ppt/presentation.xml").findall("p:notesMasterIdLst/p:notesMasterId", audit.NS)
            self.assertEqual(len(master_ids), 1)
            self.assertEqual(master_ids[0].get(audit.RID), master_rels[0]["Id"])
            slide_part = audit.ordered_slides(zf)[0][0]
            notes_rels = [r for r in audit.relationships(zf, slide_part).values()
                          if r.get("Type", "").endswith("/notesSlide")]
            self.assertEqual(len(notes_rels), 1)
            notes_part = notes_rels[0]["ResolvedTarget"]
            self.assertIn(notes_part, names)
            notes_master_rels = [r for r in audit.relationships(zf, notes_part).values()
                                 if r.get("Type", "").endswith("/notesMaster")]
            self.assertEqual(len(notes_master_rels), 1)
            self.assertEqual(notes_master_rels[0]["ResolvedTarget"], master_rels[0]["ResolvedTarget"])

    def test_cli_build_integrates_result_guard_without_claiming_success(self):
        case = json.loads((ROOT / "examples" / "synthetic_case.json").read_text(encoding="utf-8"))
        case["slide_count"] = 1
        case_path = self.write_plan(case, "case.json")
        result_path = self.root / "result.json"
        out = self.root / "cli.pptx"
        code = studio.main(["build", "--template", str(self.template),
                            "--plan", str(self.write_plan(self.plan(1), "cli-plan.json")),
                            "--output", str(out), "--case", str(case_path),
                            "--result", str(result_path)])
        self.assertEqual(code, 0)
        result = json.loads(result_path.read_text(encoding="utf-8"))
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["deck"], str(out))
        self.assertEqual(result["case_id"], "SYNTHETIC-PPT-001")
        self.assertEqual(len(result["evidence"]), 1)
        check = json.loads((self.root / "result_check.json").read_text(encoding="utf-8"))
        self.assertTrue(check["valid"], check)


if __name__ == "__main__":
    unittest.main()
