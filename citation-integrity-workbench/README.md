# 引用完整性工作台 — 使用与方法说明

版本 3.0.0。面向"参考文献与引用管理"赛题，一个可被 Agent 调用的确定性引用整理 Skill。

## 快速开始

```bash
pip install pymupdf            # 处理 PDF 稿件时需要
python scripts/citation_workbench.py \
  --case /input/case.json --input-dir /input --out /app/output
```

输入目录里放稿件（`.pdf` 或 `.txt/.md`）和文献库（`.bib`/`.ris`/`.json`/`.txt` 的 GB/T 7714 行）。脚本自动发现，无需手写路径。

## 支持格式

| 输入 | 解析方式 | 保留字段 |
|---|---|---|
| BibTeX `.bib` | `@type{key, field={...}}`，支持嵌套花括号 | title/author/journal/booktitle/year/volume/number/pages/doi |
| RIS `.ris` | `XX  - value`，`ER  -` 分记录 | TI/T1/JF/JO/JA/PY/VL/IS/SP/EP/DO/AU/ID/TY |
| JSON | 数组或 `references/items/records` 键 | title/author(s)/year/venue/journal/volume/issue/pages/doi |
| GB/T 7714 文本 | `[n] 作者. 题名[J]. 刊, 年, 卷(期): 页. DOI:` | 题名/作者/载体/年/卷/期/页/DOI |

输出：GB/T 7714-2015、APA7、BibTeX，以及回写编号后的可编辑稿件。

## 字段字典（result.json 顶层）

- `case_id` / `input_id`：案例标识。
- `status`：`ok` / `partial` / `unable`。
- `engine`：引擎名、版本、PyMuPDF 版本。
- `input.files`：发现到的材料文件及大小。
- `result.manuscript.blocks`：阅读顺序文本块，每块有 `cite_id`、`page`、`bbox`。
- `result.manuscript.claims`：需来源支撑的论断句，带线索词和数字。
- `result.manuscript.citation_markers`：正文引用标记，含数值或著者-出版年。
- `result.library.records`：统一规范记录（含 `_title_norm` 等内部归一化字段）。
- `result.library.deduplication`：聚类与逐对比较（含 `signals`）。
- `result.consistency`：悬空引用、未引用文献、编号缺口、首次出现顺序。
- `result.renumbering`：`old_to_new`、`new_to_old`。
- `result.verification`：离线核验结果（DOI 形状、缺字段、编造线索）。
- `result.claim_matching`：论断句与文献题名的词重合度分诊。
- `result.editable_manuscript`：编号改写记录 + 引用插入建议（未应用）。
- `result.formatted_bibliography`：三种格式文本。
- `editable_artifacts`：6 个可编辑文件内容（含 `manuscript_edited.md`）。
- `sources` / `evidence` / `uncertainty` / `changes`：来源、锚点、不确定性、变更记录。

## 去重判据阈值（与实现一致）

1. DOI 归一化相同 → 0.99 auto_merge
2. 年份+卷+期+页指纹相同（跨语言） → 0.92 auto_merge
3. 题名归一化相同 + 首作者相同 + 年份差≤1 → 0.95 auto_merge
4. 题名 Jaccard≥0.80 + 首作者相同 + 年份差≤2 → 0.88 auto_merge
5. 题名 Jaccard≥0.72 + 年份差≤2 → 0.70 needs_review
6. DOI 冲突 + 题名 Jaccard≥0.6 → 0.45 needs_review

`needs_review` 候选不自动合并，必须人工确认。每条比较的 `signals` 给出具体证据。

## 编号更新规则

- 每个聚类共用一个新编号，取首个成员在阅读顺序中的位置。
- 稿件内 `[n]` / `[n,m]` 标记按 `old_to_new` 回写；未被识别为引用标记的 `[2020]` 等不改写。
- 著者-出版年标记只计数，不改写（需 Agent 判断著者缩写对应）。

## 来源核验的边界

脚本**只做离线检查**：DOI 是否符合 `10.xxxx/...` 形状、必需字段是否齐全、是否有"年份异常 + 无/无效 DOI"等编造线索。`verification.note` 明确写出"不声称验证文献真实存在"。真实存在性需 Agent 用 DOI 解析或数据库检索完成。

## 局限

- 无文字层扫描件、加密 PDF 无法解析，分别返回 `no_text_layer` / `unable:encrypted PDF`。
- 中英文题名去重在没有卷期页时退化为 `needs_review`。
- 论断-文献匹配是词重合度分诊，不是语义证明；`weak_match_needs_human_check` 表示需人工判断。
- 不处理 Word 修订痕迹、EndNote `.enw` 的全部字段；`.enw` 按 GB/T 7714 行文本解析。

## 测试

两套测试，共 54 项断言：

- `test_refs_full.py`：BibTeX/RIS/GB7714 解析、归一化、五级判据、编号检查、格式转换、来源核验、论断抽取、端到端 `output_contract` 保留。
- `test_refs_pdf.py`：真实双栏 PDF 稿件端到端，验证阅读顺序、锚点、可编辑产物、证据与变更记录。

## 维护

纯标准库 + 可选 PyMuPDF。判据阈值集中在 `compare_records()`，格式规则集中在 `fmt_*()`，新增目标规范只需加一个 `fmt_xxx()` 函数。
