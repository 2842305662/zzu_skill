# 引言与相关工作工作台 · 使用与方法说明

## 一句话

一个**引言骨架生成器**：不替你写论文，但把你手上的文献库和正文材料变成"论断—引用绑定、分组候选、空白证据、贡献锚点、覆盖核验"五张可核对的表，让基础 Agent 写出的引言立得住、分得清、说得实、对得上。

## 为什么这样设计

基础 Agent 写引言的四个真实失败：

1. 论断裸奔——"该方法表现良好"却找不到引用；
2. 相关工作逐篇摘要，没有比较维度；
3. 凭空编"研究空白"，已引文献里根本没有这个缺口；
4. 贡献夸大，正文图表里找不到对应证据。

本 Skill 把"可以程序化验证"的部分（引用绑定、分组、空白证据、贡献锚点、覆盖）做成脚本骨架，把语言组织留给 Agent，且对无证据的内容一律标注而不是编造。

## 快速开始

```bash
python scripts/intro_workbench.py --case case.json --task task.md --out result.json
```

`case.json` 关键字段：

- `references` / `bibliography` / `library`：文献库（BibTeX 字符串、RIS 字符串、JSON 数组，或文件路径）。
- `manuscript` / `background` / `related_work` / `introduction`：正文材料（字符串或段落数组）。
- `output_contract`：平台字段契约，原样保留进结果。
- `file` / `path`：可引用 `.bib`/`.ris`/`.json`/`.txt`/`.md`/`.pdf` 文件。

## 解析能力

| 文献格式 | 支持 |
|---|---|
| BibTeX | `@article{key, title=..., author=..., year=..., journal=...}` |
| RIS | `TY-/AU-/TI-/PY-/JO-/DO- ... ER-` |
| JSON | `[{title, authors, year, venue, doi, abstract}]` |
| GB7714 | `[1] 作者. 标题[J]. 期刊, 年.` |
| PDF | 可选 PyMuPDF 抽取文本后再解析 |

引用绑定：数字 `[1]` 按整数归一化（R001↔1）；作者年 `(Smith 2020)` / `Smith (2020)` 模糊匹配。

## 输出（result.json）

- `result.library`：文献记录 + `cite_id` + 来源。
- `result.claims` / `result.claim_bindings`：论断与引用绑定（`bound` / `no_citation` / `unresolved_marker`）。
- `result.related_work_groups`：problem/method/data 三轴分组候选。
- `result.gap_candidates`：空白候选 + 支撑引用 + `evidence_status`。
- `result.contribution_alignment`：贡献 + 图表锚点 + `alignment`。
- `result.coverage`：total/cited/never_cited/metadata_incomplete/unresolved_markers。
- `evidence` / `uncertainty` / `changes` / `status`。

## 状态机

| status | 含义 |
|---|---|
| `ready_for_drafting` | 四要素骨架就绪，可写引言 |
| `partial` | 文献库或正文缺失；不产出空壳 |

退出码恒为 0，真实状态在 `status`。

## 自查方法

1. `library` 条数与真实文献数一致，`cite_id` 齐全。
2. `claim_bindings` 里 `bound` 的论断确实有引用；`no_citation` 的是否该补来源。
3. `gap_candidates` 每条 `supporting_refs` 非空；`no_gap_statement_found` 时不得硬编。
4. `contribution_alignment` 每条 `anchors` 能在正文找到图表。
5. `coverage` 的 `never_cited` 与 `unresolved_markers` 已处理。
6. 重复运行两次，`result` 完全一致（确定性）。

## 适用范围与限制

- 适合：期刊论文/学位论文引言与相关工作，中英文，BibTeX/RIS/JSON/GB7714 引用。
- 不适合：非文字材料；要求凭空生成研究内容。
- 分组与空白是**候选**，需 Agent 结合领域判断确认；脚本不会替你做语义断言。
- 作者年模糊匹配基于作者 token + 年份，重名作者需人工核对。

## 版本

脚本版本见 `intro_workbench.py` 顶部 `VERSION`。纯标准库；PDF 输入需 PyMuPDF。测试为开发者自测，不随提交包提供。
