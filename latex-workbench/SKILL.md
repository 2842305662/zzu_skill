---
name: latex-workbench
description: Verify LaTeX sources statically and diagnose real compile logs into typed errors with file, line and root cause. Use when asked to check LaTeX, fix compilation errors, verify references and tables, adapt to a template, or make a reproducible build.
---

# LaTeX 工作台（静态校验 + 编译诊断版）

## 用途

把 LaTeX 稿件，变成**编译得通、改得对、交得可用、复现得了**的工程产物——脚本做确定性的静态校验和真实日志诊断，编译交给 Agent 在目标环境真跑，绝不假报成功。

对应题面四个问题：

- **编译得通**：`--phase diagnose` 把真实 `.log` 解析成带文件名、行号、错误类别和根因提示的结构，级联错误归类展示，不停在第一条。
- **改得对**：静态检查括号/环境配对、`\cite`/`\ref` 与 `\label`/`.bib` 对齐、表格列数与 `&` 数、公式 `$` 配对、模板必填项。
- **交得可用**：所有问题定位到 `file:line`，输出可编辑源码骨架与问题清单，不把 PDF/截图当结果。
- **复现得了**：记录检测到的宏包、加载顺序、建议编译命令与轮次，注明 TeX 版本需从真实日志确认，不臆造环境。

## 适用条件 / 触发条件

- 输入：`.tex` 主文件/子文件、`.bib`、`.cls`/`.sty` 模板，或 case 内嵌 `tex`/`source`/`latex`；诊断阶段需要真实 `.log`。
- 任务：LaTeX 校验、编译报错定位、引用/表格/公式修复、模板适配检查、可重复构建。
- 不适合：无源码；要求凭空宣称编译成功。

## 调用方式

脚本：`scripts/latex_workbench.py`（Python 3.10+，纯标准库；不执行 TeX 编译）。

```bash
# 阶段一：静态校验
python scripts/latex_workbench.py \
  --case /input/case.json --phase check --out /app/output/result.json

# 阶段二：拿到真实编译日志后诊断（可选，日志由 Agent 真编译产生）
python scripts/latex_workbench.py \
  --case /input/case.json --phase diagnose --log /app/work/compile.log \
  --out /app/output/result.json
```

- `--case`：案例 JSON；通过字符串字段里的 `.tex`/`.bib`/`.log` 路径发现文件，也可用 `tex`/`source`/`latex` 内嵌源码。
- `--phase check|diagnose`：默认 `check`。`diagnose` 需 `--log` 或 case 里的 `compile_log`。
- `--case-id`、`--out`：显式覆盖 ID / 输出路径。
- 退出码恒为 0；状态在 `result.json` 的 `status`。

## 输出结构（result.json）

| 字段 | 内容 |
|---|---|
| `status` | check：`static_ok` / `needs_fix` / `partial`；diagnose：`diagnosed` / `clean_log` / `no_log` |
| `result.issues`（check） | 每条 `{severity, type, file, line, detail}`，type 含 unmatched_close_brace/unclosed_env/env_mismatch/undefined_citation/undefined_reference/tabular_column_count/odd_dollar_count/package_conflict/package_order |
| `result.issue_counts` | errors / warnings / info 计数 |
| `result.references` | cite_keys / ref_keys / labels / bib_keys / unused_labels / issues |
| `result.packages` | packages / load_order / issues（冲突与顺序启发式） |
| `result.template_checks` | docclass/document_env/title/author/abstract/bibliography 覆盖情况 |
| `result.reproducibility` | tex_files / bib_files / packages / suggested_compile_command / suggested_passes |
| `result.diagnosis`（diagnose） | errors / warnings / error_type_counts；每条带 file/line/type/root_cause_hint |
| `evidence` / `uncertainty` / `changes` | 定位证据、诚实边界、处理记录 |

原案例 `output_contract` 完整合并进顶层。

## 错误分类（diagnose）

undefined_command / missing_end / runaway_argument / missing_file / undefined_ref / table_align / line_break / missing_item / other。每类带中文根因提示，方便直接修。

## Agent 应该怎么干

1. 用 `check` 定位所有结构性问题，按 `file:line` 逐个修（先修 `error` 级）。
2. 修引用未定义：补 `\label`/`.bib` 条目，或确认多遍编译收敛。
3. 修表格列数不匹配：按 `expected_amps` 调整 `tabular` 列格式或行内容。
4. 处理模板缺失必填项（对照真实模板，不要盲目照 check 列表）。
5. 在目标环境真编译，把真实 `.log` 交给 `diagnose`，按 `root_cause_hint` 修剩余错误。
6. 用 `reproducibility` 记录宏包、命令、轮次，并从真实日志补注 TeX 发行版与版本。

## 相对基础 Agent 的确定性增益

1. **精确行号定位**：括号/环境/引用/表格问题全部带 `file:line`，不用肉眼翻源码。
2. **引用对齐**：`\cite`/`\ref` 与 `\label`/`.bib` 键交叉核对，未定义与未使用都列出。
3. **表格列数校验**：按 `tabular` 列格式算期望 `&` 数，逐行比对，抓出溢出/漏列。
4. **真实日志诊断**：三种 TeX 日志格式（`file:line:`、`file(line):`、`! ...`）都能解析，错误分类 + 根因提示，级联错误去重。
5. **编译诚实性**：没有真实日志时 `status=no_log`，明确"不宣称编译结果"，杜绝假报成功。
6. **复现记录**：宏包/加载顺序/建议命令与轮次自动记录，TeX 版本注明需真实确认。

## 异常处理

- 无源码：`status=partial`，不产出空壳。
- 宏包冲突/顺序：启发式提示（`severity=warning/info`），由 Agent 结合模板判断。
- 无日志诊断：报 `no_log`，不臆造编译状态。
- 编码混乱：UTF-8 失败回退 GB18030。
- 重复运行：确定性输出，同一输入结果一致。

## 资源

- `scripts/latex_workbench.py`：核心工作台（版本见脚本 `VERSION`）。
- `example/minimal_example.md`：最小示例（示意输出）。
- `README.md`：完整方法与自查。
