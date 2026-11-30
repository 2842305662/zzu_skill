---
name: citation-integrity-workbench
description: Reference and citation integrity workbench for academic manuscripts. Use when a task involves citation insertion or positioning, reference numbering updates after insert/delete/reorder, bibliography deduplication and merging, format conversion between BibTeX/RIS/GB-T7714/JSON and target styles, source verification, or in-text/bibliography consistency checks. Produces an editable manuscript, a synchronized bibliography, and per-step evidence with honest uncertainty.
---

# 引用完整性工作台（Citation Integrity Workbench）

## 用途与触发

对一份**真实稿件**（PDF 或纯文本）和一份**真实文献库**（BibTeX / RIS / JSON / GB/T 7714 文本），完成可核验的引用整理。当用户任务出现下列任一信号时触发：

- "引用插入 / 补引用 / 引用位置 / 挂得对"
- "编号更新 / 重新编号 / 编号乱了 / 调序 / 编得顺"
- "文献去重 / 重复条目 / 中英文题名 / 预印本与正式版 / 收得净"
- "格式转换 / GB-T 7714 / APA / BibTeX / RIS / 字段补齐"
- "来源核验 / 编造文献 / 对得上 / 正文与参考文献一致性"

## 核心原则

**脚本只做确定性工作，绝不编造。** 引用插入建议、论断-文献主题匹配都标为 `proposal_only` / `candidate_match`，必须由 Agent 或用户确认后才作为成品。抽不到的字段标 `not reported`，不填猜测值。来源核验只做离线检查（DOI 格式、元数据完整性、编造线索），**不声称已验证文献真实存在**。

## 六类动作与实现

| 动作 | 实现 | 输出 |
|---|---|---|
| 1. 引用插入定位 | 论断句检测（断言动词、数字、因果/比较语气词、中文信号词），每句带 `cite_id`+页码+bbox | `claims[]`，`insertion_proposals[]` |
| 2. 编号更新 | 去重后按聚类重排，`old_to_new` / `new_to_old` 映射；稿件内引用标记回写 | `renumbering`，`manuscript_edited.md`，`renumber_edits[]` |
| 3. 文献去重归并 | 五级判据（见下），并查集聚类，保留最完整记录 | `deduplication.clusters[]`，`comparisons[]` |
| 4. 格式转换 | 解析 BibTeX/RIS/JSON/GB-T7714 → 统一记录 → GB/T 7714-2015、APA7、BibTeX | `formatted_bibliography`，三份可编辑文件 |
| 5. 来源核验 | DOI 形状、元数据完整性、编造线索（年份异常+无/无效 DOI 等） | `verification.issues[]` |
| 6. 一致性检查 | 悬空引用、未引用文献、编号缺口、首次出现顺序异常、著者-出版年标记计数 | `consistency` |

## 去重判据（按优先级，可解释）

| 级别 | 条件 | 分数 | 决策 |
|---|---|---|---|
| 1 | DOI 归一化后完全相同 | 0.99 | auto_merge |
| 2 | 年份+卷+期+页书目指纹完全相同（跨中英文题名） | 0.92 | auto_merge |
| 3 | 题名归一化相同 + 首作者相同 + 年份差≤1 | 0.95 | auto_merge |
| 4 | 题名 token Jaccard≥0.80 + 首作者相同 + 年份差≤2 | 0.88 | auto_merge |
| 5 | 题名 Jaccard≥0.72 + 年份差≤2 | 0.70 | needs_review |
| 6 | DOI 不同但题名 Jaccard≥0.6 | 0.45 | needs_review（DOI 冲突） |

只有 `auto_merge` 的边进入并查集合并；`needs_review` 只列出候选，不自动合并。每条比较都记录 `signals`（如 `doi_exact:10.1002/...`、`bibliographic_fingerprint:year+volume+issue+pages`），可逐条复核。

## 工作流

1. **发现材料**：从 `case.json` 字段和输入目录递归发现 `.pdf/.bib/.ris/.json/.txt/.md/.csv/.enw`。
2. **解析稿件**：PDF 用 PyMuPDF 按阅读顺序抽文本块；每个块分配稳定 `cite_id`（`pNN-Bmmm`），记录页码和 bbox。无 PDF 时用纯文本段落。
3. **解析文献库**：按扩展名分派解析器，统一到规范记录（标题/作者/年份/载体/卷期页/DOI/类型/来源定位）。
4. **六类动作**：按上表顺序执行，全部写入 `result.json`。
5. **交付可编辑产物**：`manuscript_edited.md`（回写编号+新文献表+插入建议区）、`references_gb7714.txt`、`references_apa7.txt`、`references.bib`、`renumber_map.json`。

## 调用

```bash
python scripts/citation_workbench.py \
  --case /input/case.json \
  --input-dir /input \
  --out /app/output
```

依赖：Python ≥3.10；PyMuPDF（可选，无 PDF 时不需要）。无其他第三方依赖。

## 输入输出

- 输入：`case.json`（可含 `case_id`、`input_id`、`output_contract`、`materials` 等）；材料文件放在输入目录。
- 输出：`/app/output/result.json`，含 `case_id`、输入标识、状态、六类动作结果、证据定位、不确定性、变更记录；`output_contract` 中的字段原样保留在顶层。
- 状态：`ok`（解析到稿件和文献）、`partial`（缺其一或解析告警）、`unable`（两者都没有）。

## 相对基础 Agent 的增益

- **质量**：基础 Agent 常把引用放在段尾、漏掉去重、编号改了不同步列表。本工作台把论断句定位到单句（带锚点）、把去重判据显式化、把编号回写做成可编辑稿件，减少人工逐条核对。
- **效率**：格式转换和编号映射是确定性的，脚本一次完成，避免手工重排。
- **可验证性**：每个条目有 `locator`（文件+行号/BibTeX key），每个论断有 `cite_id`+页码+bbox，每条合并有 `signals`，对照可复现。

## 限制与异常

- DOI 存在性需 Agent 用 DOI 解析或数据库检索核验；脚本只做离线形状检查。
- 论断-文献匹配用词重合度，是分诊信号不是证明；`weak_match_needs_human_check` 表示需人工判断。
- 中英文题名去重依赖书目指纹（年份+卷期页）；缺这些字段的中英重复条目只能标 `needs_review`。
- 加密 PDF → `unable:encrypted PDF`；无文字层 → `no_text_layer`；空文献库 → `partial`。
- 退出码恒为 0，状态写在 `result.json`，避免 Agent 误判脚本崩溃。

## 自查

1. `result.json` 的 `status` 与材料实际情况一致。
2. `deduplication.comparisons` 每条有 `signals`；`auto_merge` 无 DOI 冲突。
3. `consistency.dangling_citations` / `uncited_references` / `numbering_gaps` 与稿件现状一致。
4. `manuscript_edited.md` 里引用标记已按 `renumbering.old_to_new` 更新，`insertion_proposals` 明确标为未应用。
5. `verification` 的 note 明确说明未验证文献真实存在。
