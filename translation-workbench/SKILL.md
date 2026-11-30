---
name: translation-workbench
description: Prepare a verifiable, term-locked bilingual translation skeleton from a research PDF — extract a term table, segment text with source anchors, mark numbers/formulas/citations to protect, and give a self-check list. Use when asked to translate a paper, build a bilingual parallel text, keep terminology consistent, or verify a translation.
---

# 文献翻译工作台（术语锁定 + 段落对齐 + 可核验）

## 用途

把一篇真实科研论文，变成**术语一致、段落对齐、逐段可核验**的双语对照翻译。

本 Skill 是一个**翻译工作台，不是机器翻译器**。脚本只做确定性的准备工作（抽术语、切段、标保护项、建锚点），译文由 Agent 依据术语表逐段填写。脚本绝不生成译文，也绝不把空译文当成完成品——这是"可核验"和"不编造"的底线。

## 四个关注点怎么解决

- **术语稳**：从原文抽取候选术语（缩写、释义、重复词组）建术语表；Agent 为每个术语确定**一个译名并全篇锁定**，脚本在每段标出命中的术语，便于回填统一译名。
- **段落全**：按句子边界切段，跨页/跨栏连续块标 `continues_from`，每段有稳定段号 `S001…`，与原文块一一对应，不漏段不重复。
- **关系准**：自动标出数字、单位、公式符号、引用编号、图表号等**必须逐字保留**的保护项；含否定/限定的段落进入自检清单。
- **可核验**：每段译文带 `cite_id` + 页码 + bbox 指回原文，附译法依据与自检项；译不准的部分明确标注，不缺混处理。

## 触发条件

- 输入是 PDF 科研论文（单栏/双栏、中英文均可）。
- 任务涉及：文献翻译、双语对照、术语一致性、长文分段翻译、译文核验。

## 调用方式

脚本：`scripts/translate_workbench.py`（Python 3.10+，依赖 PyMuPDF）。

**第一步：生成骨架**

```bash
python scripts/translate_workbench.py \
  --case /input/case.json \
  --task /input/task.md \
  --out /app/output/result.json
```

- `--case`：案例 JSON，脚本从 `pdf`/`file`/`path` 字段递归找 PDF 路径。
- `--pdf`：显式指定 PDF（覆盖 case 内路径）。
- `--case-id`：显式指定案例 ID。
- `--out`：结果 JSON 路径，自动建目录。
- 退出码恒为 0；状态写在 `result.json` 的 `status` 字段。

**第二步（Agent 必做）：完成翻译**

脚本产出的 `status=needs_translation`，每段 `translation=""`、`translation_status="pending"`。Agent 必须：

1. 打开 `result.glossary`，为每个术语确定一个译名，填 `suggested_translation` 并置 `locked=true`（含 `meaning_hint` 的缩写优先采用其释义）。
2. 逐段翻译 `result.segments[i].source`：
   - 该段 `term_hits` 命中的术语，**必须使用术语表锁定译名**；
   - `protected_tokens` 里的数字/单位/公式/引用/图表号**逐字保留**；
   - 填 `translation`、`translation_status="translated"`（译不准则 `"needs_review"` 并在 `uncertainty` 说明）；
   - 按 `self_check` 逐项核对，把译法依据写进该段的 `note`。
3. 全部完成后，把顶层 `status` 更新为 `ok`（若有未译段则 `partial`）。

**绝不**：把 `translation` 留空却标 `ok`；编造原文没有的数字或术语译名。

## 输出结构（result.json）

| 字段 | 内容 |
|---|---|
| `case_id` / `input_id` | 输入标识 |
| `status` | `needs_translation`（脚本骨架）/ `ok` / `partial` / `unable` |
| `result.glossary` | 术语表：`term`/`occurrence`/`meaning_hint`/`suggested_translation`/`locked` |
| `result.segments` | 段落列表：`seg_id`/`source`/`source_anchor`/`translation`/`translation_status`/`term_hits`/`protected_tokens`/`self_check`/`note` |
| `result.dropped` | 页眉页脚 |
| `evidence` | 每段 `seg_id` → `cite_id`/页码/bbox |
| `uncertainty` / `changes` | 异常与处理记录 |
| `output_contract` | case 若提供则原样保留全部字段 |

### 段落结构

```json
{
  "seg_id": "S003",
  "role": "body",
  "source": "原文句子",
  "source_anchor": {"cite_id": "p01-B005", "page": 1, "bbox": [...], "block_id": "...", "column": "left"},
  "translation": "",
  "translation_status": "pending",
  "term_hits": ["GNN", "crystallization"],
  "protected_tokens": [{"kind": "number", "text": "91.3%"}],
  "self_check": ["核对所有数字与单位逐字保留"],
  "note": ""
}
```

`continues_from` 字段表示本段承接上一段（跨块/跨页续译）。

## 保护项类型（protected_tokens.kind）

- `number` 数字 / `unit` 单位：逐字保留，不换算。
- `citation` 文献引用 `[1]` / `(Smith et al., 2020)`：原样保留。
- `figure_table` 图表号 / `equation_ref` 公式编号 / `formula` 公式符号：原样保留。
- 含否定/限定的段落，`self_check` 会提示核对否定、让步、条件关系。

## 相对基础 Agent 的增益

1. **术语表强制约束**：候选术语自动抽取 + 全篇锁定译名，每段标出命中术语——基础 Agent 常出现同一术语多种译法。
2. **段落级对齐**：稳定段号 1:1 映射原文块与锚点，跨页续接标记——基础 Agent 常漏段、重复或错位。
3. **保护项回填**：数字/单位/公式/引用/图表号自动标出，翻译后逐字核对——基础 Agent 常改错数字或丢引用。
4. **可核验输出**：每段译法依据 + 自检清单 + 原文锚点，译不准明确标注。
5. **可复用**：术语表、分段规则可维护，可迁移到新学科文献。

## 异常与限制

- 加密 PDF → `status=unable`，不编造内容。
- 无文字层（扫描件/图片公式）→ `status=partial`，`no_text_layer`；不做 OCR，需人工接管。
- PDF 缺失 → `status=partial`，`pdf_not_found`。
- 无可翻译段落 → `status=partial`，`no_translatable_segments`。
- 中文按标点断句，无标点长句可能合并为一段；不影响锚点。
- 术语表是**候选**，需 Agent 判断取舍；`meaning_hint` 是原文释义，不是译文。
- 本工具不调用翻译模型、不联网；译文质量由 Agent 与评测模型负责。

## 最小示例

见 `example/minimal_example.md`（示意输出，非评测案例结果）。
