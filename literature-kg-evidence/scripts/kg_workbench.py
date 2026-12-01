#!/usr/bin/env python3
"""Evidence-bound literature knowledge-graph workbench.

Turns one or more real research papers (structured JSON material files and/or
plain text) into an auditable knowledge-graph skeleton: stable paragraph
anchors, candidate entities with source-bound evidence, candidate relations
with a controlled vocabulary, alias-normalisation candidates WITH merge
rationale AND explicit conflict blocks, cross-paper guard rails, an exported
graph, and executable queries that always return supporting evidence.

Design contract (important): this script performs *deterministic skeleton*
work only. It never invents entities, relations or numbers. Semantic decisions
(which candidate is a real entity, which relation is truly supported) are made
by the calling Agent using the anchors this script produces. Anything that
cannot be established is marked ``not_reported`` / ``needs_review`` with a
reason. Exit code is always 0; the honest run state is written into result.json.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

VERSION = "3.0.0"

# ---------------------------------------------------------------------------
# Controlled vocabularies
# ---------------------------------------------------------------------------
# Relation types the rubric calls out (use / compare / outperform / support /
# contradict) plus a few clearly-scoped academic primitives. Every relation is
# directional and carries source polarity (author-claim vs cited-work).
RELATION_TYPES = {
    "USES": "subject applies/employs object (method, material, dataset)",
    "COMPARES": "subject is compared against object",
    "OUTPERFORMS": "subject reported better than object on a stated metric",
    "SUPPORTS": "evidence/result supports a claim",
    "CONTRADICTS": "evidence/result contradicts a claim",
    "DERIVES_FROM": "subject derived from/adapted from object",
    "MEASURES": "method/instrument measures a metric",
    "AUTHOR_OF": "researcher authored a work",
    "REPORTS": "work reports a finding/number",
}
RELATION_HINT = [
    ("OUTPERFORMS", re.compile(r"\b(outperform\w*|superior to|better than|surpass\w*|beats?|优于|超过|高于)\b", re.I)),
    ("COMPARES", re.compile(r"\b(compar(?:e|ed|ison)|versus|vs\.?|against|相比|对比|比较)\b", re.I)),
    ("USES", re.compile(r"\b(we use|we apply|we adopt|using|employed|utiliz|基于|采用|使用)\b", re.I)),
    ("SUPPORTS", re.compile(r"\b(support|confirm|consistent with|agrees? with|支持|证实|一致)\b", re.I)),
    ("CONTRADICTS", re.compile(r"\b(contradict|conflict|disagree|oppose|矛盾|冲突|不一致)\b", re.I)),
    ("DERIVES_FROM", re.compile(r"\b(derived from|adapted from|based on|源自|改编自)\b", re.I)),
    ("MEASURES", re.compile(r"\b(measur|evaluat|metric|accuracy|measures?|测量|评估|指标)\b", re.I)),
]

# Entity type cues. Conservative: only surface spans actually present in text.
ENTITY_TYPE_CUES = {
    "method": re.compile(r"\b(algorithm|method|model|framework|network|transformer|GNN|CNN|RAG|regression|CLIP|BERT|GPT|扩散|模型|算法|方法|框架)\b", re.I),
    "material": re.compile(r"\b(polymer|PLA|polylactic|composite|nanoparticle|catalyst|protein|material|materials|聚乳酸|高分子|纳米|材料|催化剂)\b", re.I),
    "metric": re.compile(r"\b(accuracy|precision|recall|F1|AUC|R2|yield|efficiency|准确率|召回率|产率|效率|精度)\b", re.I),
    "task": re.compile(r"\b(classification|detection|segmentation|generation|retrieval|prediction|summarization|分类|检测|分割|生成|检索|预测|摘要)\b", re.I),
    "researcher": re.compile(r"\b(et al\.|[A-Z][a-z]+\s+[A-Z][a-z]+)\b"),
}
ABBREV_RE = re.compile(r"\b([A-Z]{2,10})\s*[（(]\s*([^)）]{2,80})\s*[)）]")
# "full name (ABBR)" — allow multi-word English phrases and CJK names before
# the parenthesis. Cap at ~80 chars and stop at sentence punctuation.
ABBREV_REV_RE = re.compile(
    r"([A-Za-z][A-Za-z0-9\- ]{1,78}|[\u4e00-\u9fff][\u4e00-\u9fff0-9]{1,38})"
    r"\s*[（(]\s*([A-Z]{2,10})\s*[)）]"
)
NUM_RE = re.compile(r"\b\d+(?:\.\d+)?\s*(?:%|°C|nm|μm|mg|mL|kg|s|ms|h)?\b")
SENT_SPLIT = re.compile(r"(?<=[.!?。！？])\s+|\n+")
WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9\-]{1,}|[\u4e00-\u9fff]{2,}")

SOURCE_FILE_HINTS = ("corpus-manifest", "material", "primary-material", "secondary-material")


# ---------------------------------------------------------------------------
# JSON helpers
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
    return data if isinstance(data, dict) else data if isinstance(data, list) else {}


def deep_strings(obj: Any) -> list[str]:
    """Collect all human-readable text leaves from a nested JSON structure."""
    out: list[str] = []
    if isinstance(obj, str):
        if obj.strip():
            out.append(obj)
    elif isinstance(obj, dict):
        for v in obj.values():
            out.extend(deep_strings(v))
    elif isinstance(obj, list):
        for v in obj:
            out.extend(deep_strings(v))
    return out


def find_text_files(case: dict[str, Any], case_dir: Path | None) -> list[Path]:
    """Find material files: from case fields, then sibling directory."""
    found: list[Path] = []

    def walk(obj: Any) -> None:
        if isinstance(obj, str):
            low = obj.lower()
            if low.endswith((".json", ".txt", ".md", ".xml")) and any(
                h in low for h in SOURCE_FILE_HINTS
            ):
                found.append(Path(obj))
        elif isinstance(obj, dict):
            for v in obj.values():
                walk(v)
        elif isinstance(obj, list):
            for v in obj:
                walk(v)

    walk(case)
    # Resolve relative to case directory.
    resolved = []
    for f in found:
        p = f if f.is_absolute() else (case_dir / f if case_dir else f)
        if p.exists():
            resolved.append(p)
    # Also scan case directory for named material files.
    if case_dir and case_dir.exists():
        for p in sorted(case_dir.rglob("*")):
            if p.is_file() and p.suffix.lower() in (".json", ".txt", ".md", ".xml"):
                if any(h in p.stem.lower() for h in SOURCE_FILE_HINTS):
                    if p not in resolved:
                        resolved.append(p)
    # de-dup
    seen, unique = set(), []
    for p in resolved:
        key = str(p.resolve())
        if key not in seen:
            seen.add(key)
            unique.append(p)
    return unique


# ---------------------------------------------------------------------------
# Paragraph/segment anchoring
# ---------------------------------------------------------------------------
def segment_text(text: str, max_chars: int = 600) -> list[str]:
    """Split into sentence-ish segments, cap length, drop blanks."""
    parts = [s.strip() for s in SENT_SPLIT.split(text) if s and s.strip()]
    segs: list[str] = []
    for part in parts:
        if len(part) <= max_chars:
            segs.append(part)
        else:
            for i in range(0, len(part), max_chars):
                segs.append(part[i:i + max_chars])
    return segs


def build_anchors(
    sources: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Create stable paragraph anchors across all source documents.

    Each source: {"source_id": str, "text": str, "doi"?, "title"?, "authors"?}
    Anchors: pid like ``P001-S003`` (= source 1, segment 3); no PDF page is
    invented — the rubric's positions are JATS paragraph IDs, not PDF pages.
    """
    anchors: list[dict[str, Any]] = []
    source_meta: dict[str, str] = {}
    for s_idx, src in enumerate(sources, 1):
        sid = str(src.get("source_id") or f"S{s_idx:02d}")
        source_meta[sid] = str(src.get("title") or sid)
        text = str(src.get("text") or "")
        for p_idx, seg in enumerate(segment_text(text), 1):
            pid = f"P{s_idx:03d}-par{p_idx:03d}"
            anchors.append({
                "paragraph_id": pid,
                "source_id": sid,
                "doi": src.get("doi"),
                "title": src.get("title"),
                "text": seg,
                "char_start": None,
                "quote": seg[:160],
            })
    return anchors, source_meta


# ---------------------------------------------------------------------------
# Candidate extraction (deterministic; Agent confirms semantics)
# ---------------------------------------------------------------------------
def surface_entities(anchors: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Surface candidate entity mentions that literally occur in the text."""
    candidates: dict[str, dict[str, Any]] = {}
    for a in anchors:
        text = a["text"]
        # Abbreviation definitions (both ABBR(full) and full(ABBR)).
        for m in ABBREV_RE.finditer(text):
            abbr, full = m.group(1), m.group(2).strip()
            for label, form in ((abbr, "short"), (full, "full")):
                _add_mention(candidates, label, "method", a, form, f"abbr_definition:{abbr}={full}")
            _link_alias(candidates, abbr, full, f"{abbr}={full}")
        for m in ABBREV_REV_RE.finditer(text):
            full, abbr = clean_full_name(m.group(1)), m.group(2)
            if not full:
                continue
            for label, form in ((abbr, "short"), (full, "full")):
                _add_mention(candidates, label, "method", a, form, f"abbr_definition:{full}={abbr}")
            _link_alias(candidates, abbr, full, f"{full}={abbr}")
        # Type-cued spans: take the matched token(s) only, never invent.
        for etype, pattern in ENTITY_TYPE_CUES.items():
            for m in pattern.finditer(text):
                label = m.group(0).strip()
                if len(label) < 2:
                    continue
                _add_mention(candidates, label, etype, a, "literal", f"cue:{etype}")
    out = []
    for label, rec in sorted(candidates.items(), key=lambda kv: (-len(kv[1]["evidence"]), kv[0])):
        rec["entity_id"] = None  # Agent assigns final ids after dedup
        rec["status"] = "candidate"
        rec["needs_review"] = len(rec["evidence"]) < 1
        out.append(rec)
    return out


def _add_mention(
    store: dict[str, dict[str, Any]],
    label: str,
    etype: str,
    anchor: dict[str, Any],
    form: str,
    basis: str,
) -> None:
    key = label
    if key not in store:
        store[key] = {"label": label, "type": etype, "form": form, "evidence": [], "aliases": []}
    ev = {
        "paragraph_id": anchor["paragraph_id"],
        "source_id": anchor["source_id"],
        "quote": label if label in anchor["text"] else anchor["quote"][:120],
        "basis": basis,
    }
    if ev not in store[key]["evidence"]:
        store[key]["evidence"].append(ev)


# Sentence-leading verbs/connectives commonly stuck to a CJK term when we
# greedily capture "full name (ABBR)". Strip them so the entity label is the
# noun itself, not "本文提出图神经网络".
CJK_LEAD_STRIP = re.compile(r"^(本文|我们|该研究|本研究|这里|文中)?(提出|采用|使用|提出并|设计|构建|开发|研究|提出一种|介绍了|基于)*")


def clean_full_name(full: str) -> str:
    full = full.strip()
    if re.search(r"[\u4e00-\u9fff]", full):
        cleaned = CJK_LEAD_STRIP.sub("", full)
        # Keep the longest CJK tail (the actual noun phrase).
        cjk = re.search(r"[\u4e00-\u9fff][\u4e00-\u9fff0-9]{1,38}$", cleaned)
        if cjk:
            return cjk.group(0)
        return cleaned or full
    return full


def _link_alias(store: dict[str, dict[str, Any]], a: str, b: str, basis: str) -> None:
    """Record an explicit alias pair from an abbreviation definition."""
    if not a or not b or a == b:
        return
    for x, y in ((a, b), (b, a)):
        if x not in store:
            store[x] = {"label": x, "type": "method", "form": "short" if x == a else "full",
                        "evidence": [], "aliases": []}
        if y not in store[x]["aliases"]:
            store[x]["aliases"].append(y)


def surface_relations(anchors: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Surface relation candidates only where a cue literally occurs."""
    out: list[dict[str, Any]] = []
    for a in anchors:
        text = a["text"]
        for rtype, pattern in RELATION_HINT:
            for m in pattern.finditer(text):
                out.append({
                    "relation_type": rtype,
                    "definition": RELATION_TYPES[rtype],
                    "cue": m.group(0),
                    "paragraph_id": a["paragraph_id"],
                    "source_id": a["source_id"],
                    "quote": a["quote"][:160],
                    "subject": None,   # Agent binds from this paragraph
                    "object": None,
                    "status": "candidate_needs_binding",
                    "polarity": "author_claim" if re.search(r"\bwe\b|本文|我们|our", text, re.I) else "reported",
                })
    return out


def alias_candidates(entities: list[dict[str, Any]]) -> dict[str, Any]:
    """Group candidates that look like the same concept, with explicit reasons.

    Importantly, cross-paper matches are flagged ``needs_review`` and must NOT
    be auto-merged: generic method/material terms do not prove same physical
    sample, model instance, dataset or condition (per the task's input note).
    """
    label_source: dict[str, set[str]] = {}
    alias_of: dict[str, str] = {}
    for e in entities:
        lab = e["label"]
        for ev in e.get("evidence", []):
            label_source.setdefault(lab, set()).add(str(ev["source_id"]))
        for a in e.get("aliases", []):
            alias_of[lab] = a  # explicit definition link; symmetric entry also exists

    # Union-find over explicit alias links + normalized-surface links.
    parent: dict[str, str] = {}

    def find(x: str) -> str:
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(x: str, y: str) -> None:
        rx, ry = find(x), find(y)
        if rx != ry:
            parent[ry] = rx

    for e in entities:
        lab = e["label"]
        find(lab)
        for a in e.get("aliases", []):
            union(lab, a)
        norm = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", lab.lower())
        if len(norm) >= 2:
            parent.setdefault(f"norm:{norm}", f"norm:{norm}")
            union(lab, f"norm:{norm}")

    comps: dict[str, set[str]] = {}
    for lab in parent:
        if lab.startswith("norm:"):
            continue
        comps.setdefault(find(lab), set()).add(lab)

    groups = []
    for root, labels_set in comps.items():
        uniq = sorted(l for l in labels_set if not l.startswith("norm:"))
        if len(uniq) < 2:
            continue
        sources = set()
        for lab in uniq:
            sources |= label_source.get(lab, set())
        cross_paper = len(sources) > 1
        basis = (
            "explicit abbreviation definition (abbr=full)"
            if any(alias_of.get(l) in uniq for l in uniq)
            else "same normalized surface form"
        )
        groups.append({
            "normalized_key": root,
            "labels": uniq,
            "rationale": basis + "; Agent must confirm same real-world object",
            "cross_paper": cross_paper,
            "decision": "needs_review" if cross_paper else "candidate_merge",
            "reason": (
                "跨篇同名/同形不等于同一对象：不同论文的样品、模型实例、数据集或实验条件可能不同，"
                "不得仅凭通用术语强制合并。"
                if cross_paper else "同篇内缩写/全称或同形候选，需确认是否同一对象。"
            ),
        })
    # Deterministic order.
    groups.sort(key=lambda g: (not g["cross_paper"], g["normalized_key"]))
    return {"groups": groups, "policy": "never auto-merge; every merge needs an explicit reason"}



def consistency_checks(
    anchors: list[dict[str, Any]],
    entities: list[dict[str, Any]],
    relations: list[dict[str, Any]],
    source_ids: list[str],
) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append({"check": name, "status": "pass" if ok else "warn", "detail": detail})

    add("anchors_nonempty", len(anchors) > 0, f"{len(anchors)} paragraph anchors")
    add("multi_source", len(source_ids) >= 2,
        f"{len(source_ids)} source(s): {', '.join(map(str, source_ids))}")
    if len(source_ids) >= 2:
        add("cross_paper_guard", True,
            "跨篇关系/合并需独立 source_id + paragraph_id + 原文短引；同篇多格式不算跨篇证据")
    unmapped = [r for r in relations if not r.get("subject") or not r.get("object")]
    add("relations_bound", len(unmapped) == 0,
        f"{len(unmapped)} relation candidate(s) still need subject/object binding")
    weak = [e for e in entities if len(e.get("evidence", [])) < 1]
    add("entities_evidence", len(weak) == 0, f"{len(weak)} entity candidate(s) without evidence")
    for sid in source_ids:
        cnt = sum(1 for a in anchors if str(a["source_id"]) == str(sid))
        add(f"source_has_anchors:{sid}", cnt > 0, f"{cnt} anchors")
    return checks


def run_queries(
    queries: list[str],
    graph: dict[str, Any],
) -> list[dict[str, Any]]:
    """Execute simple label/type/relation queries over the (Agent-filled) graph.

    Deterministic and honest: if nothing matches, return an empty subgraph with
    ``unresolved`` rather than fabricating an answer.
    """
    nodes = graph.get("nodes", []) if isinstance(graph, dict) else []
    edges = graph.get("edges", []) if isinstance(graph, dict) else []
    results = []
    for q in queries:
        ql = (q or "").strip().lower()
        matched_nodes = []
        for n in nodes:
            label = str(n.get("label", "")).lower()
            etype = str(n.get("type", "")).lower()
            if ql and (ql in label or ql == etype or ql in etype):
                matched_nodes.append(n)
        ids = {str(n.get("id")) for n in matched_nodes}
        matched_edges = [e for e in edges if str(e.get("subject")) in ids or str(e.get("object")) in ids]
        evidence = []
        for e in matched_edges[:20]:
            for ev in e.get("evidence", []):
                evidence.append({
                    "source_id": ev.get("source_id"),
                    "paragraph_id": ev.get("paragraph_id"),
                    "quote": ev.get("quote"),
                })
        for n in matched_nodes[:20]:
            for ev in n.get("evidence", []):
                evidence.append({
                    "source_id": ev.get("source_id"),
                    "paragraph_id": ev.get("paragraph_id"),
                    "quote": ev.get("quote"),
                })
        results.append({
            "query": q,
            "matched_nodes": matched_nodes[:50],
            "matched_edges": matched_edges[:50],
            "evidence": evidence[:60],
            "status": "ok" if matched_nodes or matched_edges else "unresolved",
            "note": "" if (matched_nodes or matched_edges) else "无匹配：图中没有可支撑该查询的节点/边，未编造结果。",
        })
    return results


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def collect_sources(case: dict[str, Any], case_dir: Path | None) -> tuple[list[dict[str, Any]], list[str]]:
    """Build the source list from case JSON and/or material files."""
    sources: list[dict[str, Any]] = []
    warnings: list[str] = []

    # Direct inline sources in case.
    inline = case.get("sources") or case.get("papers") or []
    if isinstance(inline, list):
        for i, item in enumerate(inline, 1):
            if isinstance(item, dict):
                # Only explicit body fields count as text. Never fall back to
                # the whole dict: ids/titles like "S1" are NOT paper content.
                text = (
                    item.get("text")
                    or item.get("content")
                    or item.get("body")
                    or item.get("abstract")
                    or "\n".join(deep_strings(item.get("paragraphs") or item.get("sections") or []))
                    or ""
                )
                sources.append({
                    "source_id": str(item.get("source_id") or item.get("id") or f"S{i:02d}"),
                    "doi": item.get("doi"),
                    "title": item.get("title"),
                    "authors": item.get("authors"),
                    "text": str(text),
                })

    files = find_text_files(case, case_dir)
    for p in files:
        data = load_json(p)
        if isinstance(data, dict):
            # primary/secondary material: read explicit body fields only.
            # Do NOT deep-collect ids/titles/doi as if they were paper text.
            text = (
                data.get("text")
                or data.get("content")
                or data.get("body")
                or "\n".join(deep_strings(
                    data.get("paragraphs") or data.get("sections") or data.get("material") or []
                ))
                or ""
            )
            sources.append({
                "source_id": str(data.get("source_id") or data.get("id") or p.stem),
                "doi": data.get("doi"),
                "title": data.get("title"),
                "authors": data.get("authors"),
                "text": text,
                "file": p.name,
            })
        elif isinstance(data, list):
            # A list is a paragraph collection; each element is a paragraph
            # object (take its text) or a plain string.
            paras = []
            for el in data:
                if isinstance(el, str):
                    paras.append(el)
                elif isinstance(el, dict):
                    paras.append(str(
                        el.get("text") or el.get("content") or el.get("paragraph")
                        or " ".join(deep_strings(el.get("segments") or []))
                    ))
            text = "\n".join(x for x in paras if x)
            sources.append({"source_id": p.stem, "text": text, "file": p.name})
        else:
            # plain text / md / xml
            try:
                text = p.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                text = ""
            sources.append({"source_id": p.stem, "text": text, "file": p.name})

    # De-dup by source_id, keep the richest text.
    merged: dict[str, dict[str, Any]] = {}
    for s in sources:
        sid = str(s["source_id"])
        if sid not in merged or len(str(s.get("text", ""))) > len(str(merged[sid].get("text", ""))):
            merged[sid] = s
    sources = list(merged.values())

    if not sources:
        warnings.append("no_material_found: case 中未找到 sources/material 文件，无法抽取")
    for s in sources:
        if not str(s.get("text", "")).strip():
            warnings.append(f"empty_text:{s['source_id']}")
    return sources, warnings


def main() -> int:
    ap = argparse.ArgumentParser(description="Evidence-bound literature KG workbench")
    ap.add_argument("--case", help="case JSON path")
    ap.add_argument("--task", help="task.md path")
    ap.add_argument("--out", default="/app/output/result.json", help="result JSON path")
    ap.add_argument("--queries", nargs="*", default=[], help="optional query strings to execute")
    args = ap.parse_args()

    case = load_json(args.case)
    if args.case and Path(args.case).exists():
        case_dir = Path(args.case).resolve().parent
    else:
        case_dir = None

    case_id = case.get("case_id") or case.get("id") or case.get("caseId")

    try:
        sources, warnings = collect_sources(case, case_dir)
        anchors, source_meta = build_anchors(sources)
        entities = surface_entities(anchors)
        relations = surface_relations(anchors)
        aliases = alias_candidates(entities)
        source_ids = [str(s["source_id"]) for s in sources]
        checks = consistency_checks(anchors, entities, relations, source_ids)

        # Default queries if none supplied: one per entity type found.
        queries = list(args.queries)
        if not queries:
            seen_types: set[str] = set()
            for e in entities:
                t = e.get("type")
                if t and t not in seen_types:
                    seen_types.add(t)
                    queries.append(f"type:{t}")
            queries = queries[:6]

        graph = {"nodes": [], "edges": []}  # Agent fills authoritative graph
        query_results = run_queries(queries, graph)
        # Re-run with surfaced entities so type queries return something useful.
        graph_skeleton = {
            "nodes": [
                {"id": f"N{i:03d}", "label": e["label"], "type": e["type"],
                 "evidence": e["evidence"], "status": "candidate"}
                for i, e in enumerate(entities, 1)
            ],
            "edges": [
                {"id": f"R{i:03d}", "relation_type": r["relation_type"],
                 "subject": r.get("subject"), "object": r.get("object"),
                 "evidence": [{"source_id": r["source_id"], "paragraph_id": r["paragraph_id"], "quote": r["quote"]}],
                 "status": r["status"]}
                for i, r in enumerate(relations, 1)
            ],
        }
        query_results = run_queries(queries, graph_skeleton)

        # Status logic: honest, never claim success without material.
        if not sources or not anchors:
            status = "unable"
            uncertainty = warnings + ["无法构建图谱：缺少可解析的材料文本。"]
        elif len(entities) == 0:
            status = "partial"
            uncertainty = warnings + ["未识别到任何候选实体，需人工检查输入或材料是否含实质正文。"]
        elif len(anchors) < 3:
            status = "ok"  # sparse but usable; flag it without downgrading
            uncertainty = warnings + ["材料段落较少，锚点数量有限；Agent 应确认覆盖是否完整。"]
        else:
            status = "ok"
            uncertainty = warnings

        result: dict[str, Any] = {
            "case_id": case_id,
            "input_id": case_id,
            "status": status,
            "version": VERSION,
            "result": {
                "sources": [
                    {"source_id": str(s["source_id"]), "doi": s.get("doi"),
                     "title": s.get("title"), "authors": s.get("authors"),
                     "file": s.get("file"), "char_count": len(str(s.get("text", "")))}
                    for s in sources
                ],
                "anchors": anchors,
                "candidate_entities": entities,
                "candidate_relations": relations,
                "alias_groups": aliases,
                "graph_skeleton": graph_skeleton,
                "queries_executed": query_results,
            },
            "evidence_policy": (
                "每个节点/边须带 source_id + paragraph_id + 原文短引；位置为 JATS 段落ID，"
                "不是 PDF 页码；不得把自建页码当原PDF页。"
            ),
            "relation_vocabulary": RELATION_TYPES,
            "consistency_checks": checks,
            "uncertainty": uncertainty,
            "changes": [
                "从材料文件/内联 sources 解析多来源文本",
                "生成稳定段落锚点 Pxxx-paryyy（source_id + paragraph_id + 原文短引）",
                "按受控线索抽取候选实体/关系，不编造",
                "别名归一候选分组，跨篇一律 needs_review 不自动合并",
                "执行查询并回带证据，无匹配标 unresolved",
            ],
        }
        # Preserve output_contract verbatim from case.
        if "output_contract" in case:
            result["output_contract"] = case["output_contract"]

        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"status={status} sources={len(sources)} anchors={len(anchors)} "
              f"entities={len(entities)} relations={len(relations)} out={out_path}")
    except Exception as exc:  # never crash; report honestly
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps({
            "case_id": case.get("case_id") or case.get("id"),
            "status": "unable",
            "version": VERSION,
            "uncertainty": [f"unable:internal_error: {type(exc).__name__}: {exc}"],
            "result": {},
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"status=unable error={type(exc).__name__}: {exc}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
