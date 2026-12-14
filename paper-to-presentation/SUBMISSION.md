# 提交说明 v3：轻量论文转学术 PPT

## 策略调整

v3 在 v2 的可运行引擎与科学证据链基础上减少流程负担，不新增功能。唯一主路径为：**真实 case/论文/模板 → 简洁事实与贡献证据矩阵 → slide_plan → 尽早 PPTX → 真实 PDF/逐页 PNG → 逐页科学视觉复核 → result**。

`pptx_studio.py` 保留原有 `inspect/build/edit/rollback` 和已修复行为，但仅在 `python-pptx==1.0.2` 与模板兼容时作为可选加速器。不兼容时直接使用评测已有 Office/PPT 工具继续；模板槽位、媒体哈希/保留检查、notesMaster 或其他脚本问题不得造成无 deck。降级必须如实记录，不能声称未发生的模板/字节级保留。

## 交付收缩

核心必需项收缩为可编辑 PPTX、真实 PDF/逐页 PNG、`evidence_map.json`、非复读 notes 和 `result.json`，并继续保留 case 原始 output_contract。事实矩阵与 slide_plan 是轻量工作记录；只有实际编辑时才需 changes/版本记录与源 diff，无起始 deck 不伪造 diff。

PDF/PNG 只能来自当次资源清单中的真实 Office renderer，并须实际逐页看图。渲染失败时仍交付 PPTX 等真实产物并标 `partial`，明确缺失和未复核项；不以静态审计、Python 图片、浏览器截图或改名文件冒充渲染，也不虚构正式案例或基础 Agent 对照。

## 保留的工程能力

兼容时，studio 仍可选择真实 layout/placeholder，写原生文本、等比图片和 notes，检查页数、时长、逐页证据与复读备注；白名单局部编辑保护未授权 OPC 部件并记录前后值，回退校验哈希。`pptx_audit.py` 与 `result_guard.py` 继续提供静态检查、真实渲染产物检查和契约保护，但这些工具不再是生成 deck 的强制门槛。

## 验证边界

v3 运行全部 **15 项**合成回归测试，覆盖标准库审计与契约，以及真实 python-pptx 的模板关系/保留、标题正文页脚 notes、证据/页数/时长断言、contain/cover、白名单编辑与幂等、媒体和 notesMaster 修复、哈希回退及 result_guard 集成。测试二进制仅存在于临时目录，提交保持纯文本。

**未运行组织方正式案例、基础 Agent 对照、正式耗时统计或 Office 渲染，因此不宣称质量、效率、正式任务成功率或对照提升。** 本次可核验范围是轻量文档策略与既有引擎回归行为。
