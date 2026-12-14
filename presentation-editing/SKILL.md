---
name: academic-ppt-generate-edit-diff
description: 生成并局部编辑真实学术PPT，保持论文事实、模板继承和逐轮版本可比对。适用于从论文新建演示、按指令压缩/扩写/换受众/换语言、改单页或图表、基于起始deck迭代并交付版本diff、可编辑PPTX、真实PDF/PNG与result.json。
---

# 学术 PPT 生成与局部编辑：变更可控、版本可回退

## 核心原则

把每次生成或修改看成“**有作用域的内容操作 + 有证据的页面操作 + 可比较的版本操作**”。生成时不堆段落，编辑时不重建整册，迭代后不丢失上一版。科学事实、术语、数字、单位和图表引用跨版本保持不变，除非源材料或用户指令明确要求改变。

开始读取 `references/runtime-playbook.md`，其中真实输入、模板、渲染与结果契约流程是必须步骤。共享脚本为 `scripts/result_guard.py` 和 `scripts/pptx_audit.py`。

## 1. 识别模式并锁定修改作用域

完整读取 `/input/case.json`、`/input/task.md`、资源清单及真实材料，立即 scaffold 原始契约的 partial 结果。判定且记录模式：

- `generate`：无论文 deck，有论文/材料与模板，从真实模板生成；
- `edit`：有起始 deck，只改指定页/形状/文本/图表；
- `adapt`：保留起始 deck 主线和素材，按新受众、语言、时长或模板适配；
- `mixed`：允许新增/删除/重排，但必须逐项列明。

建立 `/app/work/edit_scope.json`：用户指令原句、目标页码/幻灯片 ID/形状名、允许操作、禁止改动、页数上限、受众/语言/时长、交付版本。页码以 presentation.xml 的真实顺序为准，不仅按文件名排序。指令不明确时选择最小可逆修改并记录假设，不擅自改母版或全册。

## 2. 内容操作前建立事实锁

读取实际论文与起始 deck，建立 `/app/work/source_ledger.json` 和 `/app/work/fact_lock.json`。每个锁定事实含原文定位、数字/单位/条件、术语/符号、图表编号与来源类型。对每页建立 `claim → evidence → visual → notes` 绑定。

内容编辑按以下约束执行：

- **压缩**：删除重复和次要修饰，不删除限定条件、负号、误差、样本量或单位；
- **扩写**：只能展开已有来源的细节，不能引入新实验、机制或因果；
- **换受众**：调整背景和解释深度，不改变结论强度；
- **换语言**：保持术语、公式、图号与数字一致，无法确定的译名保留原文并标不确定；
- **换图**：优先使用真实论文图/表；重绘仅限源数据充分且明确标注重绘，不能生成假曲线；
- **改结论**：必须有对应源证据，找不到就降级表述或保留待核验标记。

## 3. 先生成页面计划，再执行局部操作

在 `/app/work/slide_plan.json` 为每页记录 `slide_id`、`source_slide`、`operation`、`claim`、`on_slide_text`、`evidence`、`layout_intent`、`speaker_notes`、`time_seconds`。默认生成主线为问题—缺口—方法—关键证据—限制—结论，按论文实际贡献重排。

编辑/适配必须产生 `/app/work/operations.jsonl`，每个原子操作一行：

```json
{"op_id":"实际ID","version":"v02","slide_id":"真实ID","target_shape":"真实名称/占位符idx","operation":"replace_text|move|resize|replace_image|add|delete|reorder","before":"修改前摘要","after":"修改后摘要","reason":"真实指令/修复原因","fact_ids":["实际事实ID"]}
```

操作完成后核对：只改变允许范围内的对象；未目标页文本、媒体、layout 与顺序未意外变化；页内主张与证据仍一致。不得为了局部改字而重建整册、清空 notes 或替换所有母版。

## 4. 版本链与逐页 diff

- 原始 deck 只读保留，计算哈希；从副本开始。
- 每轮保存 `/app/work/versions/vNN_操作.pptx`、对应计划和操作日志。最终交付版本固定为 `/app/output/deck.pptx`（若契约有名称则从其约定）。
- `/app/output/changes.jsonl` 记录版本、时间、页/形状、前后摘要、原因、证据影响、回退文件；`/app/output/versions.json` 记录父版本、最终指针、PPTX/PDF/PNG 对应关系。
- 每轮和最终均运行：

```bash
python /skills/weekly-skill/scripts/pptx_audit.py diff \
  ACTUAL_BEFORE.pptx ACTUAL_AFTER.pptx --output /app/work/diff_vNN.json
```

最终对真实起始 deck 再跑一次到 `/app/output/source_diff.json`。审查模板/主题/媒体的添加、删除、哈希变化及每个页位置的文本/layout 变化。`unchanged_source_parts_preserved=false` 不是自动失败，但每个源部件改动都必须有指令依据；无意改动则回退到最近快照重做。无起始 deck 时明确“不适用”，不能伪造源 diff。

## 5. 模板内编辑与可编辑性

实际读取 master/layout/placeholder，优先在原占位符中替换文本，保持主题字体/颜色、页脚、页码和页面尺寸。占位符不足优先换同母版真实 layout；必须新增形状时对齐版心并记录。标题过长先改写，正文过密先减字或在页数允许时拆页，不通过不可读字号硬塞。

保持文本、表格、简单流程可编辑；复杂原图可嵌入但等比缩放，裁切须保护坐标轴/图例。备注随内容同步更新，补充过渡和证据条件而非复读页面。任何局部编辑都要检查后续页引用、页码与跨页术语是否受影响。

## 6. 真实渲染、回退闭环与结果

运行 `pptx_audit.py audit --expected-slides ...`，编辑任务带 `--baseline`。修复 ZIP/XML、页数、notes、模板关系、越界、文本风险和图片比例问题。

仅使用 `environment/resources.yaml` 提供的 Office renderer 生成真实 PDF 与逐页 PNG，保存命令/版本/退出码/日志；静态审计、Python 生成预览或其他图片不得冒充。运行 `render-check` 后逐页查看，重点对比修改页及其相邻页，同时检查整册一致性。渲染修正创建新版本并再次 diff；若改坏，回到明确记录的最近可用快照。

最终按原始 `output_contract` 写 `/app/output/result.json`，链接可编辑 PPTX、真实 PDF/PNG、页级证据映射、备注、操作日志、版本链、源 diff、不确定性、静态与渲染检查。用 `result_guard.py check` 验证字段与产物。渲染失败保留 PPTX 和日志，状态至少 `partial`，不得声称完整成功。

## 完成门槛

生成任务看主线、证据、模板与可编辑交付；编辑/适配任务还必须证明“改的是该改的、没改的不受影响、任一版本可回退、最终 deck/PDF/PNG 同源”。脚本零退出只表示技术检查通过，不证明科学内容或展示质量。
