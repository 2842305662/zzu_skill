---
name: paper-to-evidence-ppt
description: 将真实论文或科研案例快速重组为贡献主线清晰、证据可追溯的学术PPT；优先生成可编辑PPTX，再真实渲染、逐页复核并交付result；pptx_studio仅为兼容时的可选加速器。
---

# 论文转学术 PPT：轻量单主路径

## 原则

从真实 case、论文/补充材料和模板出发，把内容组织为“问题与缺口 → 核心方法 → 关键证据 → 边界与结论”，不按摘要、章节或 Figure 顺序复读。只使用来源支持的事实、数字和图；缺失与不确定如实记录。

先读 `references/runtime-playbook.md`，验收时看 `references/focus-checklist.md`。**优先尽早得到可打开的 PPTX，不让辅助脚本、模板兼容性或记录流程阻塞 deck。**

## 唯一主路径

1. **读真实输入**：读取 `/input/case.json`、任务说明、`environment/resources.yaml` 及实际论文、模板、起始 deck。确认受众、页数、时长、语言、编辑约束和原始 `output_contract`。
2. **写简洁事实与贡献证据矩阵**：在 `/app/work` 记录主贡献、关键事实/数字/单位/条件、直接图表证据、来源文件与物理 PDF 页/图表号、限制。矩阵只需支撑选页，不建立繁复台账。
3. **写 `slide_plan.json`**：每页一个主张，含标题、正文、视觉、来源定位、非复读 `speaker_notes` 和时间；核对总页数与时长。标题页也注明标题/作者来源。
4. **尽早制作 PPTX**：若已安装受支持的 `python-pptx` 且真实模板与 `pptx_studio.py` 兼容，可用它 `inspect` 后 `build`；否则直接使用当次评测已有的 Office/PPT 工具继续制作或编辑，不重造工具链。保留真实模板风格，文字尽量可编辑，原图等比使用，备注补充讲法、条件和过渡而非复读页面。
5. **立即保存并真实渲染**：先将当前版本保存为 `/app/output/deck.pptx`，再按 `resources.yaml` 的已有 Office renderer 生成真实 `/app/output/deck.pdf` 和 `/app/output/rendered/slide-*.png`，保存命令、退出码和日志。静态审计、Python 拼图或浏览器截图不能冒充 Office 渲染。
6. **逐页科学视觉复核**：实际查看每页 PNG，检查科学主张与图表/来源是否一致，以及乱码、替换字体、裁切、溢出、变形、页脚和整册一致性。需要修改就直接修正 PPTX，并重渲染相关最终版本。
7. **交付 `result.json`**：保留原契约字段与 `case_id`，链接真实 PPTX、PDF/PNG、`evidence_map.json`、非复读备注及检查结果；写明不确定性和实际执行/未执行项。

## 核心交付与降级

核心必需项仅为：**可编辑 PPTX、真实 PDF/逐页 PNG、`evidence_map.json`、非复读 notes、`result.json`**（及 case 原契约明确要求的字段）。事实矩阵、`slide_plan`、日志等是工作记录；**只有发生编辑时才需 `changes.json`/版本记录和 `source_diff.json`**，无起始 deck 不伪造 diff。

- `pptx_studio.py` 是可选加速器，不是必经流程；其用法见 `README.md`。
- 模板槽位不兼容、媒体哈希/保留检查、`notesMaster` 或其他工具问题不得导致无 deck。改用评测已有 Office 工具或可行降级继续生成 PPTX，并在 result 记录问题、影响和实际替代路径。
- 若真实渲染失败，仍交付可编辑 PPTX、证据、notes 和真实失败日志，状态至少为 `partial`，明确 PDF/PNG 缺失及未做的视觉复核；不得把其他文件改名或把静态检查写成渲染成功。
- 未实际逐页看图时写 `visual_review_performed=false`。未运行正式案例或对照时，不声称已运行或已取得对照提升。

最终可用 `result_guard.py check` 检查实际存在的交付物；工具返回零不等于科学内容或视觉效果正确。
