# Paper-to-Evidence PPT Skill v3（轻量版）

v3 保留已修复的 `pptx_studio.py` 和 15 项测试，但把它从强制流程改为**兼容时的可选加速器**。主路径是：真实 case/论文/模板 → 简洁事实与贡献证据矩阵 → slide_plan → 尽早 PPTX → 真实 PDF/逐页 PNG → 逐页科学视觉复核 → result。工具不兼容时直接使用评测已有 Office 工具继续，不因辅助流程失去 deck。

## 核心交付

- 可编辑 PPTX；
- 评测已有 Office renderer 产生的真实 PDF 与逐页 PNG；
- `evidence_map.json`、非复读 speaker notes、`result.json`；
- case 原始 `output_contract` 明确要求的其他字段。

事实矩阵和 slide_plan 是工作记录。**只有实际编辑时才需 changes/版本记录与源 diff**；无起始 deck 不伪造 diff。若渲染失败，保留 PPTX 和真实日志并标 `partial`，不冒充 PDF/PNG 或视觉复核。模板、媒体哈希、notesMaster 等问题可降级到 Office 路径，但须记录问题与保真影响。

## 文件

- `SKILL.md`：轻量单主路径和降级原则。
- `references/runtime-playbook.md`：实际执行与真实渲染说明。
- `references/focus-checklist.md`：内容、证据与交付复核。
- `scripts/pptx_studio.py`：可选 `inspect/build/edit/rollback`，不渲染幻灯片。
- `scripts/pptx_audit.py`：标准库 OPC/XML、notes、图片比例、源 diff 与真实渲染产物检查。
- `scripts/result_guard.py`：保留 output_contract 的结果脚手架与检查。
- `examples/`、`tests/`：合成输入和回归测试，不含正式案例答案或二进制成品。

## 可选 studio 加速

测试环境为 Python 3.12、`python-pptx==1.0.2`。需要时安装：

```bash
python -m pip install python-pptx==1.0.2
```

兼容时运行：

```bash
python /skills/weekly-skill/scripts/pptx_studio.py inspect \
  /input/ACTUAL_TEMPLATE.pptx --output /app/work/template_inspect.json
python /skills/weekly-skill/scripts/pptx_studio.py build \
  --template /input/ACTUAL_TEMPLATE.pptx --plan /app/work/slide_plan.json \
  --output /app/output/deck.pptx --case /input/case.json --result /app/output/result.json
```

`build` 从真实模板保留 master/layout/theme，选择真实 layout，写入标题/正文/页脚和非复读 notes；图片以 `contain`/`cover` 等比处理。保存前检查页数、时长、逐页 evidence 和 notes，保存后可生成 evidence map、审计及默认工作记录。指定 case/result 时接入 `result_guard.py`，渲染和逐页复核前状态保持 `partial`。

依赖缺失、版本不合或模板不兼容时，studio 会明确失败而不会伪造 deck；**此时换用当次已有 Office/PPT 工具完成同一 slide_plan，不停在错误报告**。

## 可选局部编辑与回退

实际编辑时，studio 支持 `set_text`、`set_notes`、`replace_image`，按 1 基页码和 `idx`/`name`/`shape_id` 定位。它保护未授权 OPC 部件，记录前后值，并在有来源时生成 diff；回退校验 SHA-256 和可打开性。

```bash
python scripts/pptx_studio.py edit \
  --before /app/work/v01.pptx --operations /app/work/operations.json \
  --plan /app/work/slide_plan.json --output /app/work/v02.pptx \
  --version v02 --parent-version v01
python scripts/pptx_studio.py rollback \
  --versions /app/work/versions.json --version v01 --output /app/output/deck.pptx
```

也可使用评测已有 Office 工具编辑；如实记录修改即可，不为了生成版本链而重建整册。

## 真实渲染与检查

```bash
python scripts/pptx_audit.py render-check \
  --pdf /app/output/deck.pdf --png-dir /app/output/rendered \
  --expected-slides N --output /app/output/render_check.json
python scripts/result_guard.py check \
  --case /input/case.json --result /app/output/result.json
```

`N` 和路径使用真实值。PDF/PNG 只能来自 `environment/resources.yaml` 声明的 Office renderer；静态检查通过不代表渲染成功、科学正确或视觉合格，仍须实际逐页查看 PNG。

## 测试

```bash
python -m unittest discover -s tests -v
```

15 项测试使用临时真实 PPTX/PNG，结束自动删除，覆盖审计、契约、模板写入与保留、证据/页数/时长/notes 断言、图片比例、白名单编辑、媒体与 notesMaster 修复、哈希回退和 result 集成。

## 边界

本包不自带或模拟 Office renderer，不重绘 Office 图表，也不保证任意第三方 XML 扩展语义。文本溢出仅为启发式风险。未运行组织方正式案例、基础 Agent 对照或正式 Office 渲染时，不声称有相应结果或提升；未提供 GitHub 公开地址。
