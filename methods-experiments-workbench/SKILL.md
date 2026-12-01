---
name: methods-experiments-workbench
description: Turn real experimental material into an auditable methods-and-experiments section skeleton with six required elements, a sourced parameter table, prose-number alignment, a reproduction checklist and concrete gap questions. Use when asked to write methods, describe experimental setup, build a parameter table, check reproducibility, or identify missing experimental details.
---

# 方法与实验章节工作台（来源对齐版）

## 用途

把零散的实验材料，变成**写得全、写得准、做得着、说得住**的方法与实验章节骨架——六类要素齐全，每个参数有来源，正文数值与参数表对齐，缺口被明确追问而不是补出。

对应题面四个问题：

- **写得全**：方法步骤、实验设置、参数、数据集与划分、对照、复现与限制六类要素逐个建槽，缺的标 `missing`。
- **写得准**：参数表每条带 `source`（配置文件/日志/代码/作者确认），正文数值与参数表做对齐检查，不对的标出来。
- **做得着**：复现清单逐项核对代码版本、环境、随机种子、命令、数据获取，缺哪项点名哪项。
- **说得住**：每个缺口生成一条具体的追问问题（`gap_questions`），让作者补，脚本绝不编造参数或数值。

## 适用条件 / 触发条件

- 输入：实验笔记、配置文件（yaml/json/toml/ini）、日志（.log/.txt）、代码片段（.py）、数据说明（.csv/.tsv），或 case 内嵌文本/参数字段。
- 任务：写方法章节、补实验设置、建参数表、核对可复现性、找材料缺口。
- 不适合：非文字材料；要求凭空生成实验结果。

## 调用方式

脚本：`scripts/methods_workbench.py`（Python 3.10+，纯标准库）。

```bash
python scripts/methods_workbench.py \
  --case /input/case.json --task /input/task.md \
  --out /app/output/result.json
```

- `--case`：案例 JSON。正文字段 `manuscript`/`methods`/`experiments`/`notes`；参数字段 `parameters`/`config`/`hyperparameters`；文件路径放 `config_file`/`file`/`path` 或任意字符串字段（脚本正则发现）。
- `--case-id`、`--out`：显式覆盖 ID / 输出路径。
- 退出码恒为 0；状态在 `result.json` 的 `status`。

## 输出结构（result.json）

| 字段 | 内容 |
|---|---|
| `status` | `ready_for_drafting`（骨架就绪）/ `partial`（无材料） |
| `result.elements` | 六类要素：每类 `status`（covered/missing）、`evidence_sentences`（原文证据句）、空 `draft` |
| `result.parameter_table` | 参数：`param_id`/`name`/`value`/`numeric`/`unit`/`scope`/`source`/`source_status`；`need_unit`/`need_source_confirm` |
| `result.number_alignment` | `matched_values`（正文↔参数表一致）、`prose_only_values`（无来源数值） |
| `result.reproduction_checklist` | code_version/environment/seed/commands/data_access 逐项 present/missing |
| `result.gap_questions` | 每条缺口一个具体问题（q_id/type/question） |
| `result.material_files` | 发现的材料文件与类型（config_file/log_file/code_snippet/...） |
| `evidence` / `uncertainty` / `changes` | 参数证据、诚实不确定项、处理记录 |

原案例 `output_contract` 完整合并进顶层。

## Agent 应该怎么写

1. 按 `elements` 六类逐节写 `draft`；只用 `evidence_sentences` 里真实出现的材料。
2. 用 `parameter_table` 建参数表：`scope` 由 Agent 填（训练/评测/预处理），`source_status=extracted` 的可直接用，缺单位按 `need_unit` 补。
3. 对照 `number_alignment`：正文数值应与参数表一致；`prose_only_values` 要么补来源，要么标作者确认，不要留无源数值。
4. 用 `reproduction_checklist` 补复现信息；`missing` 项写进章节或明确说明未报告。
5. 逐条回答 `gap_questions`——这是向作者追问的清单，回答后材料才完整；**不要自己编答案填进去**。
6. 限制条件写到具体失效场景，不用套话。

## 相对基础 Agent 的确定性增益

1. **参数来源锁定**：每个参数带 `source`（精确到文件名与类型），避免"为了段落顺畅补出的数值"。
2. **数值对齐**：正文数字与参数表逐值比对；软件版本号（Python 3.10、PyTorch 2.0）正确排除，不误报。
3. **六要素齐备检查**：程序化确认步骤/设置/参数/数据/对照/复现六类是否覆盖，缺一即标。
4. **复现清单**：代码版本（含 github 链接）、环境、种子、命令、数据获取逐项核对。
5. **追问而非编造**：所有缺口转成具体 `gap_questions`，`draft` 恒为空，杜绝脚本替 Agent 编实验。
6. **诚实状态**：无材料报 `partial`，不产出空壳章节。

## 异常处理

- 无材料：报 `no_material_text_found`/`no_material_files_found`，`status=partial`。
- 配置冲突：同名参数按首次出现去重，值不同时两个都保留在证据中供核对。
- 参数无来源：`need_source_confirm` 标记并进追问清单。
- 数据版本不明：进 `gap_questions`。
- 编码混乱：UTF-8 失败回退 GB18030。
- 重复运行：确定性输出，同一输入骨架一致。

## 资源

- `scripts/methods_workbench.py`：核心工作台（版本见脚本 `VERSION`）。
- `example/minimal_example.md`：最小示例（示意输出）。
- `README.md`：完整方法与自查方法。
