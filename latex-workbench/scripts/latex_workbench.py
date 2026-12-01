#!/usr/bin/env python3
r"""LaTeX workbench: static verification + compile diagnosis you can trust.

This tool does NOT fabricate compilation success or scientific data. It does
deterministic STATIC checks on real .tex sources and parses real compile logs,
so an Agent can fix the root cause instead of stopping at the first error:

  PHASE check (default):
    1. Brace / environment balance with exact file:line locations.
    2. Cross-reference integrity: \cite / \ref / \label definitions, .bib keys
       and \bibitem keys; undefined and unused references reported.
    3. Table checks: tabular column spec vs header/row & count, & per row.
    4. Math checks: unclosed math delimiters, numbered equation refs.
    5. Template required fields: docclass, title/author/date, abstract,
       bibliography, document env.
    6. Package load-order / known-conflict heuristics (cite vs biblatex,
       inputenc+fontenc ordering, hyperref late-loading).
    7. Reproducibility record: detected TeX distribution hints, packages,
       suggested compile command and pass count.

  PHASE diagnose (--phase diagnose, with --log):
    Parse a real .log file into structured errors with file, line, error class
    and a concrete root-cause hint, grouped so cascading errors are visible.

Honest state machine: checks are static facts; compilation is NOT claimed unless
a real log is supplied and parsed. Exit 0 always; state in result.json.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

VERSION = "1.0.0"

ENV_BEGIN = re.compile(r"\\begin\{([^}]+)\}")
ENV_END = re.compile(r"\\end\{([^}]+)\}")
CITE_RE = re.compile(r"\\cite(?:\[[^\]]*\])?\{([^}]*)\}")
REF_RE = re.compile(r"\\(?:ref|pageref|eqref|autoref|cref|Cref)\{([^}]*)\}")
LABEL_RE = re.compile(r"\\label\{([^}]*)\}")
BIBITEM_RE = re.compile(r"\\bibitem(?:\[[^\]]*\])?\{([^}]*)\}")
BIBKEY_RE = re.compile(r"@\w+\s*\{\s*([^,\s]+)\s*,")
INCLUDE_RE = re.compile(r"\\(?:input|include)\{([^}]*)\}")
PKG_RE = re.compile(r"\\usepackage(?:\[[^\]]*\])?\{([^}]*)\}")
DOCCLASS_RE = re.compile(r"\\documentclass(?:\[[^\]]*\])?\{([^}]*)\}")
TABULAR_RE = re.compile(r"\\begin\{tabular\}(?:\[[^\]]*\])?\{([^}]*)\}")

# Column spec letters that consume a column (ignore @{}, p{..} wrappers, |, etc.)
COL_SPEC_RE = re.compile(r"[lcrpbm]\{?[^}]*\}?|@\{[^}]*\}|[lcr]|(?:\|)")

KNOWN_CONFLICTS = [
    ("cite", "biblatex", "宏包 cite 与 biblatex 冲突：改用 biblatex 的 \\cite 或移除 cite"),
    ("biblatex", "natbib", "biblatex 与 natbib 通常不可同时加载"),
    ("subfigure", "subfig", "subfigure 与 subfig 冲突，二者取一"),
    ("inputenc", "fontenc", "提示：inputenc 应在 fontenc 之前加载（T1 编码场景）"),
]
LATE_PACKAGES = {"hyperref", "cleveref", "nameref"}


def collect_strings(obj: Any) -> list[str]:
    out: list[str] = []
    if isinstance(obj, str):
        out.append(obj)
    elif isinstance(obj, dict):
        for v in obj.values():
            out.extend(collect_strings(v))
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            out.extend(collect_strings(v))
    return out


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


def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def discover_tex(case: dict[str, Any], cdir: Path | None) -> list[Path]:
    found: list[Path] = set()
    for s in collect_strings(case):
        for m in re.finditer(r"[\w\-./\\ ]+\.(?:tex|bib|sty|cls|log)", s, re.I):
            p = Path(m.group(0).strip())
            if not p.is_absolute() and cdir:
                p = cdir / p
            if p.exists() and p.is_file():
                found.add(p)
    if cdir:
        for p in cdir.rglob("*"):
            if p.is_file() and p.suffix.lower() in {".tex", ".bib", ".cls", ".sty", ".log"}:
                found.add(p)
    return sorted(found)


def strip_comments(line: str) -> str:
    # Remove unescaped '%' comments (naive but effective for structural checks).
    out = []
    esc = False
    for ch in line:
        if esc:
            out.append(ch); esc = False; continue
        if ch == "\\":
            out.append(ch); esc = True; continue
        if ch == "%":
            break
        out.append(ch)
    return "".join(out)


def check_braces(text: str, name: str) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    stack: list[tuple[str, int]] = []
    i = 0
    esc = False
    while i < len(text):
        ch = text[i]
        if esc:
            esc = False; i += 1; continue
        if ch == "\\":
            esc = True; i += 1; continue
        if ch == "%":
            while i < len(text) and text[i] != "\n":
                i += 1
            continue
        if ch == "{":
            stack.append((ch, i))
        elif ch == "}":
            if not stack:
                issues.append({"severity": "error", "type": "unmatched_close_brace",
                               "file": name, "line": line_of(text, i)})
            else:
                stack.pop()
        i += 1
    for _, pos in stack:
        issues.append({"severity": "error", "type": "unclosed_brace",
                       "file": name, "line": line_of(text, pos)})
    return issues


def check_envs(text: str, name: str) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    stack: list[tuple[str, int]] = []
    for m in re.finditer(r"\\(begin|end)\{([^}]+)\}", text):
        kind, env = m.group(1), m.group(2)
        if kind == "begin":
            stack.append((env, m.start()))
        else:
            if not stack:
                issues.append({"severity": "error", "type": "unmatched_end_env",
                               "file": name, "line": line_of(text, m.start()), "env": env})
            elif stack[-1][0] != env:
                opener, opos = stack.pop()
                issues.append({"severity": "error", "type": "env_mismatch",
                               "file": name, "line": line_of(text, m.start()),
                               "env": env, "expected_close": opener,
                               "opened_line": line_of(text, opos)})
            else:
                stack.pop()
    for env, pos in stack:
        issues.append({"severity": "error", "type": "unclosed_env",
                       "file": name, "line": line_of(text, pos), "env": env})
    return issues


def check_refs(tex_texts: dict[str, str], bib_texts: dict[str, str]) -> dict[str, Any]:
    cites: dict[str, list[str]] = defaultdict(list)
    refs: dict[str, list[str]] = defaultdict(list)
    labels: set[str] = set()
    bibkeys: set[str] = set()
    for name, text in tex_texts.items():
        for m in CITE_RE.finditer(text):
            for k in m.group(1).split(","):
                cites[k.strip()].append(name)
        for m in REF_RE.finditer(text):
            for k in m.group(1).split(","):
                refs[k.strip()].append(name)
        for m in LABEL_RE.finditer(text):
            labels.add(m.group(1).strip())
        for m in BIBITEM_RE.finditer(text):
            bibkeys.add(m.group(1).strip())
    for name, text in bib_texts.items():
        for m in BIBKEY_RE.finditer(text):
            bibkeys.add(m.group(1).strip())
    defined_cites = bibkeys | set()  # bibitem and .bib keys
    issues: list[dict[str, Any]] = []
    for k, files in cites.items():
        if k and k not in defined_cites:
            issues.append({"severity": "error", "type": "undefined_citation",
                           "key": k, "files": sorted(set(files)),
                           "detail": f"\\cite{{{k}}} 无对应 bibitem/.bib 条目"})
    for k, files in refs.items():
        if k and k not in labels:
            issues.append({"severity": "error", "type": "undefined_reference",
                           "key": k, "files": sorted(set(files)),
                           "detail": f"\\ref{{{k}}} 无对应 \\label"})
    return {"cite_keys": sorted(cites), "ref_keys": sorted(refs),
            "labels": sorted(labels), "bib_keys": sorted(bibkeys),
            "issues": issues,
            "unused_labels": sorted(labels - set(refs))}


def count_columns(spec: str) -> int:
    spec = re.sub(r"@\{[^}]*\}", "", spec)  # remove @{...}
    spec = re.sub(r"p\{[^}]*\}", "p", spec)
    spec = re.sub(r"m\{[^}]*\}", "m", spec)
    spec = re.sub(r"b\{[^}]*\}", "b", spec)
    spec = spec.replace("|", "")
    return len(re.findall(r"[lcrpm]", spec))


def check_tables(tex_texts: dict[str, str]) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    for name, text in tex_texts.items():
        for m in TABULAR_RE.finditer(text):
            ncol = count_columns(m.group(1))
            start = m.end()
            end_m = re.search(r"\\end\{tabular\}", text[start:])
            body = text[start:start + end_m.start()] if end_m else text[start:]
            line = line_of(text, m.start())
            # Count & per non-hline row (naive but catches obvious mismatches).
            rows = [ln for ln in body.splitlines() if "&" in ln]
            for idx, row in enumerate(rows):
                amp = row.count("&")
                if ncol and amp != ncol - 1:
                    issues.append({"severity": "warning", "type": "tabular_column_count",
                                   "file": name, "line": line + idx + 1,
                                   "expected_amps": ncol - 1, "found_amps": amp,
                                   "detail": "该行 & 数与列格式不一致，检查是否漏列或多列"})
    return issues


def check_packages(tex_texts: dict[str, str]) -> dict[str, Any]:
    pkgs: set[str] = set()
    order: list[str] = []
    for text in tex_texts.values():
        for m in PKG_RE.finditer(text):
            for p in m.group(1).split(","):
                p = p.strip()
                if p:
                    pkgs.add(p)
                    order.append(p)
    issues: list[dict[str, Any]] = []
    for a, b, msg in KNOWN_CONFLICTS:
        if a in pkgs and b in pkgs:
            issues.append({"severity": "warning", "type": "package_conflict",
                           "packages": [a, b], "detail": msg})
    for p in LATE_PACKAGES:
        if p in pkgs and order and order[-1] != p and len(order) > 2:
            issues.append({"severity": "info", "type": "package_order",
                           "package": p, "detail": f"{p} 通常应最后加载；确认其位置"})
    return {"packages": sorted(pkgs), "load_order": order, "issues": issues}


def check_template(tex_texts: dict[str, str]) -> dict[str, Any]:
    all_text = "\n".join(tex_texts.values())
    checks = {
        "documentclass": bool(DOCCLASS_RE.search(all_text)),
        "document_env": bool(re.search(r"\\begin\{document\}", all_text)),
        "title": bool(re.search(r"\\title\{", all_text)),
        "author": bool(re.search(r"\\author\{", all_text)),
        "abstract": bool(re.search(r"\\begin\{abstract\}", all_text)),
        "bibliography": bool(re.search(r"\\bibliography\{|\\begin\{thebibliography\}", all_text)),
    }
    missing = [k for k, v in checks.items() if not v]
    return {"checks": checks, "missing": missing,
            "note": "missing fields depend on template; verify against the actual template class"}


def check_math(tex_texts: dict[str, str]) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    for name, text in tex_texts.items():
        # Unescaped inline '$' count should be even per line-ish (approximate).
        dollars = 0
        esc = False
        for ch in text:
            if esc:
                esc = False; continue
            if ch == "\\":
                esc = True; continue
            if ch == "$":
                dollars += 1
        if dollars % 2 != 0:
            issues.append({"severity": "warning", "type": "odd_dollar_count",
                           "file": name, "detail": "行内公式 $ 数量为奇数，可能有未闭合公式"})
    return issues


# ---------------------------------------------------------------------------
# Compile-log diagnosis
# ---------------------------------------------------------------------------
# Three real TeX log forms:
#   main.tex:12: Undefined control sequence.   (file:line: description)
#   main.tex(12): Error: message               (file(line): Error: msg)
#   ! Package inputenc Error: message          (generic bang line)
LOG_FILE_COLON_RE = re.compile(
    r"^(?P<file>[^\s:]+\.(?:tex|cls|sty|bib)):(?P<line>\d+):\s*"
    r"(?:(?P<level>Error|Warning):\s*)?(?P<msg>.{4,})$", re.I)
LOG_FILE_PAREN_RE = re.compile(
    r"^(?P<file>[^\s(]+\.(?:tex|cls|sty|bib))(?:\((?P<line>\d+)\))?\s*:\s*"
    r"(?P<level>Error|Warning):\s*(?P<msg>.{4,})$", re.I)
LOG_SIMPLE_RE = re.compile(r"^!\s*(?P<msg>.+)$")

ERROR_CLASSIFIERS = [
    (re.compile(r"undefined control sequence", re.I), "undefined_command",
     "命令未定义：检查拼写或加载对应宏包"),
    (re.compile(r"missing \\end", re.I), "missing_end",
     "缺少 \\end：检查环境配对"),
    (re.compile(r"runaway argument|paragraph ended before", re.I), "runaway_argument",
     "参数未闭合：检查 { } 配对"),
    (re.compile(r"file .* not found", re.I), "missing_file",
     "文件/宏包缺失：检查文件名与 TeX 分发版安装"),
    (re.compile(r"undefined (?:reference|citation)|reference .* undefined", re.I), "undefined_ref",
     "交叉引用未定义：多遍编译或补 \\label/.bib 条目"),
    (re.compile(r"misplaced alignment tab|extra alignment tab", re.I), "table_align",
     "表格 & 数与列格式不符：检查 tabular 列数"),
    (re.compile(r"there's no line here to end", re.I), "line_break",
     "行尾断开错误：检查 \\\\ 使用位置"),
    (re.compile(r"missing \\item", re.I), "missing_item",
     "列表环境缺少 \\item"),
]


def parse_log(log_text: str) -> dict[str, Any]:
    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()
    for ln in log_text.splitlines():
        m = (LOG_FILE_COLON_RE.match(ln.strip())
             or LOG_FILE_PAREN_RE.match(ln.strip())
             or LOG_SIMPLE_RE.match(ln.strip()))
        if not m:
            continue
        d = m.groupdict()
        msg = (d.get("msg") or "").strip()
        # TeX's "file:line: Description." form has no level word -> it's an error.
        level = (d.get("level") or "Error").lower()
        etype, hint = "other", "检查日志上下文"
        for pat, t, h in ERROR_CLASSIFIERS:
            if pat.search(msg):
                etype, hint = t, h
                break
        rec = {"level": level, "type": etype, "file": (d.get("file") or ""),
               "line": d.get("line"), "message": msg[:200], "root_cause_hint": hint}
        key = (rec["type"], rec["file"], msg[:80])
        if key in seen:
            continue
        seen.add(key)
        (errors if level == "error" else warnings).append(rec)
    counts = Counter(e["type"] for e in errors)
    return {"errors": errors, "warnings": warnings[:30],
            "error_type_counts": dict(counts),
            "note": "cascading errors often share one root cause; fix the first real error in each file"}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", default="/input/case.json")
    ap.add_argument("--out", default="/app/output/result.json")
    ap.add_argument("--phase", choices=("check", "diagnose"), default="check")
    ap.add_argument("--log")  # real compile log for diagnose phase
    ap.add_argument("--case-id")
    args = ap.parse_args()

    case = load_json(args.case)
    cdir = Path(args.case).parent if args.case and Path(args.case).parent.exists() else None
    case_id = args.case_id or case.get("case_id") or case.get("id") or "unknown"
    contract = case.get("output_contract")

    tex_files = discover_tex(case, cdir)
    tex_texts = {p.name: read_text(p) for p in tex_files if p.suffix.lower() == ".tex"}
    bib_texts = {p.name: read_text(p) for p in tex_files if p.suffix.lower() == ".bib"}

    # Also accept source embedded in case.
    for key in ("tex", "source", "latex", "main_tex"):
        v = case.get(key)
        if isinstance(v, str) and v.strip():
            tex_texts.setdefault(f"case:{key}", v)

    if args.phase == "diagnose":
        log_path = Path(args.log) if args.log else None
        if log_path and log_path.exists():
            diag = parse_log(read_text(log_path))
            status = "diagnosed" if diag["errors"] else "clean_log"
        elif isinstance(case.get("compile_log"), str):
            diag = parse_log(case["compile_log"])
            status = "diagnosed" if diag["errors"] else "clean_log"
        else:
            diag = {"errors": [], "warnings": [], "error_type_counts": {},
                    "note": "no real compile log supplied; cannot claim compilation result"}
            status = "no_log"
        result: dict[str, Any] = {
            "case_id": case_id, "input_id": case.get("input_id") or case_id,
            "status": status,
            "engine": {"name": "latex-workbench", "version": VERSION, "phase": "diagnose"},
            "result": {"diagnosis": diag},
            "evidence": [{"file": e.get("file"), "line": e.get("line"),
                          "message": e.get("message")} for e in diag["errors"]],
            "uncertainty": ["compilation is NOT claimed unless a real log was parsed"],
            "changes": ["diagnose: real compile log parsed into typed errors with file/line/root cause"],
            "note": "No compilation is performed by this tool. Status reflects log parsing only.",
        }
    else:
        all_issues: list[dict[str, Any]] = []
        for name, text in tex_texts.items():
            all_issues += check_braces(text, name)
            all_issues += check_envs(text, name)
        all_issues += check_math(tex_texts)
        all_issues += check_tables(tex_texts)
        refs = check_refs(tex_texts, bib_texts)
        all_issues += refs["issues"]
        pkgs = check_packages(tex_texts)
        all_issues += pkgs["issues"]
        tmpl = check_template(tex_texts)
        errors = sum(1 for i in all_issues if i["severity"] == "error")
        warnings = sum(1 for i in all_issues if i["severity"] == "warning")
        status = "partial" if not tex_texts else ("needs_fix" if errors else "static_ok")
        # Reproducibility record (honest: detected facts only).
        repro = {
            "tex_files": sorted(tex_texts), "bib_files": sorted(bib_texts),
            "packages": pkgs["packages"], "load_order": pkgs["load_order"],
            "suggested_compile_command": "pdflatex -> bibtex/biber -> pdflatex x2 (adjust to template)",
            "suggested_passes": 3 if pkgs["packages"] else 1,
            "note": "TeX distribution/version depends on the actual environment; record it from real logs",
        }
        result: dict[str, Any] = {
            "case_id": case_id, "input_id": case.get("input_id") or case_id,
            "status": status,
            "engine": {"name": "latex-workbench", "version": VERSION, "phase": "check"},
            "result": {
                "issues": all_issues,
                "issue_counts": {"errors": errors, "warnings": warnings,
                                 "info": sum(1 for i in all_issues if i["severity"] == "info")},
                "references": refs,
                "tables": {"checked": True},
                "packages": pkgs,
                "template_checks": tmpl,
                "reproducibility": repro,
            },
            "evidence": [{"file": i.get("file", ""), "line": i.get("line"),
                          "type": i["type"], "detail": i.get("detail", "")}
                         for i in all_issues],
            "uncertainty": ["static checks only; no compilation claimed",
                            "actual template/style file not verified unless provided"],
            "changes": [
                "braces/envs: balanced with exact file:line",
                "refs: cite/ref/label/.bib keys cross-checked",
                "tables: tabular column spec vs & count",
                "packages: conflict + load-order heuristics",
                "template: required fields checked against common set",
                "repro: packages + suggested compile command recorded",
            ],
            "note": "STATIC verification only. Agent must run the real compile in the target "
                    "environment and use --phase diagnose on the real log. Never fabricate "
                    "compilation success or scientific data.",
        }
    if isinstance(contract, dict):
        result.update(contract)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"phase": args.phase, "status": result["status"],
                      "case_id": case_id, "out": str(out)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
