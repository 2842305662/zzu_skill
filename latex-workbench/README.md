# LaTeX 工作台 · 使用与方法说明

## 一句话

一个**LaTeX 静态校验 + 编译诊断器**：不替你编译、不假报成功，但把源码里的结构错误精确定位到 `file:line`，把真实编译日志解析成带根因提示的错误清单。

## 为什么这样设计

基础 Agent 处理 LaTeX 的真实失败：

1. 停在第一条报错，看不到级联错误的共同根因；
2. 括号/环境不配对，靠肉眼翻不出来；
3. `\cite`/`\ref` 未定义，多遍编译后仍不收敛；
4. 表格列数不符，靠缩放掩盖溢出；
5. 环境版本/宏包/轮次没记录，别人复现不了；
6. 把 PDF 或一段无法编译的片段当结果交。

本 Skill 把可确定性检查的部分（配对、引用、表格、宏包、模板、日志诊断）做成脚本，编译交给目标环境真跑，状态诚实。

## 快速开始

```bash
# 静态校验
python scripts/latex_workbench.py --case case.json --phase check --out result.json
# 真编译后诊断日志
python scripts/latex_workbench.py --case case.json --phase diagnose --log compile.log --out result.json
```

`case.json`：`tex`/`source`/`latex` 内嵌源码，或任意字段里的 `.tex`/`.bib`/`.log` 路径；`compile_log` 可作为日志字符串；`output_contract` 原样保留。

## 检查项（check 阶段）

| 类别 | 检测 |
|---|---|
| 括号/环境 | `{}` 配对、`\begin/\end` 配对与错配，带 file:line |
| 引用 | `\cite`/`\ref` 与 `\label`/`.bib`/`\bibitem` 交叉核对，未定义与未使用 |
| 表格 | `tabular` 列格式算期望 `&` 数，逐行比对 |
| 公式 | 行内 `$` 数量奇偶 |
| 模板 | docclass/document_env/title/author/abstract/bibliography |
| 宏包 | cite↔biblatex 等冲突、hyperref/cleveref 加载顺序 |
| 复现 | 宏包清单、加载顺序、建议编译命令与轮次 |

## 错误分类（diagnose 阶段）

支持三种真实 TeX 日志格式：`file:line: message`、`file(line): Error: message`、`! ...`。分类为 undefined_command / missing_end / runaway_argument / missing_file / undefined_ref / table_align / line_break / missing_item / other，每条带中文根因提示，级联错误去重。

## 状态机

| phase | status |
|---|---|
| check | `static_ok`（无 error）/ `needs_fix`（有 error）/ `partial`（无源码） |
| diagnose | `diagnosed`（有错误）/ `clean_log`（日志无错误）/ `no_log`（无真实日志） |

退出码恒为 0，真实状态在 `status`。**本工具不执行编译，也不宣称编译成功。**

## 自查方法

1. `check` 阶段 `issue_counts.errors` 为 0 再进入编译。
2. 每个 `undefined_reference`/`undefined_citation` 已补定义或确认多遍编译。
3. 表格 `tabular_column_count` 警告已按 `expected_amps` 修正。
4. 宏包冲突与顺序提示已结合真实模板处理。
5. 真编译日志交给 `diagnose`，按 `root_cause_hint` 修完错误。
6. `reproducibility` 补全 TeX 发行版与版本（从真实日志读），重复运行结果一致。

## 适用范围与限制

适合有 `.tex` 源码的工程校验与编译报错定位；不适合无源码或要求凭空宣称编译成功。静态检查是启发式（尤其表格 `&` 计数与注释处理），需结合真实模板判断；编译是否通过以目标环境真实日志为准。

## 版本

脚本版本见 `latex_workbench.py` 顶部 `VERSION`。纯标准库。测试为开发者自测，不随提交包提供。
