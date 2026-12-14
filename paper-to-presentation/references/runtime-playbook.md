# 轻量运行时手册

所有事实、路径和软件状态以当次实际读取为准。本手册只有一条主路径；`pptx_studio.py` 可加速，但不是门槛。

## 1. 真实输入与简洁证据

1. 读取 `/input/case.json`、任务说明、`environment/resources.yaml`，枚举真实论文、补充材料、模板和起始 deck；确认页数、时长、受众、语言、编辑范围及原始 `output_contract`。
2. 阅读全文、图注和表注。在 `/app/work/contribution_evidence.json` 写简洁矩阵：研究问题/缺口、主贡献、关键方法与直接证据、数字/单位/条件、限制；每条给来源文件、物理 PDF 页和图表/章节定位。找不到直接证据的结论降级或删除，不补造数据、曲线或引用。
3. 在 `/app/work/slide_plan.json` 排页。每页记录一个 claim、标题/正文、视觉及适配方式、非空 evidence、非复读 speaker_notes、time_seconds 和不确定性。默认主线为“问题 → 缺口 → 方法 → 关键证据 → 限制 → 结论”，按论证需要调整，不机械跟随章节或 Figure 顺序。

矩阵和 slide_plan 是轻量工作记录，不为追求格式完备延迟 PPTX。

## 2. 尽早生成可编辑 PPTX

- **兼容时加速**：已安装 `python-pptx==1.0.2` 且模板兼容时，可运行：

```bash
python /skills/weekly-skill/scripts/pptx_studio.py inspect /input/ACTUAL_TEMPLATE.pptx --output /app/work/template_inspect.json
python /skills/weekly-skill/scripts/pptx_studio.py build --template /input/ACTUAL_TEMPLATE.pptx --plan /app/work/slide_plan.json --output /app/output/deck.pptx --case /input/case.json --result /app/output/result.json
```

`build` 选择真实 layout/placeholder，写文本、等比图片和 notes，并可生成 evidence map。具体行为与限制见 `README.md`。

- **不兼容时继续**：依赖版本不合、槽位不足、模板结构异常或 studio 失败时，不修复/重造成套引擎，直接改用评测已有 Office/PPT 工具完成 deck。真实模板可通过 Office 工具沿用；不要以默认主题冒充指定模板。
- 无论使用哪条工具路径，都尽早保存 `/app/output/deck.pptx`。保留可编辑文字和原始复杂图，图片不拉伸；notes 补充读图位置、条件、强调和过渡，不能等于标题或正文。
- **任何工具问题不得导致无 deck**：模板、媒体哈希/保留检查、notesMaster 或局部编辑失败时，采用可行的 Office 降级路径生成完整可打开 PPTX，并在 result 记录失败、降级和保真影响。不要声称未发生的字节级保留。

## 3. 真实渲染与逐页复核

1. 仅按当次 `resources.yaml` 使用已有 Office renderer，将最终 PPTX 导出为 `/app/output/deck.pdf` 和 `/app/output/rendered/slide-*.png`；在 `render_log.json` 保存真实命令、版本、退出码和 stdout/stderr。
2. 可用以下命令检查真实产物，但它不代替渲染或人工看图：

```bash
python /skills/weekly-skill/scripts/pptx_audit.py render-check --pdf /app/output/deck.pdf --png-dir /app/output/rendered --expected-slides ACTUAL_COUNT --output /app/output/render_check.json
```

3. 实际逐页查看 PNG。科学上核对主张、数字、单位、条件、图号、图例和 evidence map；视觉上核对乱码、字体替换、裁切、溢出、图像比例、可读性和整册一致性。发现问题就修正并重渲染最终版。未实际查看必须记录 `visual_review_performed=false`。
4. 渲染不可用或失败时保留 PPTX、真实日志和其余核心产物，result 标为 `partial`，明确缺失 PDF/PNG；不得用静态审计、Python 图片或浏览器截图冒充 Office 渲染。

## 4. 编辑记录与最终结果

- 新建任务不强制 changes、版本链或 diff。**只有实际编辑/改编时才保存 `changes.json`，并在有真实起始 deck 时生成 `source_diff.json`**；可用 studio 的白名单 edit/rollback，也可用 Office 工具编辑并如实记录目标页、前后内容和原因。
- 有起始 deck 时可用：

```bash
python /skills/weekly-skill/scripts/pptx_audit.py diff /input/ACTUAL_STARTING_DECK.pptx /app/output/deck.pptx --output /app/output/source_diff.json
```

无起始 deck 写“不适用及原因”，不得伪造源对照或保留结论。

- `/app/output/evidence_map.json` 至少把每页 claim、fact IDs、来源定位、视觉和 notes 对应起来。
- `/app/output/result.json` 保留原契约字段、case_id 和真实状态，链接 PPTX、真实 PDF/PNG、evidence map、notes、渲染/视觉检查结果及不确定性。核心交付之外不因辅助文件缺失阻塞 deck，但原 case 的显式契约仍需遵守。
- 可运行 `result_guard.py check` 校验实际产物；渲染失败的 case 不把不存在的 PDF/PNG 伪报为成功。

完成意味着有可打开 PPTX、真实可复核渲染、逐页证据与非复读 notes；不是某个脚本必须运行，也不是检查返回零就等于科学正确。
