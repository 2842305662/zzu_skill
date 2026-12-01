# 最小调用示例（示意输出，非真实案例结果）

## 输入 case.json

```json
{
  "case_id": "demo-latex",
  "source": "\\documentclass{article}\n\\begin{document}\nSee \\ref{sec:x}.\n\\end{document}",
  "output_contract": {"schema": "tex1"}
}
```

## 调用

```bash
python scripts/latex_workbench.py --case case.json --phase check --out result.json
```

## 示意输出（check，节选）

```json
{
  "case_id": "demo-latex",
  "status": "needs_fix",
  "schema": "tex1",
  "result": {
    "issue_counts": {"errors": 1, "warnings": 5, "info": 0},
    "issues": [
      {"severity": "error", "type": "undefined_reference",
       "key": "sec:x", "files": ["case:source"],
       "detail": "\\ref{sec:x} 无对应 \\label"}
    ],
    "template_checks": {
      "checks": {"documentclass": true, "document_env": true, "title": false,
                 "author": false, "abstract": false, "bibliography": false},
      "missing": ["title", "author", "abstract", "bibliography"]
    },
    "reproducibility": {
      "packages": [], "suggested_compile_command": "pdflatex -> bibtex/biber -> pdflatex x2",
      "suggested_passes": 1
    }
  },
  "uncertainty": ["static checks only; no compilation claimed"]
}
```

注意：`\ref{sec:x}` 没有 `\label` 被精确定位为 error；模板必填项缺失被列出；状态 `needs_fix`，且明确"未宣称编译"。

## 编译后诊断（示意）

真实编译产生 `compile.log` 后：

```bash
python scripts/latex_workbench.py --case case.json --phase diagnose --log compile.log --out result.json
```

若日志含 `main.tex:12: Undefined control sequence.`：

```json
{
  "status": "diagnosed",
  "result": {
    "diagnosis": {
      "errors": [{"file": "main.tex", "line": "12", "type": "undefined_command",
                  "message": "Undefined control sequence.",
                  "root_cause_hint": "命令未定义：检查拼写或加载对应宏包"}],
      "error_type_counts": {"undefined_command": 1}
    }
  }
}
```

> 以上输出均为示意，真实结果由平台固定案例与真实编译日志产生。
