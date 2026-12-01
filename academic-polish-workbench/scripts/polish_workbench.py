#!/usr/bin/env python3
"""Academic-language polishing workbench: edit safely, prove nothing was broken.

This tool does NOT rewrite prose for the Agent (it never invents edited text).
It prepares a *verifiable polishing skeleton* and then *verifies* the Agent's
edits, so that "改得对 / 说得像 / 没改坏 / 讲得清" become checkable facts:

  PHASE polish (default):
    1. Robust input: manuscript text embedded in case.json or referenced
       .txt/.md/.tex/.pdf files; per-block stable anchors.
    2. Sentence-level slots: stable seg_id + source text + anchor + an EMPTY
       revised/change_type/reason slot for the Agent to fill.
    3. Protected tokens: numbers, units, citations, figure/table refs,
       equation refs, formula symbols that must survive verbatim.
    4. Strength fingerprint: hedges / boosters / negation / quantifiers /
       causal markers captured per sentence (the "限定强度" that must not
       silently shift during polishing).
    5. Term table: locked terminology across the whole manuscript (acronym
       definitions + capitalized repeated phrases + any Agent-supplied table),
       with drift candidates flagged.
    6. Register candidates: colloquial / promotional / over-absolute / person
       markers flagged for review, never auto-changed.

  PHASE verify (--phase verify):
    Re-reads the Agent-filled result, checks every protected token survived,
    every strength class is conserved, each change has type+reason, and no
    locked term drifted. Emits a verification report with severity levels and
    an honest status. Exit code stays 0; the honest state lives in result.json.

Design contract: deterministic skeleton + verification only. Semantic edits are
the calling Agent's job. Anything missing/unclear is marked honestly, never
fabricated. output_contract fields from the case are always preserved.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

try:
    import pymupdf as fitz
except ImportError:
    try:
        import fitz  # type: ignore
    except ImportError:
        fitz = None

VERSION = "1.0.0"

# ---------------------------------------------------------------------------
# Sentence / block segmentation
# ---------------------------------------------------------------------------
# Latin sentence end needs trailing whitespace; CJK punctuation can split
# without it. Newlines are hard block boundaries.
SENT_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+|(?<=[。！？；;])")
SENT_END_RE = re.compile(r"[.!?。！？;；:：\s]$")

TEXT_FILE_HINTS = ("manuscript", "draft", "paper", "text", "input", "source",
                   "content", "稿件", "正文", "原稿")
TEXT_FIELD_KEYS = ("manuscript", "draft", "text", "content", "body", "original",
                   "original_text", "source_text", "manuscript_text", "稿件",
                   "正文", "原稿", "paragraphs", "sections")

# ---------------------------------------------------------------------------
# Protected tokens (must survive polishing / translation verbatim)
# ---------------------------------------------------------------------------
PROTECT_PATTERNS = {
    "number": re.compile(r"(?<![\w])\d+(?:[.,]\d+)*(?:\s*[×xX]\s*10\^?\d+)?(?:%|％)?(?![\w])"),
    "unit": re.compile(r"\b(?:kg|mg|µg|ug|g|mL|ml|L|nm|µm|um|mm|cm|m|s|min|h|K|°C|kPa|MPa|Pa|W|J|eV|mol|mM|µM|nM|wt%|vol%)\b", re.I),
    "citation": re.compile(r"(?:\[\s*\d+(?:\s*[,;]\s*\d+)*\s*\]|\(\s*[A-Z][A-Za-z\-]+\s+et\s+al\.?\s*,?\s*\d{4}\s*\)|\(\s*\d{4}\s*\))"),
    "figure_table": re.compile(r"\b(?:Fig(?:ure)?\.?|Table|Tab\.?|图|表)\s*\.?\s*\d+[a-z]?(?:\([a-z]\))?", re.I),
    "equation_ref": re.compile(r"\(\s*\d+\s*\)"),
    "formula": re.compile(r"(?:=|≡|≈|≤|≥|∑|∫|±|α|β|γ|δ|θ|λ|µ|μ|σ|π|→)"),
}

# ---------------------------------------------------------------------------
# Strength fingerprint: the "限定强度" that must not silently shift
# ---------------------------------------------------------------------------
# hedge = weakens / qualifies a claim; booster = strengthens it. If polishing
# removes a hedge or adds a booster, the conclusion was silently strengthened.
# NOTE: CJK has no word boundaries. English cues use \b, CJK cues are matched
# on their own so Chinese manuscripts get the exact same strength protection.
STRENGTH_LEX = {
    "hedge": re.compile(
        r"\b(may|might|could|can|suggest\w*|indicate\w*|appear\w*|seem\w*|"
        r"tend\w*|likely|possible|possibly|perhaps|relatively|somewhat|"
        r"partially|approximately|roughly|about|some|certain)\b"
        r"|(部分|可能|似乎|表明|提示|倾向于|大约|或许|相对|一定程[度]|某些)", re.I),
    "booster": re.compile(
        r"\b(clearly|definitely|undoubtedly|prove\w*|demonstrate\w*|"
        r"significantly|strongly|confirm\w*|certainly|must)\b"
        r"|(证明|证实|显著|明确|无疑|必然|一定|完全|肯定)", re.I),
    "negation": re.compile(
        r"\b(no|not|never|without|fail\w*|nor|neither)\b"
        r"|(不|未|无|没有|并非|无法)", re.I),
    "quantifier": re.compile(
        r"\b(all|every|none|only|most|few|many|several|both|neither)\b"
        r"|(所有|全部|仅|唯一|大多数|少数|每个|任何)", re.I),
    "causal": re.compile(
        r"\b(because|therefore|thus|hence|due\s+to|lead\w*\s+to|"
        r"result\w*\s+in|associated\s+with|correlat\w*)\b"
        r"|(因为|因此|从而|导致|由于|表明|相关)", re.I),
}

# Register / style candidates (flagged for review, never auto-applied).
REGISTER_LEX = {
    "colloquial": re.compile(r"(?:\b(?:gonna|kind\s+of|sort\s+of|a\s+lot\s+of|very\s+very|stuff|things)\b)|(我觉得|很明显|这个东西|挺)", re.I),
    "promotional": re.compile(r"(?:\b(?:revolutionary|groundbreaking|cutting-edge|state-of-the-art|world-leading|amazing)\b)|(革命性|突破性|世界领先|划时代)", re.I),
    "over_absolute": re.compile(r"(?:\b(?:always|never|definitely|proven|impossible|certainly)\b)|(绝对|永远|必然|完全|毫无疑问)", re.I),
    "person": re.compile(r"(?:\b(?:I\s+think|we\s+believe|in\s+my\s+opinion)\b)|(我认为|我们认为)", re.I),
}

ACRONYM_RE = re.compile(r"\b([A-Z]{2,10})\s*[（(]\s*([^)）]{2,80})\s*[)）]")
ACRONYM_REV_RE = re.compile(
    r"([A-Za-z][A-Za-z0-9\- ]{1,78}|[\u4e00-\u9fff][\u4e00-\u9fff0-9]{1,38})"
    r"\s*[（(]\s*([A-Z]{2,10})\s*[)）]"
)
CAP_PHRASE_RE = re.compile(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,4})\b")
STOP_CAPS = {"The", "This", "We", "In", "For", "However", "Then", "Our",
             "These", "Those", "A", "An", "It", "As", "At", "By", "On", "Of",
             "To", "And", "But", "Result", "Results", "Method", "Methods",
             "Figure", "Table", "Conclusion", "Abstract", "Introduction"}


# ---------------------------------------------------------------------------
# JSON / file helpers
# ---------------------------------------------------------------------------
def load_json(path: str | Path | None) -> dict[str, Any]:
    if not path:
        return {}
    p = Path(path)
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        return {}
    if isinstance(data, dict):
        return data
    if isinstance(data, list):
        return {"_list": data}
    return {}


def deep_strings(obj: Any) -> list[str]:
    out: list[str] = []
    if isinstance(obj, str):
        if obj.strip():
            out.append(obj)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if _is_meta_key(k):
                continue
            out.extend(deep_strings(v))
    elif isinstance(obj, list):
        for v in obj:
            out.extend(deep_strings(v))
    return out


def _is_meta_key(key: str) -> bool:
    k = key.lower()
    return any(m in k for m in ("case_id", "input_id", "path", "file", "id",
                                "doi", "url", "anchor", "page", "bbox", "version"))


def find_text_files(obj: Any) -> list[str]:
    found: list[str] = []

    def walk(x: Any) -> None:
        if isinstance(x, str):
            low = x.lower()
            if low.endswith((".txt", ".md", ".tex", ".pdf", ".json")) and any(
                h in low for h in TEXT_FILE_HINTS
            ):
                found.append(x)
        elif isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    walk(obj)
    return found


def read_text_file(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        try:
            return path.read_text(encoding="gb18030")
        except (OSError, UnicodeDecodeError):
            return ""
    except OSError:
        return ""


def read_pdf_text(path: Path) -> str:
    if fitz is None:
        return ""
    try:
        doc = fitz.open(str(path))
        parts = [page.get_text("text") for page in doc]
        doc.close()
        return "\n".join(parts)
    except Exception:
        return ""


def collect_blocks(case: dict[str, Any], task_path: str | None) -> tuple[list[dict[str, Any]], list[str]]:
    """Return manuscript blocks [{block_id, source, anchor}] + warnings."""
    blocks: list[dict[str, Any]] = []
    warnings: list[str] = []
    used: set[str] = set()

    def add(text: str, anchor: str, split_lines: bool = False) -> None:
        text = (text or "").strip()
        if not text:
            return
        chunks = [ln.strip() for ln in text.splitlines()] if split_lines else [text]
        for j, chunk in enumerate(chunks):
            if not chunk or chunk in used:
                continue
            used.add(chunk)
            blocks.append({
                "block_id": f"B{len(blocks) + 1:03d}",
                "source": chunk,
                "anchor": f"{anchor}#L{j + 1}" if split_lines else anchor,
            })

    # 1) Direct text fields in case.json (manuscript, paragraphs, sections...).
    for key in TEXT_FIELD_KEYS:
        if key not in case:
            continue
        val = case[key]
        if isinstance(val, str):
            # A pasted multi-line manuscript is one field but many paragraphs:
            # split so each paragraph gets its own editable slot.
            add(val, f"case.json:{key}", split_lines=("\n" in val))
        elif isinstance(val, list):
            for i, item in enumerate(val):
                if isinstance(item, str):
                    add(item, f"case.json:{key}[{i}]")
                elif isinstance(item, dict):
                    txt = item.get("text") or item.get("content") or item.get("source")
                    if isinstance(txt, str):
                        add(txt, f"case.json:{key}[{i}].text")
        elif isinstance(val, dict):
            txt = val.get("text") or val.get("content")
            if isinstance(txt, str):
                add(txt, f"case.json:{key}.text", split_lines=("\n" in txt))

    # 2) Referenced text/PDF files.
    case_dir = Path(case.get("_case_dir")) if case.get("_case_dir") else None
    for ref in find_text_files(case):
        cand = Path(ref)
        if not cand.is_absolute() and case_dir:
            cand = case_dir / cand
        if not cand.exists() and task_path and Path(task_path).exists():
            cand2 = Path(task_path).parent / ref
            if cand2.exists():
                cand = cand2
        if not cand.exists():
            warnings.append(f"referenced_file_not_found:{ref}")
            continue
        if cand.suffix.lower() == ".pdf":
            txt = read_pdf_text(cand)
            if not txt:
                warnings.append(f"pdf_text_unavailable:{cand.name}")
            add(txt, f"file:{cand.name}")
        elif cand.suffix.lower() == ".json":
            data = load_json(cand)
            for s in deep_strings(data):
                add(s, f"file:{cand.name}")
        else:
            add(read_text_file(cand), f"file:{cand.name}")

    # 3) Task.md itself may carry a pasted manuscript under a marker.
    if task_path and Path(task_path).exists() and not blocks:
        txt = read_text_file(Path(task_path))
        m = re.search(r"(?:稿件|原文|manuscript|draft)\s*[:：]\s*\n([\s\S]{40,})", txt, re.I)
        if m:
            add(m.group(1), "task.md:pasted")

    if not blocks:
        warnings.append("no_manuscript_text_found")
    return blocks, warnings


# ---------------------------------------------------------------------------
# Deterministic analyzers
# ---------------------------------------------------------------------------
def protected_tokens(text: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for kind, pat in PROTECT_PATTERNS.items():
        for m in pat.finditer(text):
            val = m.group(0).strip()
            norm = re.sub(r"\s+", "", val).lower()
            key = (kind, norm)
            if key in seen:
                continue
            seen.add(key)
            out.append({"kind": kind, "text": val, "norm": norm,
                        "start": m.start(), "end": m.end()})
    out.sort(key=lambda p: p["start"])
    return out


def strength_fingerprint(text: str) -> dict[str, list[str]]:
    fp: dict[str, list[str]] = {}
    for cls, pat in STRENGTH_LEX.items():
        hits = sorted({m.group(0).lower() for m in pat.finditer(text)})
        if hits:
            fp[cls] = hits
    return fp


def register_candidates(text: str) -> list[str]:
    flags: list[str] = []
    for cls, pat in REGISTER_LEX.items():
        hits = sorted({m.group(0) for m in pat.finditer(text)})
        if hits:
            flags.append(f"{cls}:{','.join(hits[:3])}")
    return flags


def build_glossary(case: dict[str, Any], blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Merge Agent-supplied term table with conservative auto-candidates."""
    glossary: list[dict[str, Any]] = []
    seen: set[str] = set()
    supplied = case.get("glossary") or case.get("term_table") or case.get("terms") or []
    if isinstance(supplied, dict):
        supplied = [{"term": k, "translation": v if isinstance(v, str) else ""}
                    for k, v in supplied.items()]
    if isinstance(supplied, list):
        for item in supplied:
            if isinstance(item, str):
                term, trans = item, ""
            elif isinstance(item, dict):
                term = item.get("term") or item.get("source") or item.get("en") or ""
                trans = item.get("translation") or item.get("target") or item.get("zh") or ""
            else:
                continue
            term = str(term).strip()
            if not term or term.lower() in seen:
                continue
            seen.add(term.lower())
            glossary.append({"term": term, "translation": str(trans),
                             "locked": bool(trans), "source": "agent_supplied"})

    all_text = "\n".join(b["source"] for b in blocks)
    meanings: dict[str, str] = {}
    for m in ACRONYM_RE.finditer(all_text):
        abbr, full = m.group(1), m.group(2).strip()
        meanings[abbr] = full
        meanings[full] = abbr
    for m in ACRONYM_REV_RE.finditer(all_text):
        full, abbr = m.group(1).strip(), m.group(2)
        meanings[abbr] = full
        meanings[full] = abbr

    counts: Counter[str] = Counter()
    for m in CAP_PHRASE_RE.finditer(all_text):
        phrase = m.group(1)
        if phrase.split()[:1][0] not in STOP_CAPS:
            counts[phrase] += 1
    for term, cnt in counts.most_common(30):
        if cnt < 2 and term not in meanings:
            continue
        if term.lower() in seen:
            continue
        seen.add(term.lower())
        glossary.append({"term": term, "translation": "",
                         "meaning_hint": meanings.get(term, ""),
                         "locked": False, "source": "auto_candidate"})
    return glossary


def term_drift(glossary: list[dict[str, Any]], blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Flag terms appearing with inconsistent case / hyphen / plural forms.

    Catches the real drift cases: 'GNN' vs 'GNNs', 'graph neural network' vs
    'Graph Neural Network', 'state-of-the-art' vs 'state of the art'. Uses a
    stemmed pattern so singular/plural variants collapse to the same term.
    """
    drifts: list[dict[str, Any]] = []
    all_text = "\n".join(b["source"] for b in blocks)
    seen_terms: set[str] = set()
    for g in glossary:
        term = str(g.get("term", "")).strip()
        if not term or term.lower() in seen_terms:
            continue
        seen_terms.add(term.lower())
        # Build a tolerant stem: escape, allow optional 's/es' and hyphen/space
        # interchange, case-insensitive.
        stem = re.escape(term)
        stem = stem.replace(r"\-", r"[\-\s]")
        pat = re.compile(r"(?<![A-Za-z])" + stem + r"(?:es|s)?(?![A-Za-z])", re.I)
        forms: set[str] = set()
        for m in pat.finditer(all_text):
            forms.add(m.group(0))
        if len(forms) > 1:
            drifts.append({"term": term, "forms": sorted(forms),
                           "reason": "same term appears in multiple surface forms (case/hyphen/plural); "
                                     "lock one spelling across the manuscript"})
    return drifts


def split_sentences(text: str) -> list[dict[str, Any]]:
    sents: list[dict[str, Any]] = []
    cursor = 0
    for part in SENT_SPLIT.split(text):
        s = part.strip()
        if not s:
            continue
        idx = text.find(s, cursor)
        if idx < 0:
            idx = cursor
        end = idx + len(s)
        sents.append({"text": s, "start": idx, "end": end})
        cursor = end
    return sents or [{"text": text.strip(), "start": 0, "end": len(text)}]


def build_skeleton(blocks: list[dict[str, Any]], glossary: list[dict[str, Any]],
                   case: dict[str, Any]) -> list[dict[str, Any]]:
    term_names = [g["term"] for g in glossary]
    segments: list[dict[str, Any]] = []
    n = 0
    for b in blocks:
        role = "body"
        head = b["source"].splitlines()[0].strip() if b["source"] else ""
        if re.match(r"^\s*(references?|bibliography|参考文献)\s*$", head, re.I):
            role = "reference"
        for s in split_sentences(b["source"]):
            if role == "reference" and len(s["text"]) < 25:
                continue
            n += 1
            text = s["text"]
            hits = sorted({t for t in term_names
                           if re.search(r"(?<![A-Za-z])" + re.escape(t) + r"(?![A-Za-z])", text, re.I)},
                          key=len, reverse=True)
            prot = protected_tokens(text)
            fp = strength_fingerprint(text)
            reg = register_candidates(text)
            self_check: list[str] = []
            kinds = {p["kind"] for p in prot}
            if "number" in kinds or "unit" in kinds:
                self_check.append("核对数字与单位逐字保留")
            if "citation" in kinds:
                self_check.append("核对引用编号/作者年不变")
            if {"figure_table", "equation_ref", "formula"} & kinds:
                self_check.append("核对图表号/公式编号/符号不变")
            if any(k in fp for k in ("hedge", "booster", "negation", "quantifier", "causal")):
                self_check.append("核对限定强度(hedge/booster/否定/量词/因果)不被加强或削弱")
            if reg:
                self_check.append("核对语域候选(口语/宣传/绝对化/人称)")
            segments.append({
                "seg_id": f"S{n:03d}",
                "block_id": b["block_id"],
                "source_anchor": {"block_id": b["block_id"], "anchor": b["anchor"],
                                  "char_start": s["start"], "char_end": s["end"]},
                "role": role,
                "source": text,
                "revised": "",            # Agent fills; never pre-filled.
                "change_type": "",        # Agent fills: grammar/term/register/minimal/...
                "reason": "",             # Agent fills; required by "讲得清".
                "term_hits": hits,
                "protected_tokens": prot,
                "strength_fingerprint": fp,
                "register_candidates": reg,
                "self_check": self_check,
            })
    return segments


# ---------------------------------------------------------------------------
# Verification phase — the core "没改坏" guarantee
# ---------------------------------------------------------------------------
def _norm_count(tokens: list[dict[str, Any]]) -> Counter[tuple[str, str]]:
    return Counter((p["kind"], p["norm"]) for p in tokens)


def verify_segments(segments: list[dict[str, Any]], glossary: list[dict[str, Any]],
                    blocks: list[dict[str, Any]]) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    checked = 0
    filled = 0
    for seg in segments:
        checked += 1
        src, rev = seg.get("source", ""), str(seg.get("revised", "") or "")
        if not rev.strip():
            issues.append({"severity": "warning", "seg_id": seg["seg_id"],
                           "type": "not_revised",
                           "detail": "no revised text; source kept as-is"})
            continue
        filled += 1
        # Hard check: protected tokens must survive verbatim.
        src_p = _norm_count(seg.get("protected_tokens", []))
        rev_p = _norm_count(protected_tokens(rev))
        for key, n in src_p.items():
            if rev_p.get(key, 0) < n:
                issues.append({"severity": "error", "seg_id": seg["seg_id"],
                               "type": "protected_token_lost",
                               "detail": f"{key[0]}={key[1]} expected {n} found {rev_p.get(key, 0)}"})
        # Soft check: strength fingerprint conservation.
        src_fp = seg.get("strength_fingerprint", {})
        rev_fp = strength_fingerprint(rev)
        for cls in ("hedge", "booster", "negation", "quantifier", "causal"):
            a = Counter(src_fp.get(cls, []))
            b = Counter(rev_fp.get(cls, []))
            if a != b:
                issues.append({"severity": "review", "seg_id": seg["seg_id"],
                               "type": "strength_shift", "class": cls,
                               "before": dict(a), "after": dict(b),
                               "detail": (
                                   "限定强度发生变化：核对是否无意加强了结论"
                                   if cls == "hedge" or cls == "booster"
                                   else "核对" + cls + "范围是否改变")})
        # Traceability: every edit needs a type and reason.
        if not str(seg.get("change_type", "")).strip():
            issues.append({"severity": "warning", "seg_id": seg["seg_id"],
                           "type": "missing_change_type"})
        if not str(seg.get("reason", "")).strip():
            issues.append({"severity": "warning", "seg_id": seg["seg_id"],
                           "type": "missing_reason"})
    drifts = term_drift(glossary, blocks)
    for d in drifts:
        issues.append({"severity": "review", "type": "term_drift", **d})
    errors = sum(1 for i in issues if i["severity"] == "error")
    reviews = sum(1 for i in issues if i["severity"] == "review")
    warnings = sum(1 for i in issues if i["severity"] == "warning")
    if filled == 0:
        status = "awaiting_edits"
    elif errors:
        status = "needs_revision"
    elif reviews:
        status = "verified_with_review"
    else:
        status = "verified"
    return {"status": status, "segments_checked": checked, "segments_filled": filled,
            "errors": errors, "reviews": reviews, "warnings": warnings,
            "issues": issues,
            "summary": (f"{filled}/{checked} segments revised; {errors} hard errors, "
                        f"{reviews} review items, {warnings} warnings.")}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", default="/input/case.json")
    ap.add_argument("--task", default="/input/task.md")
    ap.add_argument("--case-id")
    ap.add_argument("--out", default="/app/output/result.json")
    ap.add_argument("--phase", choices=("polish", "verify"), default="polish")
    args = ap.parse_args()

    case = load_json(args.case)
    if args.case and Path(args.case).parent.exists():
        case["_case_dir"] = str(Path(args.case).parent)
    case_id = args.case_id or case.get("case_id") or case.get("id") or "unknown"
    contract = case.get("output_contract")

    if args.phase == "verify":
        existing = load_json(args.out)
        segments = existing.get("result", {}).get("segments", []) if isinstance(
            existing.get("result"), dict) else []
        glossary = existing.get("result", {}).get("glossary", []) if isinstance(
            existing.get("result"), dict) else []
        blocks = existing.get("result", {}).get("manuscript_blocks", []) if isinstance(
            existing.get("result"), dict) else []
        if not segments:
            # Allow verifying a standalone edited file with --case carrying result.
            segments = case.get("segments", [])
            glossary = case.get("glossary", [])
            blocks = case.get("manuscript_blocks", [])
        report = verify_segments(segments, glossary, blocks)
        result: dict[str, Any] = {
            "case_id": case_id,
            "input_id": case.get("input_id") or case_id,
            "status": report["status"],
            "engine": {"name": "academic-polish-workbench", "version": VERSION,
                       "phase": "verify"},
            "result": {"verification": report, "segments": segments,
                       "glossary": glossary, "manuscript_blocks": blocks,
                       "polished_text": "\n\n".join(
                           str(s.get("revised") or s.get("source", ""))
                           for s in segments)},
            "evidence": [{"seg_id": s.get("seg_id"),
                          "anchor": s.get("source_anchor", {})} for s in segments],
            "uncertainty": [(i.get("detail") or i.get("reason")
                             or i.get("type", "issue"))
                            for i in report["issues"]
                            if i["severity"] in ("warning", "review")],
            "changes": ["verify: protected-token conservation checked",
                        "verify: strength fingerprint conservation checked",
                        "verify: change traceability checked"],
            "note": "Honest verification. Hard errors must be fixed before delivery; "
                    "review items need a human/Agent decision. Never fabricate edits.",
        }
    else:
        blocks, warnings = collect_blocks(case, args.task)
        glossary = build_glossary(case, blocks)
        segments = build_skeleton(blocks, glossary, case)
        drifts = term_drift(glossary, blocks)
        has_no_text = not blocks
        status = "partial" if has_no_text else "ready_for_polish"
        result = {
            "case_id": case_id,
            "input_id": case.get("input_id") or case_id,
            "status": status,
            "engine": {"name": "academic-polish-workbench", "version": VERSION,
                       "phase": "polish"},
            "result": {
                "manuscript_blocks": blocks,
                "segments": segments,
                "glossary": glossary,
                "term_drift": drifts,
                "output_contract_fields": (
                    sorted(contract.keys()) if isinstance(contract, dict) else []),
            },
            "evidence": [{"block_id": b["block_id"], "anchor": b["anchor"]}
                         for b in blocks],
            "uncertainty": warnings + (
                ["no_manuscript_text_found: cannot polish; check input"] if has_no_text else []),
            "changes": [
                "segmentation: stable sentence-level slots with source anchors",
                "protection: numbers/units/citations/figure-tables/formula marked verbatim",
                "strength: hedge/booster/negation/quantifier/causal fingerprint captured",
                "glossary: locked terminology + surface-form drift candidates",
                "register: colloquial/promotional/absolute/person candidates flagged",
            ],
            "note": "This is a POLISHING SKELETON. Agent must fill revised/change_type/reason "
                    "for each segment, then run --phase verify. Empty revised fields are "
                    "NOT finished work. Never fabricate edits or scientific facts.",
        }

    if isinstance(contract, dict):
        result.update(contract)  # Preserve every original output_contract field.

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "phase": args.phase, "status": result["status"],
        "segments": len(result.get("result", {}).get("segments", [])),
        "case_id": case_id, "out": str(out),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
