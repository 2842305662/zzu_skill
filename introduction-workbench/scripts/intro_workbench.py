#!/usr/bin/env python3
"""Introduction & related-work workbench: claim-citation binding you can audit.

This tool does NOT write prose for the Agent (it never invents claims, gaps or
contributions). It builds a deterministic skeleton for the four connected
parts of an introduction and locks every assertion to evidence:

  1. Evidence library: parse real reference material (BibTeX/RIS/JSON/GB7714
     or case-embedded records) into records with stable cite_ids and provenance.
  2. Claim-citation binding: split the supplied background/related-work text
     into claims; for each, find citation markers and bind them to library
     records; flag claims with NO citation and citations with NO library record.
  3. Related-work grouping: propose groups by problem / method / data-evaluation
     axes using conservative cue words, so the Agent compares on a shared axis
     instead of listing papers one by one. Grouping is a candidate, not forced.
  4. Gap derivation: collect explicit limitation / open-problem / future-work
     statements from cited works as gap candidates, each with supporting refs.
     If no evidence exists, the gap is marked unsupported - never fabricated.
  5. Contribution alignment: extract contribution claims and align each to
     method/figure/table/experiment anchors; anything without an anchor is
     marked needs_evidence.
  6. Coverage check: which records are cited / never cited; metadata missing
     (author/year/source) flagged for verification.

Honest state machine; exit code always 0; state lives in result.json.
output_contract fields are always preserved.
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
# Regex / vocabularies
# ---------------------------------------------------------------------------
_PATH_RE = re.compile(r"(?:\.?\.?/|[\w]\:[\\/])?[\w\-./\\ ]+\.(?:pdf|bib|ris|enw|txt|md|json|csv)", re.I)
SENT_SPLIT = re.compile(r"(?<=[.!?。！？])\s+|\n+")
# Protect common abbreviations so 'Fig. 1' is not split at the period. The
# sentinel is restored verbatim after splitting.
_ABBREV_DOT = re.compile(r"\b(?:Fig\.|Tab\.|No\.|Eq\.|et\s+al\.|vs\.|e\.g\.|i\.e\.)", re.I)
SENTINEL = "\u0000"


def split_sentences(text: str) -> list[str]:
    protected = _ABBREV_DOT.sub(lambda m: m.group(0).replace(".", SENTINEL), text)
    return [s.strip().replace(SENTINEL, ".") for s in SENT_SPLIT.split(protected) if s.strip()]


CITE_NUM_RE = re.compile(r"\[\s*(\d+(?:\s*[,;]\s*\d+)*)\s*\]")
CITE_AUTHORYEAR_RE = re.compile(r"\(\s*([A-Z][A-Za-z\-]+(?:\s+et\s+al\.?)?)\s*,?\s*(\d{4})\s*\)")
CITE_INLINE_YEAR_RE = re.compile(r"\b([A-Z][A-Za-z\-]+)\s*(?:et\s+al\.?\s*)?\((\d{4})\)")
FIG_TAB_RE = re.compile(r"\b(?:Fig(?:ure)?\.?|Table|Tab\.?|图|表)\s*\.?\s*\d+[a-z]?", re.I)
SECTION_RE = re.compile(r"^\s*(?:\d+(?:\.\d+)*\s+)?(introduction|related work|background|motivation|引言|相关工作|研究背景|贡献)\b", re.I)

# Grouping axes (conservative cue words; a hit = candidate group, not forced).
GROUP_AXES = {
    "problem_setting": re.compile(r"\b(problem|task|setting|scenario|challenge|benchmark|问题|任务|场景|挑战)\b", re.I),
    "method_route": re.compile(r"\b(method|approach|model|algorithm|framework|architecture|方法|模型|算法|框架|路线)\b", re.I),
    "data_evaluation": re.compile(r"\b(dataset|data|evaluation|metric|protocol|数据集|评价|指标|评测)\b", re.I),
}
# Limitation / gap cues.
GAP_CUES = re.compile(
    r"\b(however|limitation|limited|remains?|unresolved|open\s+problem|future\s+work|"
    r"lack(?:s|ing)?|fail(?:s|ed|ure)?|challenge|gap|not\s+yet|difficult)\b|"
    r"然而|局限|不足|尚未|未解决|缺乏|难以|挑战|缺口|有待", re.I)
# Contribution cues.
CONTRIB_CUES = re.compile(
    r"\b(we\s+propose|we\s+present|we\s+introduce|our\s+contribution|"
    r"in\s+this\s+(?:paper|work)|we\s+develop|we\s+design)\b|"
    r"本文|我们提出|本研究|贡献在于|首次", re.I)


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


def read_text(path: Path) -> str:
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
        txt = "\n".join(page.get_text("text") for page in doc)
        doc.close()
        return txt
    except Exception:
        return ""


def discover_material_files(case: dict[str, Any], case_dir: Path | None) -> list[Path]:
    cands: set[str] = set()
    for s in collect_strings(case):
        for m in _PATH_RE.finditer(s):
            cands.add(m.group(0).strip())
    out: list[Path] = []
    for raw in sorted(cands):
        p = Path(raw)
        if not p.is_absolute() and case_dir:
            p = case_dir / p
        if p.exists() and p.is_file():
            out.append(p)
    return out


# ---------------------------------------------------------------------------
# Reference library parsing
# ---------------------------------------------------------------------------
def clean_latex(s: str | None) -> str:
    if not s:
        return ""
    s = re.sub(r"\\[a-zA-Z]+\{([^}]*)\}", r"\1", s)
    return re.sub(r"[{}]", "", s).strip()


BIB_FIELD_RE = re.compile(r"(\w+)\s*=\s*\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}", re.S)
RIS_TAG_MAP = {"TY": "type", "AU": "authors", "TI": "title", "T1": "title",
               "PY": "year", "Y1": "year", "JO": "venue", "JF": "venue",
               "JA": "venue", "DO": "doi", "AB": "abstract"}


def _norm_title(s: str) -> str:
    return re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", (s or "").lower())


def make_record(**kw: Any) -> dict[str, Any]:
    rec = {"title": "", "authors": "", "year": "", "venue": "", "doi": "", "source": ""}
    rec.update(kw)
    rec["title_norm"] = _norm_title(str(rec.get("title", "")))
    return rec


def parse_bibtex(text: str, source: str) -> list[dict[str, Any]]:
    recs: list[dict[str, Any]] = []
    for m in re.finditer(r"@\w+\s*\{([^,]+),([\s\S]*?)\n\s*\}", text):
        key, body = m.group(1).strip(), m.group(2)
        fields = {k.lower(): clean_latex(v) for k, v in BIB_FIELD_RE.findall(body)}
        recs.append(make_record(key=key, title=fields.get("title", ""),
                                authors=fields.get("author", ""), year=fields.get("year", ""),
                                venue=fields.get("journal") or fields.get("booktitle", ""),
                                doi=fields.get("doi", ""), source=source,
                                raw_type="bibtex"))
    return recs


def parse_ris(text: str, source: str) -> list[dict[str, Any]]:
    recs: list[dict[str, Any]] = []
    cur: dict[str, Any] = {}

    def flush() -> None:
        if cur.get("title") or cur.get("authors"):
            recs.append(make_record(title=cur.get("title", ""), authors=cur.get("authors", ""),
                                    year=cur.get("year", ""), venue=cur.get("venue", ""),
                                    doi=cur.get("doi", ""), source=source, raw_type="ris"))
        cur.clear()

    for line in text.splitlines():
        m = re.match(r"^\s*([A-Z][A-Z0-9])\s*-\s*(.*)$", line)
        if not m:
            continue
        tag, val = m.group(1), m.group(2).strip()
        if tag == "ER":
            flush()
            continue
        field = RIS_TAG_MAP.get(tag)
        if field:
            if field == "authors":
                cur[field] = (cur.get(field, "") + "; " + val).strip("; ")
            else:
                cur[field] = val
    flush()
    return recs


def parse_json_refs(text: str, source: str) -> list[dict[str, Any]]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return []
    items = data if isinstance(data, list) else data.get("references") or data.get("items") or []
    recs: list[dict[str, Any]] = []
    for it in items if isinstance(items, list) else []:
        if not isinstance(it, dict):
            continue
        recs.append(make_record(
            title=str(it.get("title") or it.get("name") or ""),
            authors=str(it.get("authors") or it.get("author") or ""),
            year=str(it.get("year") or ""), venue=str(it.get("venue") or it.get("journal") or ""),
            doi=str(it.get("doi") or ""), source=source, raw_type="json",
            abstract=str(it.get("abstract") or "")))
    return recs


GB_LINE_RE = re.compile(r"^\s*\[\d+\]\s*(.+)$")


def parse_gb_lines(text: str, source: str) -> list[dict[str, Any]]:
    recs: list[dict[str, Any]] = []
    for line in text.splitlines():
        m = GB_LINE_RE.match(line)
        if not m or len(m.group(1)) < 15:
            continue
        body = m.group(1)
        year_m = re.search(r"\b(19|20)\d{2}\b", body)
        authors = body.split(".")[0].strip()
        recs.append(make_record(title=body[:120], authors=authors,
                                year=year_m.group(0) if year_m else "",
                                source=source, raw_type="gb7714", raw=body))
    return recs


def build_library(case: dict[str, Any], files: list[Path]) -> tuple[list[dict[str, Any]], list[str]]:
    recs: list[dict[str, Any]] = []
    warnings: list[str] = []

    def add_from(text: str, src: str) -> None:
        low = text[:2000]
        if "@" in low and re.search(r"@\w+\s*\{", low):
            recs.extend(parse_bibtex(text, src))
        elif re.search(r"^\s*TY\s*-", low, re.M):
            recs.extend(parse_ris(text, src))
        elif GB_LINE_RE.search(low):
            recs.extend(parse_gb_lines(text, src))
        else:
            recs.extend(parse_json_refs(text, src))

    # Case-embedded records.
    for key in ("references", "bibliography", "literature", "library", "works"):
        val = case.get(key)
        if not val:
            continue
        if isinstance(val, list):
            add_from(json.dumps(val, ensure_ascii=False), f"case:{key}")
        elif isinstance(val, str):
            add_from(val, f"case:{key}")
    for p in files:
        text = read_text(p)
        if not text and p.suffix.lower() == ".pdf":
            text = read_pdf_text(p)
        if text:
            add_from(text, f"file:{p.name}")

    # Dedup by normalized title.
    seen: dict[str, dict[str, Any]] = {}
    uniq: list[dict[str, Any]] = []
    for r in recs:
        key = r["title_norm"] or (_norm_title(str(r.get("authors", ""))) + str(r.get("year", "")))
        if key and key in seen:
            continue
        if key:
            seen[key] = r
        r["cite_id"] = f"R{len(uniq) + 1:03d}"
        uniq.append(r)
        if not r.get("authors") or not r.get("year") or not r.get("venue"):
            warnings.append(f"metadata_incomplete:{r['cite_id']}")
    if not uniq:
        warnings.append("empty_reference_library")
    return uniq, warnings


# ---------------------------------------------------------------------------
# Claim / section parsing
# ---------------------------------------------------------------------------
def collect_body_text(case: dict[str, Any], files: list[Path], case_dir: Path | None) -> tuple[str, list[str]]:
    parts: list[str] = []
    warnings: list[str] = []
    for key in ("manuscript", "draft", "text", "content", "background", "related_work",
                "introduction", "正文", "稿件", "引言", "相关工作"):
        v = case.get(key)
        if isinstance(v, str):
            parts.append(v)
        elif isinstance(v, list):
            parts.extend(str(x) for x in v if isinstance(x, str))
    if not parts:
        task_text = ""
        tp = case.get("_task_path")
        if tp and Path(tp).exists():
            task_text = read_text(Path(tp))
        m = re.search(r"(?:引言|相关工作|background|related\s+work)\s*[:：]\s*\n([\s\S]{40,})", task_text, re.I)
        if m:
            parts.append(m.group(1))
    if not parts:
        for p in files:
            if p.suffix.lower() in (".txt", ".md"):
                t = read_text(p)
                if t and not re.search(r"^\s*TY\s*-|@\w+\s*\{", t[:2000], re.M):
                    parts.append(t)
    if not parts:
        warnings.append("no_body_text_found")
    return "\n".join(parts), warnings


def split_claims(text: str) -> list[dict[str, Any]]:
    claims: list[dict[str, Any]] = []
    for s in split_sentences(text):
        if len(s) < 12:
            continue
        cite_ids = [n for grp in CITE_NUM_RE.findall(s) for n in grp.split(",") if n.strip().isdigit()]
        author_year = [f"{a} {y}" for a, y in CITE_AUTHORYEAR_RE.findall(s)]
        inline = [f"{a} {y}" for a, y in CITE_INLINE_YEAR_RE.findall(s)]
        claims.append({
            "claim_id": f"C{len(claims) + 1:03d}",
            "text": s,
            "citation_markers": sorted(set(cite_ids + author_year + inline)),
            "fig_tab_refs": sorted(set(FIG_TAB_RE.findall(s))),
            "has_gap_cue": bool(GAP_CUES.search(s)),
            "has_contrib_cue": bool(CONTRIB_CUES.search(s)),
            "group_candidates": [axis for axis, pat in GROUP_AXES.items() if pat.search(s)],
        })
    return claims


# ---------------------------------------------------------------------------
# Binding / derivation
# ---------------------------------------------------------------------------
def bind_claims(claims: list[dict[str, Any]], library: list[dict[str, Any]]) -> dict[str, Any]:
    # Normalize numeric ids as integers: [1] must bind R001, not fail on "001".
    by_num = {str(int(r["cite_id"].lstrip("R"))): r["cite_id"] for r in library
              if r["cite_id"].lstrip("R").isdigit()}
    bindings: list[dict[str, Any]] = []
    cited: set[str] = set()
    uncited_markers: list[str] = []
    for c in claims:
        resolved: list[str] = []
        for marker in c["citation_markers"]:
            if marker.isdigit():
                key = str(int(marker))
                if key in by_num:
                    resolved.append(by_num[key])
                else:
                    uncited_markers.append(marker)  # numeric marker beyond library size
            else:
                # author-year: fuzzy match by year + author token.
                yr = re.search(r"\d{4}", marker)
                toks = {t.lower() for t in re.findall(r"[A-Za-z]{3,}", marker) if t.lower() != "et"}
                hit = None
                for r in library:
                    if yr and yr.group(0) != str(r.get("year", "")):
                        continue
                    authors = str(r.get("authors", "")).lower()
                    if toks and any(t in authors for t in toks if t != "al"):
                        hit = r["cite_id"]
                        break
                if hit:
                    resolved.append(hit)
                else:
                    uncited_markers.append(marker)
        for rid in resolved:
            cited.add(rid)
        status = "bound" if resolved else ("no_citation" if not c["citation_markers"] else "unresolved_marker")
        bindings.append({"claim_id": c["claim_id"], "claim": c["text"],
                         "cite_ids": sorted(set(resolved)),
                         "raw_markers": c["citation_markers"], "status": status})
    never = [r["cite_id"] for r in library if r["cite_id"] not in cited]
    return {"bindings": bindings, "cited_ids": sorted(cited), "never_cited_ids": never,
            "unresolved_markers": sorted(set(uncited_markers))}


def group_related_work(claims: list[dict[str, Any]]) -> dict[str, Any]:
    groups: dict[str, list[str]] = {axis: [] for axis in GROUP_AXES}
    for c in claims:
        for axis in c["group_candidates"]:
            groups[axis].append(c["claim_id"])
    proposals = [{"axis": axis, "claim_ids": ids,
                  "suggestion": f"按{GROUP_AXES[axis].pattern[:0] or axis}维度比较这些工作；Agent 需确认分组是否成立"}
                 for axis, ids in groups.items() if ids]
    return {"groups": proposals,
            "policy": "groups are candidates by cue words; Agent must verify and may regroup"}


def derive_gaps(claims: list[dict[str, Any]], binding: dict[str, Any]) -> dict[str, Any]:
    cite_by_claim = {b["claim_id"]: b["cite_ids"] for b in binding["bindings"]}
    gaps: list[dict[str, Any]] = []
    for c in claims:
        if c["has_gap_cue"]:
            gaps.append({"gap_id": f"G{len(gaps) + 1:03d}", "text": c["text"],
                         "supporting_refs": cite_by_claim.get(c["claim_id"], []),
                         "evidence_status": "supported" if cite_by_claim.get(c["claim_id"]) else "needs_evidence"})
    if not gaps:
        gaps.append({"gap_id": "G001", "text": "",
                     "supporting_refs": [], "evidence_status": "no_gap_statement_found",
                     "note": "材料中未找到显式空白/局限陈述；不得编造，请 Agent 从已引文献缺口推导或标注待确认"})
    return {"gaps": gaps}


def align_contributions(claims: list[dict[str, Any]]) -> dict[str, Any]:
    items: list[dict[str, Any]] = []
    for c in claims:
        if c["has_contrib_cue"]:
            items.append({"contribution_id": f"K{len(items) + 1:03d}", "text": c["text"],
                          "anchors": c["fig_tab_refs"],
                          "alignment": "anchored" if c["fig_tab_refs"] else "needs_evidence",
                          "note": "" if c["fig_tab_refs"] else "未绑定图表/实验锚点；需补证据或标注为作者判断"})
    if not items:
        items.append({"contribution_id": "K001", "text": "", "anchors": [],
                      "alignment": "no_contribution_statement_found",
                      "note": "材料中未找到贡献陈述；不得编造"})
    return {"contributions": items}


def coverage_check(library: list[dict[str, Any]], binding: dict[str, Any]) -> dict[str, Any]:
    incomplete = [r["cite_id"] for r in library
                  if not r.get("authors") or not r.get("year") or not r.get("venue")]
    return {"total": len(library), "cited": len(binding["cited_ids"]),
            "never_cited": binding["never_cited_ids"],
            "metadata_incomplete": sorted(set(incomplete)),
            "unresolved_markers": binding["unresolved_markers"]}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", default="/input/case.json")
    ap.add_argument("--task", default="/input/task.md")
    ap.add_argument("--case-id")
    ap.add_argument("--out", default="/app/output/result.json")
    args = ap.parse_args()

    case = load_json(args.case)
    cdir = Path(args.case).parent if args.case and Path(args.case).parent.exists() else None
    case["_task_path"] = args.task
    case_id = args.case_id or case.get("case_id") or case.get("id") or "unknown"
    contract = case.get("output_contract")

    files = discover_material_files(case, cdir)
    library, lib_warn = build_library(case, files)
    body, body_warn = collect_body_text(case, files, cdir)
    claims = split_claims(body)
    binding = bind_claims(claims, library)
    groups = group_related_work(claims)
    gaps = derive_gaps(claims, binding)
    contribs = align_contributions(claims)
    cov = coverage_check(library, binding)

    uncertainty = lib_warn + body_warn
    if not claims:
        uncertainty.append("no_claims_extracted")
    status = "partial" if not library or not claims else "ready_for_drafting"

    result: dict[str, Any] = {
        "case_id": case_id,
        "input_id": case.get("input_id") or case_id,
        "status": status,
        "engine": {"name": "introduction-workbench", "version": VERSION,
                   "pymupdf": getattr(fitz, "__version__", None) if fitz else None},
        "result": {
            "library": library,
            "claims": claims,
            "claim_bindings": binding,
            "related_work_groups": groups,
            "gap_candidates": gaps,
            "contribution_alignment": contribs,
            "coverage": cov,
            "sections": ["background", "related_work", "gap", "contribution"],
        },
        "evidence": [{"cite_id": r["cite_id"], "title": r.get("title", ""),
                      "source": r.get("source", "")} for r in library],
        "uncertainty": uncertainty,
        "changes": [
            "library: parsed references with stable cite_ids and provenance",
            "binding: each claim bound to citation markers / library records",
            "grouping: related-work grouped by problem/method/data axes (candidate)",
            "gaps: limitation cues with supporting refs; no evidence => not fabricated",
            "contributions: aligned to figure/table/experiment anchors",
            "coverage: cited / never-cited / metadata-incomplete reported",
        ],
        "note": "This is an INTRODUCTION SKELETON, not drafted prose. Agent must write the "
                "four sections from these evidence-bound facts. Never fabricate claims, "
                "gaps, contributions or metadata.",
    }
    if isinstance(contract, dict):
        result.update(contract)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"status": status, "refs": len(library), "claims": len(claims),
                      "gaps": len(gaps["gaps"]), "contribs": len(contribs["contributions"]),
                      "case_id": case_id, "out": str(out)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
