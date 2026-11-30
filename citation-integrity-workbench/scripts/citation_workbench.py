#!/usr/bin/env python3
"""Reference & citation integrity workbench.

Six deterministic actions on a real manuscript + real library:
  1. insertion positioning  - find claim sentences that need a source
  2. numbering update       - renumber after insert/delete/reorder
  3. deduplication          - merge duplicate records with explainable rules
  4. format conversion      - BibTeX/RIS/GB-T7714/JSON -> target style
  5. source verification    - DOI shape, metadata completeness, fabrication cues
  6. consistency check      - in-text <-> bibliography, claim <-> reference

The script performs only deterministic work. It never invents a citation,
a bibliography entry, a DOI, or a metadata value. LLM fills semantics.
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable

try:
    import pymupdf as fitz
except ImportError:
    try:
        import fitz  # type: ignore
    except ImportError:
        fitz = None

VERSION = "3.0.0"

# --------------------------------------------------------------------------
# Generic helpers
# --------------------------------------------------------------------------

def load_json(path: str | None) -> dict[str, Any]:
    if not path:
        return {}
    p = Path(path)
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def collect_strings(obj: Any) -> list[str]:
    out: list[str] = []
    if isinstance(obj, str):
        out.append(obj)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            out.append(str(k))
            out.extend(collect_strings(v))
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            out.extend(collect_strings(v))
    return out


_PATH_RE = re.compile(r"(?:\.?\.?/|[\w]\:[\\/])?[\w\-./\\ ]+\.(?:pdf|bib|ris|enw|txt|md|json|csv|docx)", re.I)


def discover_files(case: dict[str, Any], roots: Iterable[str]) -> list[dict[str, str]]:
    """Discover material files from case fields and input roots."""
    candidates: set[str] = set()
    for s in collect_strings(case):
        for m in _PATH_RE.finditer(s):
            candidates.add(m.group(0).strip())
    for root in roots:
        rp = Path(root)
        if rp.is_file():
            candidates.add(str(rp))
        elif rp.is_dir():
            for p in rp.rglob("*"):
                if p.is_file() and p.suffix.lower() in {
                    ".pdf", ".bib", ".ris", ".enw", ".txt", ".md", ".json", ".csv", ".docx"
                }:
                    candidates.add(str(p))
    files: list[dict[str, str]] = []
    for raw in sorted(candidates):
        p = Path(raw)
        if not p.exists() or not p.is_file():
            continue
        files.append({"path": str(p), "name": p.name, "ext": p.suffix.lower(), "size": str(p.stat().st_size)})
    return files


def read_text_file(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


# --------------------------------------------------------------------------
# PDF extraction (shared deterministic core)
# --------------------------------------------------------------------------

SENT_END_RE = re.compile(r"[.!?。！？;；:：]\s*$")
REF_HEAD_RE = re.compile(r"^\s*(references?|bibliography|参考文献)\s*$", re.I)


def extract_pdf_blocks(pdf_path: str) -> dict[str, Any]:
    if fitz is None:
        return {"fatal": "unable:PyMuPDF not installed"}
    doc = fitz.open(pdf_path)
    if doc.is_encrypted:
        doc.close()
        return {"fatal": "unable:encrypted PDF"}
    pages: list[list[dict[str, Any]]] = []
    sizes: list[float] = []
    for pno, page in enumerate(doc, start=1):
        w, h = page.rect.width, page.rect.height
        items: list[dict[str, Any]] = []
        for idx, blk in enumerate(page.get_text("dict").get("blocks", [])):
            if blk.get("type") != 0:
                continue
            lines = blk.get("lines", [])
            txt = "\n".join("".join(sp.get("text", "") for sp in ln.get("spans", [])) for ln in lines).strip()
            if not txt:
                continue
            spans = [sp for ln in lines for sp in ln.get("spans", [])]
            ss = [float(sp.get("size", 0)) for sp in spans if sp.get("size")]
            size = sorted(ss)[len(ss) // 2] if ss else 10.0
            sizes.append(size)
            items.append({
                "block_id": f"p{pno}-b{idx}", "text": txt, "page": pno,
                "bbox": [round(float(v), 2) for v in blk.get("bbox", [0, 0, 0, 0])],
                "font_size": round(size, 2), "_w": w, "_h": h,
            })
        pages.append(items)
    page_count = doc.page_count
    doc.close()
    if not sizes:
        return {"fatal": "no_text_layer", "page_count": page_count}
    body = sorted(sizes)[len(sizes) // 2]
    blocks: list[dict[str, Any]] = []
    for items in pages:
        if not items:
            continue
        h = items[0]["_h"]
        w = items[0]["_w"]
        # gutter detection
        intervals = sorted((b["bbox"][0], b["bbox"][2]) for b in items)
        gutter, best = w / 2, 0.0
        for i in range(len(intervals) - 1):
            left, right = intervals[i][1], intervals[i + 1][0]
            mid = (left + right) / 2
            if w * 0.30 <= mid <= w * 0.70 and right > left and right - left > best:
                best, gutter = right - left, mid
        kept: list[dict[str, Any]] = []
        spanning: list[dict[str, Any]] = []
        for b in items:
            box = b["bbox"]
            if (box[1] < h * 0.08 or box[3] > h * 0.92) and b["font_size"] <= body * 1.05 and len(items) > 3:
                continue
            if box[2] - box[0] > w * 0.6:
                spanning.append(b)
            else:
                kept.append(b)
        centers = [(b["bbox"][0] + b["bbox"][2]) / 2 for b in kept]
        left = [b for b, c in zip(kept, centers) if c < gutter]
        right = [b for b, c in zip(kept, centers) if c >= gutter]
        two_col = len(left) >= 2 and len(right) >= 2
        ordered = sorted(left, key=lambda b: (round(b["bbox"][1], 1), round(b["bbox"][0], 1))) + \
                  sorted(right, key=lambda b: (round(b["bbox"][1], 1), round(b["bbox"][0], 1))) if two_col else \
                  sorted(kept, key=lambda b: (round(b["bbox"][1], 1), round(b["bbox"][0], 1)))
        for b in spanning:
            pos = len(ordered)
            for i, ob in enumerate(ordered):
                if ob["bbox"][1] > b["bbox"][1]:
                    pos = i
                    break
            ordered.insert(pos, b)
        for b in ordered:
            blocks.append({k: v for k, v in b.items() if not k.startswith("_")})
    for i, b in enumerate(blocks, start=1):
        b["cite_id"] = f"p{b['page']:02d}-B{i:03d}"
    return {"fatal": "", "page_count": page_count, "blocks": blocks, "body_font_size": round(body, 2)}


# --------------------------------------------------------------------------
# Reference library parsing (BibTeX / RIS / JSON / GB-T7714 lines)
# --------------------------------------------------------------------------

DOI_RE = re.compile(r"\b10\.\d{4,9}/[^\s,;}\]]+", re.I)
YEAR_RE = re.compile(r"\b(19\d{2}|20\d{2}|21\d{2})\b")


def clean_latex(s: str) -> str:
    s = re.sub(r"\\[a-zA-Z]+\{([^{}]*)\}", r"\1", s)
    s = s.replace("{", "").replace("}", "")
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def norm_doi(s: str | None) -> str:
    if not s:
        return ""
    s = s.strip().lower()
    s = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:\s*)", "", s)
    s = s.rstrip(".,;)")
    m = DOI_RE.search(s)
    return m.group(0).lower() if m else s


def norm_title(s: str | None) -> str:
    if not s:
        return ""
    s = unicodedata.normalize("NFKC", clean_latex(s)).lower()
    s = re.sub(r"[^\w\u4e00-\u9fff]+", "", s)
    return s


def norm_author(s: str | None) -> str:
    if not s:
        return ""
    s = unicodedata.normalize("NFKD", clean_latex(s)).lower()
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^a-z\u4e00-\u9fff]+", "", s)
    return s


def split_authors(raw: str | None) -> list[str]:
    if not raw:
        return []
    parts = re.split(r"\s+and\s+|[；;]", clean_latex(raw))
    return [p.strip() for p in parts if p.strip()]


def make_record(**kw: Any) -> dict[str, Any]:
    rec: dict[str, Any] = {
        "key": kw.get("key") or "", "title": kw.get("title") or "",
        "authors_raw": kw.get("authors_raw") or "", "year": kw.get("year") or "",
        "venue": kw.get("venue") or "", "volume": kw.get("volume") or "",
        "issue": kw.get("issue") or "", "pages": kw.get("pages") or "",
        "doi": kw.get("doi") or "", "type": kw.get("type") or "",
        "raw": kw.get("raw") or "", "source": kw.get("source") or "",
        "locator": kw.get("locator") or "",
    }
    rec["authors"] = split_authors(rec["authors_raw"])
    rec["_title_norm"] = norm_title(rec["title"])
    rec["_doi_norm"] = norm_doi(rec["doi"])
    rec["_first_author"] = norm_author(rec["authors"][0]) if rec["authors"] else ""
    ym = YEAR_RE.search(str(rec["year"]))
    rec["_year_int"] = int(ym.group(1)) if ym else None
    return rec


def parse_bibtex(text: str, source: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for m in re.finditer(r"@(\w+)\s*\{([^,]*),(.*?)\n\s*\}", text, re.S | re.I):
        typ, key, body = m.group(1), m.group(2).strip(), m.group(3)
        fields: dict[str, str] = {}
        # field = {value} or "value" or bare
        for fm in re.finditer(r"(\w+)\s*=\s*(\{(?:[^{}]|\{[^{}]*\})*\}|\"(?:[^\"]*)\"|[^\s,}]+)", body, re.S):
            name, val = fm.group(1).lower(), fm.group(2).strip()
            if val.startswith("{") and val.endswith("}"):
                val = val[1:-1]
            elif val.startswith('"') and val.endswith('"'):
                val = val[1:-1]
            fields[name] = clean_latex(val)
        out.append(make_record(
            key=key, type=typ.lower(), title=fields.get("title", ""),
            authors_raw=fields.get("author", ""), year=fields.get("year", ""),
            venue=fields.get("journal", "") or fields.get("booktitle", "") or fields.get("publisher", ""),
            volume=fields.get("volume", ""), issue=fields.get("number", ""),
            pages=fields.get("pages", "").replace("--", "-"), doi=fields.get("doi", ""),
            raw=m.group(0)[:600], source=source, locator=f"BibTeX @{typ}{{{key}}}"))
    return out


_RIS_MAP = {
    "TI": "title", "T1": "title", "JF": "venue", "JO": "venue", "JA": "venue",
    "PY": "year", "Y1": "year", "VL": "volume", "IS": "issue", "SP": "pages_start",
    "DO": "doi", "ID": "key", "TY": "type",
}


def parse_ris(text: str, source: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    cur: dict[str, Any] = {"authors": [], "raw_lines": []}
    def flush() -> None:
        if cur.get("raw_lines"):
            title = cur.get("title", "")
            doi = cur.get("doi", "")
            pages = cur.get("pages", "")
            out.append(make_record(
                key=cur.get("key", ""), type=cur.get("type", ""), title=title,
                authors_raw=" and ".join(cur.get("authors", [])), year=cur.get("year", ""),
                venue=cur.get("venue", ""), volume=cur.get("volume", ""),
                issue=cur.get("issue", ""), pages=pages, doi=doi,
                raw="\n".join(cur["raw_lines"])[:600], source=source, locator="RIS record"))
        cur.clear()
        cur.update({"authors": [], "raw_lines": []})
    for line in text.splitlines():
        if len(line) < 5 or line[2:5] != "  -":
            continue
        tag, val = line[:2].strip(), line[6:].strip()
        cur["raw_lines"].append(line)
        if tag == "ER":
            flush()
            continue
        elif tag == "AU":
            cur.setdefault("authors", []).append(val)
        elif tag == "EP":
            end = val
            cur["pages"] = f"{cur.get('pages', '')}-{end}" if cur.get("pages") else end
        elif tag in _RIS_MAP:
            field = _RIS_MAP[tag]
            if field == "pages_start":
                cur["pages"] = val
            else:
                cur[field] = val
    flush()
    return out


def parse_json_refs(text: str, source: str) -> list[dict[str, Any]]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return []
    items = data if isinstance(data, list) else (
        data.get("references") or data.get("items") or data.get("records") or [])
    if not isinstance(items, list):
        return []
    out: list[dict[str, Any]] = []
    for i, it in enumerate(items):
        if not isinstance(it, dict):
            continue
        out.append(make_record(
            key=str(it.get("key") or it.get("id") or ""), type=str(it.get("type") or ""),
            title=str(it.get("title") or ""),
            authors_raw=str(it.get("author") or it.get("authors_raw") or (
                " and ".join(it["authors"]) if isinstance(it.get("authors"), list) else "")),
            year=str(it.get("year") or ""), venue=str(it.get("venue") or it.get("journal") or ""),
            volume=str(it.get("volume") or ""), issue=str(it.get("issue") or it.get("number") or ""),
            pages=str(it.get("pages") or ""), doi=str(it.get("doi") or ""),
            raw=json.dumps(it, ensure_ascii=False)[:600], source=source, locator=f"JSON item[{i}]"))
    return out


def parse_gb7714_lines(text: str, source: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for ln, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("@"):
            continue
        mnum = re.match(r"^\[(\d+)\]\s*(.*)$", line)
        num = mnum.group(1) if mnum else ""
        body = mnum.group(2) if mnum else line
        if not body:
            continue
        # author segment before first period following a CJK/latin name
        am = re.match(r"^(.{2,120}?)\.\s+(.{3,})", body)
        authors, rest = (am.group(1), am.group(2)) if am else ("", body)
        tm = re.match(r"^(.*?)\s*\[([A-Z]{1,4})\]", rest)
        title = tm.group(1).strip() if tm else rest[:120]
        typ = tm.group(2).lower() if tm else ""
        after = rest[tm.end():] if tm else ""
        ym = YEAR_RE.search(after)
        year = ym.group(1) if ym else ""
        doi = ""
        dm = DOI_RE.search(line)
        if dm:
            doi = dm.group(0)
        else:
            # Capture an explicit DOI: label even when the value is malformed,
            # so verification can flag it instead of silently dropping it.
            dm2 = re.search(r"\bDOI\s*[:：]\s*([^\s.,;]+)", line, re.I)
            if dm2:
                doi = dm2.group(1)
        # venue: first segment after title bracket up to comma before year
        venue = ""
        vm = re.search(r"\]\s*[:.]?\s*(.{2,80}?)\s*,\s*" + re.escape(year), after)
        if vm:
            venue = vm.group(1).strip(" .:;")
        volume = issue = pages = ""
        vp = re.search(r"(\d+)\s*[（(](\d+)[)）]\s*[:：]\s*(\d+)\s*[-–]\s*(\d+)", after)
        if vp:
            volume, issue, pages = vp.group(1), vp.group(2), f"{vp.group(3)}-{vp.group(4)}"
        else:
            vp2 = re.search(r"(\d+)\s*[:：]\s*(\d+)\s*[-–]\s*(\d+)", after)
            if vp2:
                volume, pages = vp2.group(1), f"{vp2.group(2)}-{vp2.group(3)}"
            else:
                pm = re.search(r"\b(\d+\s*[-–]\s*\d+)\b", after)
                if pm:
                    pages = pm.group(1)
        out.append(make_record(
            key=num, type=typ, title=title, authors_raw=authors, year=year,
            venue=venue, volume=volume, issue=issue, pages=pages, doi=doi,
            raw=line[:600], source=source, locator=f"{source}:line {ln}"))
    return out


# A GB/T 7714 bibliography line has a numbered entry whose body contains a
# type tag like [J]/[C]/[M] or a year+volume pattern. Plain prose must not be
# parsed into fake references.
BIB_LINE_RE = re.compile(r"^\s*\[\d+\]\s*\S.{10,}\[(?:J|C|M|D|R|S|P|N|Z|EB|DB)\]", re.I)


def looks_like_bibliography(text: str) -> bool:
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines:
        return False
    hits = sum(1 for ln in lines if BIB_LINE_RE.match(ln))
    if hits >= 1:
        return True
    # Bare GB/T 7714 lines without a leading number still carry a type tag.
    typeless = sum(1 for ln in lines if re.search(r"\[(?:J|C|M|D|R)\]", ln) and YEAR_RE.search(ln))
    if typeless >= 2:
        return True
    # Numbered entries with a year and author/title sentence structure.
    numbered = sum(1 for ln in lines if re.match(r"^\s*\[\d+\]", ln) and YEAR_RE.search(ln) and
                   re.search(r"\.\s*\S", ln))
    return numbered >= 2


def parse_library(files: list[dict[str, str]]) -> tuple[list[dict[str, Any]], list[str]]:
    recs: list[dict[str, Any]] = []
    notes: list[str] = []
    for f in files:
        ext = f["ext"]
        if ext == ".pdf" or ext == ".docx":
            continue
        text = read_text_file(f["path"])
        if not text.strip():
            notes.append(f"empty_or_unreadable:{f['name']}")
            continue
        if ext == ".bib":
            got = parse_bibtex(text, f["path"])
        elif ext == ".ris":
            got = parse_ris(text, f["path"])
        elif ext == ".json":
            got = parse_json_refs(text, f["path"])
        elif ext in (".txt", ".md", ".csv", ".enw"):
            if not looks_like_bibliography(text):
                notes.append(f"treated_as_manuscript_not_library:{f['name']}")
                continue
            got = parse_gb7714_lines(text, f["path"])
        else:
            got = []
        recs.extend(got)
        if not got:
            notes.append(f"no_records_parsed:{f['name']}")
    return recs, notes


# --------------------------------------------------------------------------
# Deduplication with explainable criteria
# --------------------------------------------------------------------------

def title_tokens(s: str) -> set[str]:
    if not s:
        return set()
    lat = re.findall(r"[a-z]{3,}", s)
    # CJK: character bigrams
    cjk = re.findall(r"[\u4e00-\u9fff]+", s)
    grams: set[str] = set(lat)
    for run in cjk:
        grams.update(run[i:i + 2] for i in range(len(run) - 1))
        if len(run) == 1:
            grams.add(run)
    return grams


def jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def compare_records(a: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
    da, db = a["_doi_norm"], b["_doi_norm"]
    ta, tb = a["_title_norm"], b["_title_norm"]
    ya, yb = a["_year_int"], b["_year_int"]
    aa, ab = a["_first_author"], b["_first_author"]
    tsim = jaccard(title_tokens(a["_title_norm"]), title_tokens(b["_title_norm"]))
    ydiff = abs(ya - yb) if ya and yb else None
    # Bibliographic fingerprint: year+volume+issue+pages all identical is a
    # language-independent merge signal (works for zh/en title variants).
    fp_a = (a.get("_year_int"), a.get("volume", "").strip(),
            a.get("issue", "").strip(), a.get("pages", "").replace(" ", ""))
    fp_b = (b.get("_year_int"), b.get("volume", "").strip(),
            b.get("issue", "").strip(), b.get("pages", "").replace(" ", ""))
    fp_match = (fp_a == fp_b and fp_a[0] is not None and
                any(fp_a[1:]) and sum(1 for x in fp_a[1:] if x) >= 2)
    signals: list[str] = []
    score = 0.0
    decision = "keep_separate"

    if da and db and da == db:
        signals.append(f"doi_exact:{da}")
        score, decision = 0.99, "auto_merge"
    elif ta and tb and ta == tb and aa and ab and aa == ab and (ydiff is None or ydiff <= 1):
        signals += [f"title_exact", f"first_author_exact:{aa}"]
        if ydiff is not None:
            signals.append(f"year_diff:{ydiff}")
        score, decision = 0.95, "auto_merge"
    elif fp_match:
        signals.append("bibliographic_fingerprint:year+volume+issue+pages")
        if ydiff is not None:
            signals.append(f"year_diff:{ydiff}")
        score, decision = 0.92, "auto_merge"
    elif tsim >= 0.80 and aa and ab and aa == ab and (ydiff is None or ydiff <= 2):
        signals += [f"title_token_jaccard:{tsim:.2f}", f"first_author_exact:{aa}"]
        score, decision = 0.88, "auto_merge"
    elif tsim >= 0.72 and (ydiff is None or ydiff <= 2) and (aa == ab if (aa and ab) else True):
        signals += [f"title_token_jaccard:{tsim:.2f}"]
        if ydiff is not None:
            signals.append(f"year_diff:{ydiff}")
        if aa and ab:
            signals.append(f"first_author_diff:{aa}!={ab}")
        score, decision = 0.70, "needs_review"
    elif da and db and da != db and tsim >= 0.6:
        signals += [f"doi_conflict:{da}!={db}", f"title_token_jaccard:{tsim:.2f}"]
        score, decision = 0.45, "needs_review"
    return {"score": round(score, 3), "decision": decision,
            "signals": signals, "title_sim": round(tsim, 3),
            "year_diff": ydiff, "doi_exact": bool(da and db and da == db),
            "bibliographic_fingerprint_match": fp_match}


class DSU:
    def __init__(self, n: int) -> None:
        self.p = list(range(n))
    def find(self, x: int) -> int:
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x
    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[rb] = ra


def dedupe(recs: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(recs)
    dsu = DSU(n)
    comparisons: list[dict[str, Any]] = []
    for i in range(n):
        for j in range(i + 1, n):
            c = compare_records(recs[i], recs[j])
            if c["score"] > 0:
                comparisons.append({"a": i, "b": j, **c})
                if c["decision"] == "auto_merge":
                    dsu.union(i, j)
    groups: dict[int, list[int]] = defaultdict(list)
    for i in range(n):
        groups[dsu.find(i)].append(i)
    clusters: list[dict[str, Any]] = []
    for root, idxs in sorted(groups.items()):
        members = [recs[i] for i in idxs]
        best = pick_best(members)
        clusters.append({
            "cluster_id": f"C{len(clusters) + 1:03d}",
            "member_indices": idxs,
            "member_locators": [m["locator"] for m in members],
            "member_dois": [m["doi"] for m in members],
            "keep_index": idxs[best],
            "kept_locator": members[best]["locator"],
            "title": members[best]["title"],
            "size": len(idxs),
            "merged": len(idxs) > 1,
        })
    return {"clusters": clusters, "comparisons": comparisons}


def pick_best(members: list[dict[str, Any]]) -> int:
    """Return index within `members` of the most complete record."""
    def score(r: dict[str, Any]) -> tuple[int, int, int]:
        fields = [r.get("title"), r.get("authors_raw"), r.get("year"),
                  r.get("venue"), r.get("doi"), r.get("pages")]
        return (sum(1 for x in fields if x), 1 if r.get("doi") else 0,
                1 if r.get("type") in ("article", "journalarticle", "jour") else 0)
    best_i = 0
    for i in range(1, len(members)):
        if score(members[i]) > score(members[best_i]):
            best_i = i
    return best_i


# --------------------------------------------------------------------------
# Manuscript analysis: claims + citation markers
# --------------------------------------------------------------------------

CLAIM_CUE = re.compile(
    r"\b(show|shows|showed|demonstrate\w*|indicate\w*|suggest\w*|found|report\w*|"
    r"conclude\w*|because|due\s+to|therefore|thus|however|significant\w*|higher|lower|"
    r"increas\w*|decreas\w*|compared\s+(?:to|with)|we\s+\w+|our\s+\w+)\b|"
    r"表明|说明|发现|证实|因此|由于|显著|提高|降低|相比|我们|本文|本研究", re.I)
NUMBER_RE = re.compile(r"\d+(?:\.\d+)?\s*(?:%|％|mg|kg|nm|μm|um|mL|mmol|mol|°C|℃|\bvs\b)?")

SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z（(])|(?<=[。！？；])\s*|[\n]+")


def split_sentences(text: str) -> list[str]:
    parts = [p.strip() for p in SENT_SPLIT.split(text) if p and p.strip()]
    return parts


NUM_STYLE_RE = re.compile(r"\[(\d{1,3}(?:\s*[,，\-–]\s*\d{1,3})*)\]")
AUTHOR_YEAR_RE = re.compile(r"\(\s*([A-Z][A-Za-z\-']+(?:\s+et\s+al\.?)?)\s*[,，]?\s*((?:19|20)\d{2}[a-z]?)\s*\)")


def analyze_manuscript(blocks: list[dict[str, Any]]) -> dict[str, Any]:
    claims: list[dict[str, Any]] = []
    markers: list[dict[str, Any]] = []
    for b in blocks:
        if REF_HEAD_RE.match(b["text"].splitlines()[0].strip() if b["text"] else ""):
            continue
        for si, sent in enumerate(split_sentences(b["text"])):
            if len(sent) < 12:
                continue
            cues = sorted(set(m.group(0).lower() for m in CLAIM_CUE.finditer(sent)))
            nums = sorted(set(m.group(0) for m in NUMBER_RE.finditer(sent)))
            needs = bool(cues or nums)
            for m in NUM_STYLE_RE.finditer(sent):
                markers.append({"style": "numeric", "raw": m.group(0),
                                "values": re.findall(r"\d+", m.group(1)),
                                "cite_id": b["cite_id"], "page": b["page"], "bbox": b["bbox"],
                                "context": sent[:180]})
            for m in AUTHOR_YEAR_RE.finditer(sent):
                markers.append({"style": "author_year", "raw": m.group(0),
                                "author": m.group(1), "year": m.group(2),
                                "cite_id": b["cite_id"], "page": b["page"], "bbox": b["bbox"],
                                "context": sent[:180]})
            if needs:
                claims.append({
                    "sentence_id": f"{b['cite_id']}-S{si + 1:02d}",
                    "text": sent[:400], "cite_id": b["cite_id"], "page": b["page"],
                    "bbox": b["bbox"], "cues": cues[:8], "numbers": nums[:8],
                    "needs_source": True, "suggested_action": "verify_and_insert_citation",
                })
    return {"claims": claims, "markers": markers}


# --------------------------------------------------------------------------
# Consistency + renumbering
# --------------------------------------------------------------------------

def expand_numeric(values: list[str]) -> list[int]:
    nums = [int(v) for v in values if v.isdigit()]
    out: list[int] = []
    for v in nums:
        out.append(v)
    return sorted(set(out))


def check_consistency(markers: list[dict[str, Any]], n_refs: int) -> dict[str, Any]:
    used: set[int] = set()
    first_order: list[int] = []
    for mk in markers:
        if mk["style"] == "numeric":
            for v in expand_numeric(mk.get("values", [])):
                used.add(v)
                if v not in first_order:
                    first_order.append(v)
    dangling = sorted(v for v in used if v < 1 or v > n_refs)
    uncited = sorted(set(range(1, n_refs + 1)) - used) if n_refs else []
    # Gaps are measured against the bibliography size, not against dangling
    # in-text numbers (a [99] must not imply references 4..98 exist).
    gaps = sorted(set(range(1, n_refs + 1)) - used) if n_refs else []
    order_errors = [v for i, v in enumerate(first_order) if i > 0 and v < first_order[i - 1]]
    return {
        "reference_count": n_refs,
        "cited_numbers": sorted(used),
        "dangling_citations": dangling,
        "uncited_references": uncited,
        "numbering_gaps": gaps,
        "first_appearance_order": first_order,
        "order_anomalies": sorted(set(order_errors)),
        "author_year_markers": sum(1 for m in markers if m["style"] == "author_year"),
    }


def build_renumber_map(clusters: list[dict[str, Any]], recs: list[dict[str, Any]]) -> dict[str, Any]:
    """Map old bibliography numbers (1-based input order) to new merged order."""
    old_to_new: dict[int, int] = {}
    new_to_old: dict[int, list[int]] = {}
    new_no = 0
    for c in clusters:
        new_no += 1
        old_nos = [i + 1 for i in c["member_indices"]]
        for old in old_nos:
            old_to_new[old] = new_no
        new_to_old[new_no] = old_nos
    return {
        "old_to_new": {str(k): v for k, v in old_to_new.items()},
        "new_to_old": {str(k): v for k, v in new_to_old.items()},
        "new_count": new_no,
        "rule": "merged cluster shares the new number of its first member in reading order",
    }


# --------------------------------------------------------------------------
# Source verification & claim-reference matching
# --------------------------------------------------------------------------

def verify_records(recs: list[dict[str, Any]]) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    for i, r in enumerate(recs):
        loc = r["locator"]
        doi = r["doi"].strip()
        if doi and not DOI_RE.search(norm_doi(doi)):
            issues.append({"index": i, "locator": loc, "severity": "warning",
                           "issue": "doi_format_invalid", "value": doi[:80]})
        missing = [k for k in ("title", "authors_raw", "year", "venue") if not r.get(k)]
        if missing:
            issues.append({"index": i, "locator": loc, "severity": "info",
                           "issue": "metadata_incomplete", "fields": missing})
        implausible_year = bool(r.get("_year_int") and
                                (r["_year_int"] > 2027 or r["_year_int"] < 1900))
        doi_invalid = bool(doi and not DOI_RE.search(norm_doi(doi)))
        if implausible_year and (not r.get("doi") or doi_invalid):
            issues.append({"index": i, "locator": loc, "severity": "warning",
                           "issue": "possible_fabricated_entry", "reason": "implausible_year_and_missing_or_invalid_doi"})
        elif not r.get("doi") and not r.get("authors_raw") and not r.get("venue"):
            issues.append({"index": i, "locator": loc, "severity": "warning",
                           "issue": "possible_fabricated_entry", "reason": "no_author_no_venue_no_doi"})
    return {
        "offline_checks_only": True,
        "note": "DOI shape and metadata completeness are checked offline. Real existence requires DOI resolution or database lookup by the Agent; this script does not claim to verify existence.",
        "issues": issues,
        "entries_with_doi": sum(1 for r in recs if r["doi"]),
        "entries_complete": sum(1 for r in recs if all(r.get(k) for k in ("title", "authors_raw", "year", "venue"))),
    }


def match_claims_to_refs(claims: list[dict[str, Any]], recs: list[dict[str, Any]]) -> dict[str, Any]:
    ref_tokens: list[tuple[int, set[str]]] = []
    for i, r in enumerate(recs):
        ref_tokens.append((i, title_tokens(r["_title_norm"])))
    matches: list[dict[str, Any]] = []
    for c in claims:
        ct = title_tokens(c["text"].lower())
        if not ct:
            continue
        scores = [(jaccard(ct, rt), i) for i, rt in ref_tokens]
        scores.sort(reverse=True)
        top_score, top_i = scores[0] if scores else (0.0, -1)
        matches.append({
            "sentence_id": c["sentence_id"], "cite_id": c["cite_id"],
            "best_ref_index": top_i if top_score > 0 else None,
            "overlap": round(top_score, 3),
            "verdict": "weak_match_needs_human_check" if top_score < 0.05 else "candidate_match",
        })
    weak = [m for m in matches if m["verdict"].startswith("weak")]
    return {"matches": matches, "weak_matches": weak,
            "note": "Keyword overlap is a triage signal, not proof of topical match."}


# --------------------------------------------------------------------------
# Editable manuscript: apply renumbering + insertion proposals
# --------------------------------------------------------------------------

def apply_renumbering(blocks: list[dict[str, Any]], markers: list[dict[str, Any]],
                      renumber: dict[str, Any], claims: list[dict[str, Any]],
                      claim_matches: list[dict[str, Any]], bib_gb: str) -> dict[str, Any]:
    """Produce an editable manuscript with updated in-text numbers and a new list."""
    old2new = {int(k): v for k, v in renumber["old_to_new"].items()}
    by_cite: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for m in markers:
        by_cite[m["cite_id"]].append(m)

    changed_lines: list[str] = []
    edits: list[dict[str, Any]] = []
    # Only rewrite bracket tokens that were actually detected as citation
    # markers, so [2020] used as a year is not treated as a reference number.
    detected_by_cite: dict[str, set[str]] = defaultdict(set)
    for m in markers:
        if m["style"] == "numeric":
            detected_by_cite[m["cite_id"]].add(m["raw"])
    for b in blocks:
        text = b["text"]
        # Replace numeric markers from right to left so offsets stay valid.
        mins = sorted(((m.start(), m.end(), m) for m in NUM_STYLE_RE.finditer(text)
                       if m.group(0) in detected_by_cite.get(b["cite_id"], set())),
                      reverse=True)
        for start, end, m in mins:
            old = [int(v) for v in re.findall(r"\d+", m.group(1)) if v.isdigit()]
            new = [old2new.get(v, v) for v in old]
            raw_new = "[" + ",".join(str(v) for v in new) + "]"
            if raw_new != m.group(0):
                text = text[:start] + raw_new + text[end:]
                edits.append({"cite_id": b["cite_id"], "page": b["page"],
                              "old": m.group(0), "new": raw_new,
                              "reason": "renumber_after_dedup"})
        changed_lines.append(f"<!-- cite_id={b['cite_id']} page={b['page']} bbox={b.get('bbox')} -->")
        changed_lines.append(text)
        changed_lines.append("")

    # Insertion proposals: claim sentences with no citation marker anywhere in block.
    matched = {m["sentence_id"]: m for m in claim_matches}
    proposals: list[dict[str, Any]] = []
    seen_cite = set(m["cite_id"] for m in markers)
    for c in claims:
        if c["cite_id"] in seen_cite:
            continue
        mm = matched.get(c["sentence_id"])
        if not mm or mm["best_ref_index"] is None:
            continue
        proposals.append({
            "sentence_id": c["sentence_id"], "cite_id": c["cite_id"],
            "page": c["page"], "sentence": c["text"][:200],
            "suggested_new_number": mm["best_ref_index"] + 1,
            "overlap": mm["overlap"],
            "proposal_only": True,
            "note": "Keyword-overlap proposal; Agent must confirm topical match before inserting.",
        })

    manuscript = "\n".join(changed_lines)
    manuscript += "\n\n---\n\n## References (after merge and renumber)\n\n" + bib_gb + "\n"
    if proposals:
        manuscript += "\n\n---\n\n## Citation insertion proposals (not applied)\n\n"
        for p in proposals:
            manuscript += (f"- {p['sentence_id']} (p{p['page']}, {p['cite_id']}): "
                           f"consider [{p['suggested_new_number']}] "
                           f"(overlap={p['overlap']}, needs confirmation)\n")
    return {"text": manuscript, "renumber_edits": edits, "insertion_proposals": proposals}


# --------------------------------------------------------------------------
# Format conversion
# --------------------------------------------------------------------------

def fmt_gb7714(r: dict[str, Any], no: int) -> str:
    authors = "; ".join(a.strip() for a in r["authors"][:3]) if r["authors"] else " [authors not reported]"
    typ = (r.get("type") or "J").upper()[:1] or "J"
    parts = [f"[{no}] {authors}."]
    parts.append(f" {r['title']}[{typ}]." if r["title"] else " [title not reported].")
    if r["venue"]:
        parts.append(f" {r['venue']}")
    tail: list[str] = []
    if r["year"]:
        tail.append(r["year"])
    if r["volume"]:
        v = r["volume"] + (f"({r['issue']})" if r["issue"] else "")
        tail.append(v)
    if r["pages"]:
        tail.append(r["pages"])
    if tail:
        parts.append(", " + ": ".join(tail) if r["pages"] else ", " + ", ".join(tail))
    parts.append(".")
    if r["doi"]:
        parts.append(f" DOI:{r['doi']}.")
    return "".join(parts)


def fmt_apa(r: dict[str, Any]) -> str:
    authors = ", ".join(r["authors"][:3]) if r["authors"] else "[authors not reported]"
    year = r["year"] or "[year not reported]"
    title = r["title"] or "[title not reported]"
    venue = r["venue"] or "[venue not reported]"
    s = f"{authors} ({year}). {title}. {venue}"
    if r["volume"]:
        s += f", {r['volume']}"
        if r["issue"]:
            s += f"({r['issue']})"
    if r["pages"]:
        s += f", {r['pages']}"
    s += "."
    if r["doi"]:
        s += f" https://doi.org/{r['doi']}"
    return s


def fmt_bibtex(r: dict[str, Any], no: int) -> str:
    key = r["key"] or f"ref{no}"
    key = re.sub(r"[^A-Za-z0-9_\-]", "", key) or f"ref{no}"
    lines = [f"@{r.get('type') or 'misc'}{{{key},"]
    mapping = [("title", "title"), ("author", "authors_raw"), ("year", "year"),
               ("journal", "venue"), ("volume", "volume"), ("number", "issue"),
               ("pages", "pages"), ("doi", "doi")]
    for field, attr in mapping:
        if r.get(attr):
            lines.append(f"  {field} = {{{r[attr]}}},")
    lines.append("}")
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def run(case: dict[str, Any], roots: list[str], out_dir: str) -> dict[str, Any]:
    files = discover_files(case, roots)
    uncertainty: list[str] = []
    recs, parse_notes = parse_library(files)
    uncertainty.extend(parse_notes)

    pdfs = [f for f in files if f["ext"] == ".pdf"]
    blocks: list[dict[str, Any]] = []
    pdf_meta: dict[str, Any] = {}
    if pdfs:
        for pdf in pdfs[:3]:
            info = extract_pdf_blocks(pdf["path"])
            if info.get("fatal"):
                uncertainty.append(f"{pdf['name']}:{info['fatal']}")
            else:
                blocks.extend(info["blocks"])
                pdf_meta = {"pages": info["page_count"], "body_font_size": info["body_font_size"]}
    else:
        # Plain-text manuscript / task file
        # Use prose files that were treated as manuscripts (not bibliography
        # files) as a plain-text source. Any reasonable length qualifies.
        lib_paths = {r["source"] for r in recs}
        for f in files:
            if f["ext"] in (".txt", ".md") and f["path"] not in lib_paths:
                txt = read_text_file(f["path"])
                if len(txt.strip()) > 20:
                    for i, para in enumerate([p for p in txt.split("\n\n") if p.strip()][:200], start=1):
                        blocks.append({"block_id": f"t{i:03d}", "text": para.strip(), "page": 1,
                                       "bbox": [], "cite_id": f"t{i:03d}-B001", "font_size": 0})

    manuscript = analyze_manuscript(blocks)
    dd = dedupe(recs)
    clusters = dd["clusters"]
    kept_indices: list[int] = [c["keep_index"] for c in clusters]
    kept = [recs[i] for i in sorted(kept_indices)]

    consistency = check_consistency(manuscript["markers"], len(recs))
    renumber = build_renumber_map(clusters, recs)
    verification = verify_records(recs)
    claims = match_claims_to_refs(manuscript["claims"], recs)

    bib_gb = "\n".join(fmt_gb7714(r, i + 1) for i, r in enumerate(kept))
    bib_apa = "\n".join(fmt_apa(r) for i, r in enumerate(kept))
    bib_bibtex = "\n\n".join(fmt_bibtex(r, i + 1) for i, r in enumerate(kept))
    editable = apply_renumbering(blocks, manuscript["markers"], renumber,
                                 manuscript["claims"], claims["matches"], bib_gb)

    changes = [
        "parsed_library: %d records from %d files" % (len(recs), len(files)),
        "deduplication: %d clusters, %d merged" % (len(clusters), sum(1 for c in clusters if c["merged"])),
        "renumbering: %d -> %d entries" % (len(recs), len(kept)),
        "claim_detection: %d sentences flagged" % len(manuscript["claims"]),
        "citation_markers: %d found" % len(manuscript["markers"]),
        "editable_manuscript: %d renumber edits, %d insertion proposals" % (
            len(editable["renumber_edits"]), len(editable["insertion_proposals"])),
    ]
    status = "ok"
    if not recs:
        status = "partial"
        uncertainty.append("no_reference_records_parsed")
    if not blocks:
        uncertainty.append("no_manuscript_blocks")
        if not recs:
            status = "unable"
    if not pdfs:
        uncertainty.append("no_pdf_manuscript; used text materials only")

    result: dict[str, Any] = {
        "case_id": case.get("case_id") or case.get("id") or "unknown",
        "input_id": case.get("input_id") or case.get("case_id") or case.get("id") or "unknown",
        "status": status,
        "engine": {"name": "citation-integrity-workbench", "version": VERSION,
                   "pymupdf": getattr(fitz, "__version__", None) if fitz else None},
        "input": {"files": files, "pdf_meta": pdf_meta},
        "result": {
            "manuscript": {
                "blocks": blocks,
                "claims": manuscript["claims"],
                "citation_markers": manuscript["markers"],
            },
            "library": {
                "records": [{k: v for k, v in r.items() if not k.startswith("_")} for r in recs],
                "deduplication": dd,
                "kept_indices": kept_indices,
            },
            "consistency": consistency,
            "renumbering": renumber,
            "verification": verification,
            "claim_matching": claims,
            "editable_manuscript": {
                "renumber_edits": editable["renumber_edits"],
                "insertion_proposals": editable["insertion_proposals"],
            },
            "formatted_bibliography": {
                "GB_T_7714_2015": bib_gb, "APA7": bib_apa, "BibTeX": bib_bibtex,
                "note": "Generated from parsed records only; no metadata was invented.",
            },
        },
        "editable_artifacts": {
            "manuscript_edited.md": editable["text"],
            "references_gb7714.txt": bib_gb,
            "references_apa7.txt": bib_apa,
            "references.bib": bib_bibtex,
            "renumber_map.json": json.dumps(renumber, ensure_ascii=False, indent=2),
        },
        "sources": [{"locator": r["locator"], "source": r["source"]} for r in recs],
        "evidence": [
            {"type": "claim", "sentence_id": c["sentence_id"], "cite_id": c["cite_id"],
             "page": c["page"], "bbox": c["bbox"]} for c in manuscript["claims"]
        ] + [
            {"type": "citation_marker", "cite_id": m["cite_id"], "raw": m["raw"],
             "page": m["page"], "bbox": m["bbox"]} for m in manuscript["markers"]
        ],
        "uncertainty": uncertainty,
        "changes": changes,
    }
    contract = case.get("output_contract")
    if isinstance(contract, dict):
        for k, v in contract.items():
            result[k] = v
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    for name, content in result["editable_artifacts"].items():
        (out / name).write_text(content, encoding="utf-8")
    return {"status": status, "files": len(files), "records": len(recs),
            "clusters": len(clusters), "claims": len(manuscript["claims"]),
            "markers": len(manuscript["markers"])}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", default="/input/case.json")
    ap.add_argument("--input-dir", default="/input")
    ap.add_argument("--extra-root", default="")
    ap.add_argument("--out", default="/app/output")
    args = ap.parse_args()
    case = load_json(args.case)
    roots = [args.input_dir]
    if args.extra_root:
        roots.append(args.extra_root)
    summary = run(case, roots, args.out)
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
