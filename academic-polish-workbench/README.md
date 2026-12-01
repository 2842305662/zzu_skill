# 学术语言润色工作台 · 使用与方法说明

## 一句话

一个**润色守门员**：它不替你写润色文本，而是把原稿拆成可核验的句子骨架，锁住数字/单位/引用/图表/公式和限定强度，等 Agent 改完后反向校验"有没有改坏"，并强制每处改动给出类型和理由。

## 为什么这样设计

学术润色的真实失败不是"改得不够漂亮"，而是：

- 整段重写后，`may`/`suggest` 这类限定词消失，结论被偷换成强断言；
- 数字、单位、引用编号、图表号在改写中被顺手改掉；
- 术语在引言和方法之间漂移（GNN / graph neural network / Graph Neural Networks）；
- 改完说不清哪里改了、为什么改，别人无法复核。

这四类失败正好对应题面的"没改坏"和"讲得清"，也正好是**可以用确定性规则锁死**的部分。本 Skill 把这部分做成脚本，把语义润色留给 Agent，二者用 `verify` 阶段闭环。

## 快速开始

```bash
# 1) 生成骨架
python scripts/polish_workbench.py --case case.json --task task.md \
    --phase polish --out result.json

# 2) 打开 result.json，逐句填 revised / change_type / reason；确定术语译法并锁 locked=true

# 3) 反向校验（原地更新 result.json）
python scripts/polish_workbench.py --case case.json --phase verify --out result.json
```

`case.json` 里稿件可内嵌在 `manuscript` / `draft` / `text` / `paragraphs` / `sections`，也可用 `file` / `path` 指向 `.md`/`.txt`/`.tex`/`.pdf`。术语表放 `glossary` / `term_table` / `terms`（`[{term, translation, locked}]`）。

## 输入字段

| 字段 | 说明 |
|---|---|
| `case_id` / `input_id` | 案例标识；也会被写进结果 |
| `manuscript` 等 | 稿件正文；字符串（按换行分段）或段落数组 |
| `glossary` / `term_table` / `terms` | 术语表；`translation` 非空即视为锁定 |
| `output_contract` | 平台给的字段契约；原样合并进结果顶层 |
| `file` / `path` | 稿件文件路径（相对 case 所在目录解析） |

## 输出字段（result.json）

- **顶层**：`case_id`、`input_id`、`status`、`engine`、`evidence`、`uncertainty`、`changes`、`note`，以及 `output_contract` 的所有字段。
- **`result`**：
  - `manuscript_blocks`：原稿分块 + 锚点。
  - `segments`：句子级 slot。每个含 `seg_id`、`source`、`source_anchor`、`revised`、`change_type`、`reason`、`term_hits`、`protected_tokens`、`strength_fingerprint`、`register_candidates`、`self_check`。
  - `glossary`：术语表（含 `meaning_hint` 缩写释义）。
  - `term_drift`：同词不同形式。
  - `verification`（verify 阶段）：`status`、`errors`、`reviews`、`warnings`、`issues`、`summary`。
  - `polished_text`（verify 阶段）：按 `revised` 拼接的成稿。

## 保护令牌与限定强度（核心）

| 类别 | 示例 | 改后校验 |
|---|---|---|
| number | `12%`、`3.2×10^5` | 逐 token 计数比对，少一个即硬错误 |
| unit | `mg`、`°C`、`nm` | 同上 |
| citation | `[3]`、`(Smith et al., 2020)` | 同上 |
| figure_table | `Table 2`、`Fig. 4`、`图3` | 同上 |
| equation_ref / formula | `(1)`、`≥`、`∑` | 同上 |
| hedge | `may`、`suggest`、`可能`、`似乎` | 指纹变化 → review（结论是否被加强） |
| booster | `clearly`、`prove`、`证明`、`显著` | 指纹变化 → review |
| negation / quantifier / causal | `not`/`不`、`all`/`所有`、`because`/`因此` | 指纹变化 → review |

中文与英文用不同正则分支匹配（中文无单词边界），覆盖同等。

## 状态机（诚实性）

| status | 含义 |
|---|---|
| `partial` | 没找到稿件文本；不产出空壳成稿 |
| `ready_for_polish` | 骨架就绪，`revised` 全空 |
| `awaiting_edits` | verify 时无人填写 `revised` |
| `verified` | 无错误、无复核项 |
| `verified_with_review` | 无硬错误，但有强度/术语复核项需确认 |
| `needs_revision` | 有硬错误（保护令牌丢失），必须修复 |

脚本退出码恒为 0；真实状态只在 `status` 字段，避免把校验失败误当程序崩溃。

## 自查方法

1. 跑完 `polish` 后，检查 `segments` 数量与原稿句数一致、`revised` 全空（说明脚本没编造）。
2. 抽查 `protected_tokens` 是否覆盖了原稿所有数字/引用；`strength_fingerprint` 是否抓到 `may`/`suggest`/`可能` 等。
3. 填完后跑 `verify`：`errors` 必须为 0；逐条看 `reviews` 里的 `strength_shift`，确认每次强度变化都是有意的。
4. 重复跑两次 `polish`，比对 `segments` 完全一致（确定性）。

## 适用范围与限制

- 适合：中英文科技论文正文、摘要、基金申请书、审稿回复的**润色**（保留原意的改写）。
- 不适合：整段重新创作、非文字材料、纯内容问答。
- 脚本只做骨架与校验，**不生成润色文本**——这是刻意设计，避免机器生成掩盖真实语法错误。
- 强度指纹是词表法，覆盖面有限；它抓"明显加强/削弱"，不替代人工语义判断。

## 版本与维护

- 脚本版本见 `polish_workbench.py` 顶部 `VERSION`。
- 纯标准库；仅 PDF 输入需 PyMuPDF（`pymupdf`）。
- 测试用例：`test_polish_full.py`（端到端）、`test_polish_edge.py`（边界），均为开发者自测，不随提交包提供。
