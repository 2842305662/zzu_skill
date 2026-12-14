#!/usr/bin/env python3
"""Synthetic tests; all ZIP/PPTX bytes are temporary and deleted by unittest."""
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

ROOT = Path(__file__).resolve().parents[1]

def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

pptx_audit = load("pptx_audit")
result_guard = load("result_guard")


def png(width=2, height=1):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    raw = b"".join(b"\x00" + b"\x80\x80\x80\xff" * width for _ in range(height))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


PRESENTATION = '''<p:presentation xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst><p:sldIdLst><p:sldId id="256" r:id="rId2"/></p:sldIdLst><p:sldSz cx="12192000" cy="6858000"/></p:presentation>'''
MASTER = '''<p:sldMaster xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><p:cSld><p:spTree><p:nvGrpSpPr/><p:grpSpPr/></p:spTree></p:cSld><p:sldLayoutIdLst><p:sldLayoutId id="1" r:id="rId1"/></p:sldLayoutIdLst></p:sldMaster>'''
LAYOUT = '''<p:sldLayout xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><p:cSld><p:spTree><p:nvGrpSpPr/><p:grpSpPr/></p:spTree></p:cSld></p:sldLayout>'''
THEME = '''<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="Synthetic"><a:themeElements><a:clrScheme name="Synthetic"><a:dk1><a:srgbClr val="000000"/></a:dk1><a:lt1><a:srgbClr val="FFFFFF"/></a:lt1><a:dk2><a:srgbClr val="000000"/></a:dk2><a:lt2><a:srgbClr val="FFFFFF"/></a:lt2><a:accent1><a:srgbClr val="4472C4"/></a:accent1><a:accent2><a:srgbClr val="4472C4"/></a:accent2><a:accent3><a:srgbClr val="4472C4"/></a:accent3><a:accent4><a:srgbClr val="4472C4"/></a:accent4><a:accent5><a:srgbClr val="4472C4"/></a:accent5><a:accent6><a:srgbClr val="4472C4"/></a:accent6><a:hlink><a:srgbClr val="0000FF"/></a:hlink><a:folHlink><a:srgbClr val="800080"/></a:folHlink></a:clrScheme><a:fontScheme name="Synthetic"><a:majorFont><a:latin typeface="Arial"/><a:ea typeface=""/><a:cs typeface=""/></a:majorFont><a:minorFont><a:latin typeface="Arial"/><a:ea typeface=""/><a:cs typeface=""/></a:minorFont></a:fontScheme><a:fmtScheme name="Synthetic"/></a:themeElements></a:theme>'''
SLIDE = '''<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><p:cSld><p:spTree><p:nvGrpSpPr/><p:grpSpPr/><p:sp><p:nvSpPr><p:cNvPr id="2" name="Title"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr><a:xfrm><a:off x="500000" y="500000"/><a:ext cx="5000000" cy="700000"/></a:xfrm></p:spPr><p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:r><a:rPr lang="zh-CN" sz="2400"/><a:t>Synthetic title</a:t></a:r></a:p></p:txBody></p:sp><p:pic><p:nvPicPr><p:cNvPr id="3" name="Picture"/><p:cNvPicPr/><p:nvPr/></p:nvPicPr><p:blipFill><a:blip r:embed="rId2"/><a:stretch><a:fillRect/></a:stretch></p:blipFill><p:spPr><a:xfrm><a:off x="500000" y="1500000"/><a:ext cx="2000000" cy="1000000"/></a:xfrm></p:spPr></p:pic></p:spTree></p:cSld></p:sld>'''
NOTES = '''<p:notes xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><p:cSld><p:spTree><p:nvGrpSpPr/><p:grpSpPr/><p:sp><p:nvSpPr><p:cNvPr id="2" name="Notes"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr/><p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:r><a:t>Talk and transition</a:t></a:r></a:p></p:txBody></p:sp></p:spTree></p:cSld></p:notes>'''


def make_deck(path, slide_xml=SLIDE):
    rel_ns = 'xmlns="http://schemas.openxmlformats.org/package/2006/relationships"'
    parts = {
        "[Content_Types].xml": '''<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/><Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/><Override PartName="/ppt/slides/slide1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/></Types>''',
        "_rels/.rels": f'<Relationships {rel_ns}><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/></Relationships>',
        "ppt/presentation.xml": PRESENTATION,
        "ppt/_rels/presentation.xml.rels": f'<Relationships {rel_ns}><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide1.xml"/></Relationships>',
        "ppt/slideMasters/slideMaster1.xml": MASTER,
        "ppt/slideMasters/_rels/slideMaster1.xml.rels": f'<Relationships {rel_ns}><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/></Relationships>',
        "ppt/slideLayouts/slideLayout1.xml": LAYOUT,
        "ppt/slideLayouts/_rels/slideLayout1.xml.rels": f'<Relationships {rel_ns}><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/></Relationships>',
        "ppt/theme/theme1.xml": THEME,
        "ppt/slides/slide1.xml": slide_xml,
        "ppt/slides/_rels/slide1.xml.rels": f'<Relationships {rel_ns}><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/image1.png"/><Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide" Target="../notesSlides/notesSlide1.xml"/></Relationships>',
        "ppt/notesSlides/notesSlide1.xml": NOTES,
        "ppt/media/image1.png": png(),
    }
    with zipfile.ZipFile(path, "w") as zf:
        for name, data in parts.items():
            zf.writestr(name, data)


class AuditTests(unittest.TestCase):
    def test_audit_template_notes_image_and_diff(self):
        with tempfile.TemporaryDirectory() as tmp:
            before, after = Path(tmp) / "before.pptx", Path(tmp) / "after.pptx"
            make_deck(before)
            make_deck(after)
            report = pptx_audit.audit(after, expected=1, baseline=before)
            self.assertEqual(report["errors"], [])
            self.assertEqual(report["slide_count"], 1)
            self.assertEqual(report["notes_slide_count"], 1)
            self.assertTrue(report["template_relationships_complete"])
            self.assertEqual(report["slides"][0]["image_risks"], [])
            self.assertTrue(report["source_diff"]["unchanged_source_parts_preserved"])
            with_placeholder = SLIDE.replace(
                '<p:cNvPr id="2" name="Title"/><p:cNvSpPr/><p:nvPr/>',
                '<p:cNvPr id="2" name="Title"/><p:cNvSpPr/><p:nvPr><p:ph type="title"/></p:nvPr>')
            self.assertEqual(pptx_audit.placeholders(pptx_audit.ET.fromstring(with_placeholder))[0]["type"], "title")
            number_only_notes = NOTES.replace('<p:nvPr/>', '<p:nvPr><p:ph type="sldNum"/></p:nvPr>')
            self.assertEqual(pptx_audit.notes_body_text(pptx_audit.ET.fromstring(number_only_notes)), [])
            changed = SLIDE.replace("Synthetic title", "Edited title")
            make_deck(after, changed)
            difference = pptx_audit.diff(before, after)
            self.assertTrue(difference["unchanged_source_parts_preserved"])
            self.assertTrue(difference["changed_slide_positions"][0]["text_changed"])

    def test_overflow_aspect_and_missing_render_are_not_hidden(self):
        with tempfile.TemporaryDirectory() as tmp:
            deck = Path(tmp) / "risk.pptx"
            changed = SLIDE.replace("Synthetic title", "很长的合成标题" * 100).replace(
                'cx="2000000" cy="1000000"', 'cx="1000000" cy="1000000"')
            make_deck(deck, changed)
            report = pptx_audit.audit(deck, expected=1)
            self.assertTrue(report["slides"][0]["overflow_risks"])
            self.assertTrue(report["slides"][0]["image_risks"])
            render = pptx_audit.render_check(Path(tmp) / "missing.pdf", Path(tmp) / "missing", 1)
            self.assertTrue(render["errors"])
            self.assertFalse(render["rendering"]["visual_review_performed"])


class ContractTests(unittest.TestCase):
    def test_scaffold_preserves_original_contract_and_detects_mismatch(self):
        case = json.loads((ROOT / "examples" / "synthetic_case.json").read_text(encoding="utf-8"))
        result = result_guard.scaffold(case)
        self.assertEqual(result["case_id"], "SYNTHETIC-PPT-001")
        self.assertEqual(result["status"], "partial")
        for key in case["output_contract"]["properties"]:
            self.assertIn(key, result)
        result["deck"] = "deck.pptx"
        report = result_guard.check(case, result, [])
        self.assertTrue(report["valid"], report)
        result["case_id"] = "WRONG"
        self.assertFalse(result_guard.check(case, result, [])["valid"])

    def test_plain_contract_fields_are_not_dropped(self):
        case = {"case_id": "X", "output_contract": {"case_id": "id", "status": "state", "custom_nested": {"required_value": "source"}}}
        result = result_guard.scaffold(case)
        self.assertIn("custom_nested", result)
        self.assertIn("required_value", result["custom_nested"])

    def test_strict_contract_never_requires_or_adds_generic_fields(self):
        case = {"case_id": "STRICT", "output_contract": {"type": "object", "additionalProperties": False,
            "required": ["case_id", "deck", "evidence_map", "changes", "uncertainties", "status"],
            "properties": {"case_id": {"type": "string"}, "deck": {"type": "string"},
                           "evidence_map": {"type": "string"}, "changes": {"type": "string"},
                           "uncertainties": {"type": "array", "items": {"type": "string"}},
                           "status": {"type": "string", "enum": ["partial", "completed"]}}}}
        result = result_guard.scaffold(case)
        self.assertEqual(set(result), set(case["output_contract"]["properties"]))
        result.update(deck="deck.pptx", evidence_map="evidence_map.json", changes="changes.json",
                      uncertainties=[], status="completed")
        self.assertTrue(result_guard.check(case, result, [])["valid"])
        result["sources"] = []
        self.assertFalse(result_guard.check(case, result, [])["valid"])


if __name__ == "__main__":
    unittest.main()
