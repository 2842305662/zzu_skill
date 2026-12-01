#!/usr/bin/env python3
"""Methods & experiments workbench: write it complete, accurate, reproducible.

This tool does NOT invent parameters, splits or numbers (it never fabricates
experimental facts). It turns real material (notes, config files, logs, code
snippets, data descriptions) into an auditable methods-section skeleton:

  1. Six required elements: steps, experimental setup, parameters, dataset &
     split, baselines/controls, reproducibility & limitations. Each element
     gets slots; missing ones are marked missing, never filled with guesses.
  2. Parameter table with provenance: name / value / unit / scope / source
     (config file, log, or author-confirmation-needed). Values are extracted
     only from real text with an explicit name=value (or key: value) pattern.
  3. Number alignment: numeric claims in the prose are checked against the
     parameter table; mismatches and prose-only numbers are flagged.
  4. Reproduction checklist: code version, environment, seed, commands, data
     access — present or missing, with the exact gap named.
  5. Gap questions: a concrete follow-up question for every missing/unclear
     element, so the author can be asked instead of the Agent inventing.
  6. Honest state machine; exit code always 0; output_contract preserved.

Design contract: deterministic skeleton + alignment checks only. Semantic
writing is the calling Agent's job. exit 0; state in result.json.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

VERSION = "1.0.0"

# ---------------------------------------------------------------------------
# Vocabularies
# ---------------------------------------------------------------------------
_PATH_RE = re.compile(r"(?:\.?\.?/|[\w]\:[\\/])?[\w\-./\\ ]+\.(?:yaml|yml|json|toml|ini|cfg|conf|txt|md|log|py|csv|tsv)", re.I)
SENT_SPLIT = re.compile(r"(?<=[.!?。！？])\s+|\n+")

ELEMENTS = {
    "steps": re.compile(r"\b(step|procedure|pipeline|first|then|finally|algorithm|流程|步骤|首先|然后|最后)\b", re.I),
    "setup": re.compile(r"\b(hardware|gpu|cpu|environment|software|version|python|pytorch|tensorflow|seed|硬件|环境|版本|显卡|随机种子)\b", re.I),
    "parameters": re.compile(r"\b(parameter|hyperparameter|learning rate|batch size|epoch|lr|epochs|参数|学习率|批大小|轮数)\b", re.I),
    "dataset": re.compile(r"\b(dataset|data|train|val|test|split|preprocess|数据集|训练|验证|测试|划分|预处理)\b", re.I),
    "baseline": re.compile(r"\b(baseline|compare|control|ablation|指标|基线|对照|消融|对比)\b", re.I),
    "reproducibility": re.compile(r"\b(reproduc|code|command|seed|checkpoint|复现|代码|命令|种子|权重)\b", re.I),
}
ELEMENT_LABEL = {
    "steps": "方法步骤", "setup": "实验设置", "parameters": "参数",
    "dataset": "数据集与划分", "baseline": "对照实验", "reproducibility": "可复现性与限制",
}
GAP_CUES = re.compile(r"\b(unclear|unknown|not\s+specified|tbd|missing|uncertain|待定|未说明|未知|缺失|待确认)\b", re.I)

# name = value  (config/log style) and Chinese "参数名：值"
KV_RE = re.compile(r"\b([A-Za-z][\w.\-]{1,40}|[\u4e00-\u9fff]{2,12})\s*[:=]\s*"
                   r"(?:\"([^\"]*)\"|'([^']*)'|([^\s,;]+))")
NUM_RE = re.compile(r"(?<![\w])\d+(?:\.\d+)?(?:[eE][+-]?\d+)?")
UNIT_RE = re.compile(r"\b(?:s|ms|min|h|epochs?|steps?|Gbp|MB|GB|%|°C|nm|kg|mg|mL|K)\b", re.I)

# Source classification by file extension / filename.
CONFIG_EXT = {".yaml", ".yml", ".json", ".toml", ".ini", ".cfg", ".conf"}
LOG_EXT = {".log", ".txt"}
CODE_EXT = {".py", ".ipynb"}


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


def discover_files(case: dict[str, Any], case_dir: Path | None) -> list[Path]:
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


def classify_source(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in CONFIG_EXT:
        return "config_file"
    if ext in LOG_EXT:
        return "log_file"
    if ext in CODE_EXT:
        return "code_snippet"
    if ext in {".csv", ".tsv"}:
        return "data_description"
    return "text_material"


# ---------------------------------------------------------------------------
# Parameter extraction
# ---------------------------------------------------------------------------
def extract_params(text: str, source: str) -> list[dict[str, Any]]:
    params: list[dict[str, Any]] = []
    seen: set[str] = set()
    for m in KV_RE.finditer(text):
        name = m.group(1).strip()
        val = (m.group(2) or m.group(3) or m.group(4) or "").strip()
        if not name or not val or len(name) > 40:
            continue
        # Skip URLs / prose lines / code assignments to long expressions.
        if any(x in name.lower() for x in ("http", "www", "def ", "class ", "import ")):
            continue
        key = name.lower()
        if key in seen:
            continue
        seen.add(key)
        num = NUM_RE.search(val)
        unit = UNIT_RE.search(val)
        params.append({
            "param_id": f"P{len(params) + 1:03d}",
            "name": name,
            "value": val,
            "numeric": num.group(0) if num else "",
            "unit": unit.group(0) if unit else "",
            "scope": "",  # Agent fills: train/eval/preprocess/...
            "source": source,
            "source_status": "extracted",  # vs author_confirmation_needed
        })
    return params


def param_table(params: list[dict[str, Any]]) -> dict[str, Any]:
    no_source = [p["param_id"] for p in params if not p.get("source")]
    no_unit_num = [p["param_id"] for p in params if p.get("numeric") and not p.get("unit")]
    return {"params": params, "count": len(params),
            "need_unit": no_unit_num, "need_source_confirm": no_source}


def check_alignment(prose: str, params: list[dict[str, Any]]) -> dict[str, Any]:
    """Numeric claims in prose vs parameter table values.

    Software version tokens (Python 3.10, PyTorch 2.0) are not experimental
    parameters and are excluded so they don't trigger false gap questions.
    """
    table_nums = {p["numeric"] for p in params if p.get("numeric")}
    # Mask "<software> X.Y..." version tokens before scanning for prose numbers.
    masked = re.sub(
        r"\b(?:Python|PyTorch|TensorFlow|CUDA|numpy|scikit-learn|version|v)\s*"
        r"v?\d+(?:\.\d+)+(?:\.\d+)?", "", prose, flags=re.I)
    prose_nums = set(NUM_RE.findall(masked))
    matched = sorted(prose_nums & table_nums)
    prose_only = sorted(prose_nums - table_nums)
    return {"matched_values": matched, "prose_only_values": prose_only,
            "note": "prose_only values appear in text but not in extracted parameter table; "
                    "verify against config/log or mark author-confirmation-needed"}


# ---------------------------------------------------------------------------
# Element slots
# ---------------------------------------------------------------------------
def split_sentences(text: str) -> list[str]:
    return [s.strip() for s in SENT_SPLIT.split(text) if s.strip()]


def build_elements(text: str) -> dict[str, Any]:
    sents = split_sentences(text)
    slots: dict[str, Any] = {}
    for elem, pat in ELEMENTS.items():
        hits = [{"sent": s, "gap_cue": bool(GAP_CUES.search(s))}
                for s in sents if pat.search(s)]
        slots[elem] = {
            "label": ELEMENT_LABEL[elem],
            "status": "covered" if hits else "missing",
            "evidence_sentences": hits[:8],
            "draft": "",  # Agent fills
        }
    return {"elements": slots, "sentence_count": len(sents),
            "missing": [e for e, v in slots.items() if v["status"] == "missing"]}


def reproduction_check(text: str, params: list[dict[str, Any]], files: list[Path]) -> dict[str, Any]:
    items = {
        "code_version": bool(re.search(
            r"\b(git|commit|version|v?\d+\.\d+(?:\.\d+)?|代码版本|版本)\b|github\.com/[\w./-]+", text, re.I)),
        "environment": bool(re.search(r"\b(python|pytorch|tensorflow|cuda|environment|环境)\b", text, re.I)),
        "seed": any("seed" in p["name"].lower() or "种子" in p["name"] for p in params)
                or bool(re.search(r"\b(seed|随机种子)\b", text, re.I)),
        "commands": bool(re.search(
            r"\b(python\s+\w+\.py|bash\s+\w+|command|命令|运行|github\.com/[\w./-]+)\b", text, re.I)
            or "github.com/" in text),
        "data_access": bool(re.search(r"\b(download|dataset|url|data\s+access|数据获取|下载)\b", text, re.I)),
    }
    checklist = [{"item": k, "status": "present" if v else "missing"} for k, v in items.items()]
    missing = [k for k, v in items.items() if not v]
    return {"checklist": checklist, "missing": missing,
            "related_files": [f.name for f in files]}


def build_questions(elements: dict[str, Any], rep: dict[str, Any],
                    align: dict[str, Any]) -> list[dict[str, Any]]:
    qs: list[dict[str, Any]] = []
    for elem in elements.get("missing", []):
        qs.append({"q_id": f"Q{len(qs) + 1:03d}", "type": "missing_element",
                   "question": f"请补充{ELEMENT_LABEL[elem]}的具体内容或指出材料来源。"})
    for item in rep.get("missing", []):
        qs.append({"q_id": f"Q{len(qs) + 1:03d}", "type": "reproducibility",
                   "question": f"复现清单缺少 {item}，请提供该信息或标注为未说明。"})
    if align.get("prose_only_values"):
        qs.append({"q_id": f"Q{len(qs) + 1:03d}", "type": "unaligned_number",
                   "question": f"正文数值 {', '.join(align['prose_only_values'][:8])} 未在参数表中找到来源，请核对或补充。"})
    if not qs:
        qs.append({"q_id": "Q001", "type": "none",
                   "question": "未发现必须追问的缺口；仍需 Agent 复核要素准确性。"})
    return qs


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
    case_id = args.case_id or case.get("case_id") or case.get("id") or "unknown"
    contract = case.get("output_contract")
    files = discover_files(case, cdir)

    # Gather material: case text fields + referenced text-like files.
    parts: list[str] = []
    for key in ("manuscript", "draft", "text", "content", "methods", "experiments",
                "notes", "正文", "方法", "实验"):
        v = case.get(key)
        if isinstance(v, str):
            parts.append(v)
        elif isinstance(v, list):
            parts.extend(str(x) for x in v if isinstance(x, str))
    file_materials: list[tuple[Path, str]] = []
    for f in files:
        t = read_text(f)
        if t:
            file_materials.append((f, t))
            parts.append(t)
    text = "\n".join(parts)

    params: list[dict[str, Any]] = []
    # Parameters from structured case fields first (authoritative).
    for key in ("parameters", "params", "hyperparameters", "config"):
        v = case.get(key)
        if isinstance(v, dict):
            for k, val in v.items():
                params.append({"param_id": f"P{len(params) + 1:03d}", "name": str(k),
                               "value": str(val), "numeric": (NUM_RE.search(str(val)).group(0) if NUM_RE.search(str(val)) else ""),
                               "unit": (UNIT_RE.search(str(val)).group(0) if UNIT_RE.search(str(val)) else ""),
                               "scope": "", "source": f"case:{key}", "source_status": "extracted"})
        elif isinstance(v, list):
            for it in v:
                if isinstance(it, dict):
                    params.append({"param_id": f"P{len(params) + 1:03d}",
                                   "name": str(it.get("name") or it.get("key") or ""),
                                   "value": str(it.get("value") or ""),
                                   "numeric": str(it.get("numeric") or ""),
                                   "unit": str(it.get("unit") or ""),
                                   "scope": str(it.get("scope") or ""),
                                   "source": str(it.get("source") or f"case:{key}"),
                                   "source_status": "extracted"})
    # Parameters from files (config/log/code) with provenance.
    for f, t in file_materials:
        params.extend(extract_params(t, f"file:{f.name} ({classify_source(f)})"))
    # Parameters from case text fields.
    for key in ("manuscript", "notes", "text", "methods"):
        v = case.get(key)
        if isinstance(v, str):
            params.extend(extract_params(v, f"case:{key}"))

    # Dedup by (name, value).
    seen: set[tuple[str, str]] = set()
    uniq: list[dict[str, Any]] = []
    for p in params:
        k = (p["name"].lower(), p["value"].lower())
        if k in seen:
            continue
        seen.add(k)
        uniq.append(p)

    ptable = param_table(uniq)
    align = check_alignment(text, uniq)
    elements = build_elements(text)
    rep = reproduction_check(text, uniq, files)
    questions = build_questions(elements, rep, align)

    uncertainty: list[str] = []
    if not text.strip():
        uncertainty.append("no_material_text_found")
    if not files:
        uncertainty.append("no_material_files_found")
    status = "partial" if not text.strip() else "ready_for_drafting"

    result: dict[str, Any] = {
        "case_id": case_id,
        "input_id": case.get("input_id") or case_id,
        "status": status,
        "engine": {"name": "methods-experiments-workbench", "version": VERSION},
        "result": {
            "elements": elements,
            "parameter_table": ptable,
            "number_alignment": align,
            "reproduction_checklist": rep,
            "gap_questions": questions,
            "material_files": [{"name": f.name, "source_type": classify_source(f)} for f in files],
            "sections": ["steps", "setup", "parameters", "dataset", "baseline", "reproducibility"],
        },
        "evidence": [{"param_id": p["param_id"], "name": p["name"],
                      "value": p["value"], "source": p["source"]} for p in uniq],
        "uncertainty": uncertainty,
        "changes": [
            "elements: six required sections with evidence sentences; missing marked",
            "parameters: name/value/unit/scope/source extracted from real material",
            "alignment: prose numbers checked against parameter table",
            "reproduction: code/env/seed/command/data-access checklist",
            "questions: concrete follow-ups for every gap",
        ],
        "note": "This is a METHODS SKELETON, not drafted prose. Agent must fill each element's "
                "draft from real material; never invent parameters, splits or numbers. Gaps "
                "must be asked, not filled with guesses.",
    }
    if isinstance(contract, dict):
        result.update(contract)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"status": status, "params": len(uniq),
                      "missing_elements": len(elements["missing"]),
                      "questions": len(questions), "case_id": case_id, "out": str(out)},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
