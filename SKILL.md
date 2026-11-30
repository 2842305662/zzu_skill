---
name: paper-notes-evidence
description: Turn a real research paper (PDF) into structured, reusable reading notes with a unified paper card, section-aligned summaries, a searchable knowledge-point list, and an evidence anchor for every note back to the exact page and block. Use when asked to summarize a paper, build structured notes, extract a paper card, or produce traceable literature notes.
---

# 文献总结与结构化笔记（证据回链版）

## 用途

把一篇真实论文，变成**能继续用**的结构化笔记，而不是一段压缩后的通读摘要。

解决四个具体问题（对应题面四个关注点）：

- **对得上**：笔记骨架跟随论文本身的章节树和论证顺序，不套通用模板。
- **留得住**：研究问题、数据、方法条件、主要发现、局限都被记录；找不到就明确标注，不编造。
- **找得回**：每条笔记都带 `cite_id`、页码、bbox，能回到原文具体区块核验。
- **用得上**：输出论文卡片（统一字段）、章节笔记、知识点清单，可被检索、比较、继续加工。

## 适用条件 / 触发条件

- 输入是一篇 PDF 论文（单栏或双栏均可）。
- 任务涉及：文献总结、结构化笔记、论文卡片、章节摘要、知识点提取、证据回链。
- 不适合：只需要一句话极简摘要；非 PDF 且无文本的材料。

## 调用方式

脚本：`scripts/paper_notes.py`（依赖 PyMuPDF / `pymupdf`，Python 3.10+）。

```bash
python scripts/paper_notes.py \
  --case /input/case.json \
  --task /input/task.md \
  --out /app/output/result.json
```

- `--case`：案例 JSON，脚本会从 `pdf` / `file` / `path` 字段递归找 PDF 路径。
- `--pdf`：显式指定 PDF 路径（覆盖 case 内路径）。
- `--case-id`：显式指定案例 ID（覆盖 case 内 `case_id`/`id`）。
- `--out`：结果 JSON 路径；脚本自动建目录。
- 退出码恒为 0；运行状态写在 `result.json` 的 `status` 字段，不让 Agent 误判为崩溃。

## 输出结构（result.json）

| 字段 | 内容 |
|---|---|
| `case_id` / `input_id` | 输入标识 |
| `status` | `ok` / `partial` / `unable` |
| `result.paper_card` | 论文卡片：研究问题、数据、方法、发现、局限、结论、参考文献数 |
| `result.section_notes` | 按论文原有章节树的逐节笔记，每节带自身锚点 + 证据锚点 |
| `result.knowledge_points` | 可检索知识点：章节、图表题注、公式、缩写术语、表格 |
| `result.document` | 标题、作者、摘要、页数、语言提示 |
| `evidence` | 全文区块的 `cite_id` / 页码 / bbox / role 清单 |
| `uncertainty` | 未报告字段、异常原因 |
| `changes` | 处理记录（章节对齐、锚点生成、字段抽取方式） |
| `output_contract` | 若 case 提供，原样保留其全部字段 |

### 论文卡片字段字典

| key | 含义 | status |
|---|---|---|
| `research_question` | 研究问题 / 目标 | `found` / `not_reported` |
| `data` | 数据集 / 样本 / 语料 | 同上 |
| `method` | 方法 / 模型 / 算法 | 同上 |
| `findings` | 主要发现 / 结果（优先带数值的句子） | 同上 |
| `limitation` | 局限 / 前提条件 | 同上 |
| `conclusion` | 结论 | 同上 |
| `bibliography` | 参考文献条目数 | 同上 |

`found` 时 `value` 是原文句子拼接，`anchors` 是逐句回链；`not_reported` 时 `value=null`、`reason` 说明原因。**绝不把抽不到的字段写成事实。**

### 锚点格式

```json
{"cite_id": "p03-B012", "page": 3, "bbox": [x0,y0,x1,y1], "role": "body", "quote": "原文片段"}
```

`cite_id` 在全文阅读顺序内稳定唯一，Agent 可据此写出"依据 p03-B012（第 3 页）"这样的可核验笔记。

## 关键方法（相对基础文本抽取的增益）

1. **章节对齐**：按论文自身的 section tree 生成笔记，跨栏标题按真实栏序归位，不套通用摘要模板。基础 Agent 直接抽文本会把章节顺序和论证关系打乱。
2. **字段化论文卡片**：用保守的双语文本线索抽字段，抽不到就标 `not_reported`，保证"留得住"且不编造。基础 Agent 会把缺失信息补成看起来合理的假话。
3. **稳定证据回链**：每个笔记块带页码 + bbox + 稳定 cite_id；基础 Agent 通常只给笼统出处或没有出处。
4. **可检索知识点**：图表题注、公式、缩写术语、表格归一化成条目并去重，支持同义/缩写对齐，避免重复矛盾。
5. **结构复用**：同一套解析内核可产出章节树、表格 markdown、图表清单，笔记可直接用于后续写作或对比。

## 异常与限制

- 加密 PDF → `status=unable`，`uncertainty` 记录 `unable:encrypted PDF`。
- 无文字层（扫描件）→ `status=partial`，`no_text_layer`；不做 OCR，不编造内容，需人工/OCR 接管。
- PDF 不存在 → `status=partial`，`pdf_not_found`。
- 无显式章节树 → `status=partial`，回退为整篇一段并标注。
- 字段抽不到 → 逐字段标 `not_reported` + 原因，不填充。
- 双栏错序、跨栏标题、跨页续接由结构内核处理；复杂表格依赖 PyMuPDF `find_tables`，失败时不影响其余结果。
- 非中文论文：`language_hint=en`，字段线索中英双语均支持。

## 最小示例

见 `example/minimal_example.md`（示意输出，非评测案例结果）。
