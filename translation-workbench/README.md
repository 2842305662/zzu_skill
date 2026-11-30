# translation-workbench — 文献翻译工作台

术语锁定 + 段落对齐 + 逐段可核验的文献翻译骨架工具。

**注意**：这是翻译工作台，不是机器翻译器。脚本产出骨架（`needs_translation`），译文由 Agent 按 SKILL.md 填写；脚本绝不编造译文。

## 文件

- `SKILL.md`：Skill 定义、触发条件、两阶段工作流、字段字典、限制。
- `scripts/translate_workbench.py`：核心脚本（PyMuPDF + 确定性抽取）。
- `example/minimal_example.md`：最小示例（示意输出）。

## 依赖

- Python 3.10+；PyMuPDF（`pip install pymupdf`）。仅文本文件，无网络请求。

## 用法

```bash
python scripts/translate_workbench.py --case case.json --out result.json
# 或直接指定 PDF
python scripts/translate_workbench.py --pdf paper.pdf --case-id demo --out result.json
```

case JSON：

```json
{"case_id": "demo-001", "input_id": "demo-001", "pdf": "/abs/path/paper.pdf"}
```

## 工作流

1. 运行脚本 → `result.json`，`status=needs_translation`。
2. 填 `result.glossary` 的 `suggested_translation` 并锁定译名。
3. 逐段填 `segments[i].translation`，遵守 `term_hits`（锁定译名）与 `protected_tokens`（逐字保留）。
4. 按 `self_check` 核对，译法依据写入 `note`。
5. 更新顶层 `status` 为 `ok` 或 `partial`。

## 输出要点

- `glossary`：术语候选（缩写/释义/重复词组）+ 出现次数。
- `segments`：稳定段号 `S001…`，每段含源文、锚点、译文槽、命中术语、保护项、自检项。
- `evidence`：段号 → cite_id / 页码 / bbox。
- `status`：`needs_translation`（骨架）/ `ok` / `partial` / `unable`。

## 自查

- 术语是否全篇同一译名（看 `locked` 与 `term_hits`）。
- 数字/单位/公式/引用/图表号是否逐字保留（看 `protected_tokens` + `self_check`）。
- 段落是否有遗漏或重复（看 `seg_id` 连续、`continues_from`）。
- 扫描件 `status=partial` + `no_text_layer`；加密 `status=unable`。

## 资源限制

提交包仅 UTF-8 文本文件；脚本单文件约 18 KB，无符号链接、无预置译文、无测试 PDF。
