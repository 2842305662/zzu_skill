---
name: academic-polish-workbench
description: Polish academic manuscripts with a verifiable two-phase workflow that locks protected tokens (numbers, units, citations, figure/table refs, formulas), captures a strength fingerprint (hedges, boosters, negation, quantifiers, causal markers), maintains a locked glossary, and proves after editing that nothing was broken. Use when asked to proofread, polish, rewrite, or improve academic prose while preserving meaning, claims, data and citations.
---

# 学术语言润色工作台（守恒校验版）

## 用途

把一段学术稿件，润色成**改得对、说得像、没改坏、讲得清**的成稿——每一处改动都可回溯、可核验，而不是一次整段重写后限定词和数据全丢了。

解决题面四个具体问题：

- **改得对**：脚本先标出硬错误高发点（长句、标点、语域候选），Agent 针对改，不靠换说法掩盖语法错误。
- **说得像**：术语表全篇锁定缩写首次出现形式、大小写与连字符；口语化/宣传化/绝对化/人称误用被显式标出供逐条处理。
- **没改坏**：这是核心。数字、单位、引用编号、图表号、公式符号被登记为**保护令牌**；hedge/booster/否定/量词/因果被登记为**限定强度指纹**。改完后脚本反向校验，任何令牌丢失或强度变化都会被抓出。
- **讲得清**：每个句子是一个独立_slot_，必须填 `revised` + `change_type` + `reason`，缺一即报警。原文—改文—类型—理由四元组齐全，第三方可判断这处该不该改。

## 适用条件 / 触发条件

- 输入是一段/一篇学术稿件（期刊论文、学位论文、基金申请书、摘要、章节稿），中英文均可，可含 LaTeX 片段、Markdown、公式与引用。
- 任务涉及：语法句法修正、术语一致性、学术语气语域、语义保持与最小编辑、中英文表达质量。
- **不适合**：纯内容问答（不应擅自改写）；要求整段重新创作而非润色；非文字材料。

## 调用方式

脚本：`scripts/polish_workbench.py`（Python 3.10+，纯标准库；PDF 输入时可选 PyMuPDF）。

**两阶段流程，都必须跑：**

```bash
# 阶段一：生成润色骨架（脚本不生成润色文本，绝不编造）
python scripts/polish_workbench.py \
  --case /input/case.json --task /input/task.md \
  --phase polish --out /app/output/result.json

# 阶段二：Agent 填好每个 segment 的 revised / change_type / reason 后，反向校验
python scripts/polish_workbench.py \
  --case /input/case.json \
  --phase verify --out /app/output/result.json
```

- `--case`：案例 JSON。稿件可内嵌在 `manuscript`/`draft`/`text`/`paragraphs`/`sections` 等字段，或通过 `file`/`path` 引用 `.md`/`.txt`/`.tex`/`.pdf` 文件；脚本递归查找，自动按段落拆分。
- `--task`：题面路径（仅在稿件内嵌于题面时兜底使用）。
- `--case-id`、`--out`：显式覆盖案例 ID / 结果路径。
- `--phase polish|verify`：默认 `polish`。`verify` 会读取 `--out` 里已填好的结果并原地更新校验报告。
- **退出码恒为 0**：运行状态写在 `result.json` 的 `status` 字段，避免 Agent 误判为崩溃。

## 输出结构（result.json）

| 字段 | 内容 |
|---|---|
| `status` | `ready_for_polish`（骨架就绪）/ `awaiting_edits` / `verified` / `verified_with_review` / `needs_revision` / `partial` |
| `result.manuscript_blocks` | 原始稿件分块，每块带 `block_id` 与 `anchor` |
| `result.segments` | 句子级 _slot_：`seg_id`、`source`、`source_anchor`、空的 `revised`/`change_type`/`reason`、`term_hits`、`protected_tokens`、`strength_fingerprint`、`register_candidates`、`self_check` |
| `result.glossary` | 术语表：Agent 提供项 `locked=true`；自动候选 `locked=false`；缩写释义写入 `meaning_hint` |
| `result.term_drift` | 同词不同大小写/连字符/单复数形式，需锁定其中之一 |
| `result.verification`（verify 阶段） | `status`、`errors`/`reviews`/`warnings` 计数、`issues` 明细、`summary` |
| `result.polished_text`（verify 阶段） | 按 `revised` 拼接的成稿 |
| `evidence` / `uncertainty` / `changes` | 证据锚点、诚实的不确定项、处理记录 |

原案例的 `output_contract` 字段会被完整合并进结果顶层，不丢失。

## Agent 应该怎么填

对每个 `segment`：

1. `revised`：润色后的完整句子。**保持原文事实、数字、引用、图表指向不变**；只改语法、术语、语气、表达。
2. `change_type`：从 `grammar` / `term` / `register` / `semantic_preserve` / `minimal` / `none` 中选（可组合）。
3. `reason`：一句话说明为什么改，让第三方能判断该不该改。
4. 术语：先定 `glossary` 中每个 term 的 `translation`，设 `locked=true`，全篇一致使用。
5. 填完后**必须跑 `--phase verify`**。若 `errors>0` 必须修复（保护令牌丢失是硬错误）；`reviews` 需逐条确认限定强度/术语漂移是否有意为之。

## 相对基础 Agent 的确定性增益

这些是基础 Agent 难以稳定做到、而本 Skill 用确定性规则锁死的能力：

1. **保护令牌守恒**：改前登记数字/单位/引用/图表/公式，改后逐 token 比对，丢失即报错——直接堵住"润色时顺手改了数据/引用编号"。
2. **限定强度守恒**：hedge/booster/否定/量词/因果分别建指纹，改后每类比对。删掉 `may`、把 `suggest` 换成 `prove`、把 `可能` 改成 `一定` 都会被抓成 review——堵住"润色偷偷加强/削弱结论"。中英文同等覆盖。
3. **术语一致性回扫**：词干化匹配单复数/大小写/连字符变体，跨段落扫出漂移；锁定的译法全篇统一。
4. **逐句可核验**：每句强制四元组（原文/改文/类型/理由），缺项报警，满足"讲得清"。
5. **诚实状态机**：无稿件报 `partial`、未编辑报 `awaiting_edits`、改坏报 `needs_revision`；绝不把骨架当成稿、绝不编造科学事实。

## 异常处理

- 无稿件文本：`status=partial`，`uncertainty` 写明 `no_manuscript_text_found`，不产出空壳成稿。
- 缺字段/编码混乱：字段缺失跳过；UTF-8 失败回退 GB18030；引用文件不存在写入 `uncertainty`。
- 超长句：按标点切分并保留稳定锚点；单句过长不截断。
- 术语表内部冲突：以先出现者为准，其余计入 `term_drift` 供确认。
- 目标文体不明：`register_candidates` 仅标记不自动改；由 Agent 依题面判断。
- 重复运行：确定性输出，同一输入骨架完全一致（已回归验证）。

## 资源

- `scripts/polish_workbench.py`：核心工作台（版本见脚本 `VERSION`）。
- `example/minimal_example.md`：最小调用示例（示意输出，非真实案例结果）。
- `README.md`：完整方法、字段说明与自查方法。
