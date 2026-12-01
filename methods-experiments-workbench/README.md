# 方法与实验章节工作台 · 使用与方法说明

## 一句话
一个**方法章节守门员**：不替你编实验，但把配置、日志、笔记、代码里的要素抽成六类骨架，给每个参数挂上来源，把正文数值与参数表对齐，把复现缺口和追问问题列清楚。

## 为什么这样设计
基础 Agent 写方法章节的真实失败：为段落顺畅补出不存在的数值；参数没说来源与配置对不上；训练/验证/测试条件串台、种子版本命令缺失；材料缺口被套话带过。本 Skill 把可程序化核对的部分（要素齐备、参数来源、数值对齐、复现清单、缺口追问）做成脚本，语言组织留给 Agent，缺口一律追问而非编造。

## 快速开始
```bash
python scripts/methods_workbench.py --case case.json --task task.md --out result.json
```
`case.json`：`manuscript`/`methods`/`experiments`/`notes` 材料文本；`parameters`/`config`/`hyperparameters` 结构化参数；`config_file`/`file`/`path` 材料路径（脚本也从所有字符串正则发现 `.yaml/.json/.log/.py/...`）；`output_contract` 原样保留。

## 材料与来源类型
| 文件类型 | 识别为 | 参数来源标注 |
|---|---|---|
| .yaml/.yml/.json/.toml/.ini | 配置文件 | `file:xxx.yaml (config_file)` |
| .log/.txt | 日志 | `file:xxx.log (log_file)` |
| .py/.ipynb | 代码片段 | `file:xxx.py (code_snippet)` |
| .csv/.tsv | 数据说明 | `file:xxx.csv (data_description)` |

参数从真实 `name = value` / `name: value` / 中文"参数：值" 模式抽取，带数值与单位。

## 输出（result.json）
- `result.elements`：六类要素（steps/setup/parameters/dataset/baseline/reproducibility），含 `status`、证据句、空 `draft`。
- `result.parameter_table`：参数表 + `need_unit`/`need_source_confirm`。
- `result.number_alignment`：正文↔参数表数值匹配 / 正文独有数值（软件版本号已排除）。
- `result.reproduction_checklist`：code_version/environment/seed/commands/data_access 五项。
- `result.gap_questions`：缺口追问清单。
- `evidence`/`uncertainty`/`changes`/`status`。

## 状态机
`ready_for_drafting`（骨架就绪）/ `partial`（无材料）。退出码恒为 0，真实状态在 `status`。

## 自查方法
1. `parameter_table.params` 每条都有 `source`，数值与配置一致。
2. `number_alignment.prose_only_values` 为空或已补来源。
3. `elements.missing` 的要素已补或已说明缺失。
4. `reproduction_checklist` 无 `missing` 或已说明。
5. `gap_questions` 已交作者回答，未由 Agent 编造。
6. 重复运行两次结果一致（确定性）。

## 适用范围与限制
适合中英文论文方法/实验章节、配置或日志驱动的实验记录；不适合无文字材料或要求凭空生成实验结果。参数抽取基于显式键值模式，散文里的隐含数值需 Agent 补抽。软件版本号（Python/PyTorch）已排除在实验数值之外。

## 版本
脚本版本见 `methods_workbench.py` 顶部 `VERSION`。纯标准库。测试为开发者自测，不随提交包提供。
