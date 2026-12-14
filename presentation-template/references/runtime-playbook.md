# 共享运行时手册（真实案例执行）

本手册是 `/skills/weekly-skill` 内的操作规范，不是正式案例答案。所有路径、事实、数字和软件状态以当次运行实际读取为准。

## 0. 先交付可恢复的部分结果

1. 完整读取 `/input/case.json`、`/input/task.md` 和 `environment/resources.yaml`；枚举 `/input` 的实际文件。不要根据文件名、领域标签或本示例猜论文内容。
2. 从 `case.json` 逐项抄出原始 `output_contract` 的字段要求、`case_id`、受众、时长、页数、语言、编辑/改编模式、模板与起始 deck 约束。契约优先于示例结构，不得删除原字段。
3. 在 `/app/work` 建工作区，在 `/app/output` 尽早建立部分结果：

```bash
python /skills/weekly-skill/scripts/result_guard.py scaffold \
  --case /input/case.json --output /app/output/result.json
```

若已存在则不要覆盖；读取后继续更新。脚手架只表示 `partial`，不是结果。
4. 记录实际运行时间、输入文件相对路径与 SHA-256（可用系统工具）、模板/起始 deck 版本、渲染器名称与版本。未读到的信息写“未知/未提供”，不要编造。

## 1. 读源并建立事实台账

- 用已声明的 PDF/Office 工具读取原论文全文、图注、表注、补充材料、模板与起始 deck；扫描 PDF 的文本层不等于理解图表，必要时按实际工具渲染论文相关页查看。
- 建立 `work/source_ledger.json`：每条事实含 `fact_id`、原文摘录、数值与单位、来源文件、PDF 页码（物理页）、章节、图/表/公式编号、条件、来源类型（本文结果/他人工作/示意图）、提取置信度。
- 图和表优先从原始 PDF/材料中提取；无法提取时保留原位置并标记限制。不得生成假曲线、补齐数值、把示意图当实验结果、无说明取整或更改单位。
- 加密/损坏 PDF、缺图、位图无法取数、公式图片化、无法辨认字符均记为不确定性；可继续的部分先交付。

## 2. 先写页级计划，再制作 deck

在 `work/slide_plan.json` 为每页记录：

- `slide_id`、`title`、单一 `claim`、叙事角色（问题/缺口/方法/证据/限制/结论等）；
- `on_slide_text`、`visual`（原图/原表/文字流程/无图）、`layout_intent`；
- `evidence`：非空列表，至少含 `source_file`、`locator`、`supports`、`fact_ids`；标题页无科学论断时也要指向标题/作者来源；
- `speaker_notes`：讲什么、如何过渡、强调哪个条件，不简单复读页面；
- `time_seconds`、`qa_links`、`uncertainties`；
- 若基于起始 deck：`source_slide`、`operation`（保留/修改/新增/删除/移动）及理由。

先核对总页数与时长，再进入排版。主线应是“研究问题 → 为什么现有方法不足 → 核心方法 → 关键证据（按论证而非论文段落顺序）→ 边界 → 结论”；综述或理论论文按其实际论证调整。把支撑细节移到备用页，不得为凑页数制造内容。

## 3. 真实模板与可编辑生成

- 实际打开模板和起始 deck，列出 slide master、layout、placeholder 的 `idx/type/name`、主题字体/颜色、页脚/页码和页面尺寸。选择现有 layout 后把内容写入对应 placeholder；不要只在截图上叠文本框，也不要用全新默认主题冒充指定模板。
- 编辑/改编任务必须从真实起始 deck 复制开始，先保留原件，再局部修改指定页。未要求修改的母版、layout、主题、媒体与页面尽量原样保留；禁止用重建整册掩盖局部编辑。
- 占位符不足时，选择同母版下更合适的真实 layout；仍不足才在与版心一致的位置新增可编辑形状，并在修改记录说明。不要删除必要证据来适配槽位。
- 文字、表格和简单流程图保持可编辑；原始复杂图可嵌图，但应保留图号、图注要点、条件与来源。图片按原始纵横比等比适配；裁切必须是明确决定并检查坐标轴/图例未被裁掉。
- 不为塞下内容而缩成不可读字号；优先减字、拆页（页数允许时）或移入备用页。统一标题位置、正文层级、页脚、页码、配色和术语。

## 4. 局部编辑与版本链

- 每轮保存不可变快照 `work/versions/vNN_description.pptx` 和对应计划；最终复制为 `output/deck.pptx`。文件名可按契约调整，但路径须一致写入结果。
- `work/changes.jsonl` 每行记录版本、时间、目标页/形状、指令、修改前后摘要、原因、受影响证据、回退文件。区分内容修改、布局修改、渲染修正；不声称未做的修改。
- 对源保留与逐页变化执行：

```bash
python /skills/weekly-skill/scripts/pptx_audit.py diff \
  /input/ACTUAL_STARTING_DECK.pptx /app/output/deck.pptx \
  --output /app/output/source_diff.json
```

没有起始 deck 时不得伪造 diff；记录“不适用及原因”。有模板但无起始 deck 时，可对模板与成品做结构 diff，并明确其含义不是源页文本 diff。

## 5. 静态检查不是渲染

```bash
python /skills/weekly-skill/scripts/pptx_audit.py audit \
  /app/output/deck.pptx --expected-slides ACTUAL_REQUIRED_COUNT \
  --baseline /input/ACTUAL_STARTING_DECK.pptx \
  --output /app/output/pptx_audit.json
```

无起始 deck 时去掉 `--baseline`。检查 ZIP CRC、OPC/XML、按 presentation 关系排序的页数、文本溢出风险、越界、slide→layout→master→theme 关系、notes、图片关系与纵横比。溢出只是启发式风险，不能当作真实溢出结论；逐项修复或解释。

## 6. 只使用评测已有 Office renderer

1. 从 `environment/resources.yaml` 找到组织方提供的 Office renderer 及准确用法，保存真实命令、版本、stdout/stderr 与退出码至 `output/render_log.json`（或契约指定名称）。
2. 用它生成 `output/deck.pdf` 与 `output/rendered/slide-*.png`。不得把静态 XML 检查、缩略图拼贴、浏览器截图或自行绘图伪称 Office 渲染；不得为了“有预览”跳过渲染器。
3. 若渲染器失败/不可用，保留可编辑 PPTX 和真实日志，状态至少为 `partial`，明确 PDF/PNG 缺失；不要用其他格式改名冒充。
4. 对真实产物检查：

```bash
python /skills/weekly-skill/scripts/pptx_audit.py render-check \
  --pdf /app/output/deck.pdf --png-dir /app/output/rendered \
  --expected-slides ACTUAL_REQUIRED_COUNT --output /app/output/render_check.json
```

5. 实际逐页查看 PNG（可先看 contact sheet，再放大风险页），记录字体替换、乱码、裁切、文本溢出、图像纵横比、页脚/页码、整册一致性。自动检查通过后仍需视觉检查；未查看就写 `visual_review_performed=false`。发现问题回到局部编辑，保存下一版本并重渲染。

## 7. 最终结构化结果与复核

按原始 `output_contract` 更新 `/app/output/result.json`，至少确保：

- 原始 `case_id` 与所有契约字段原样存在；状态真实（`success`/`partial`/`failed` 以契约枚举为准）。
- 主结果指向真实可编辑 PPTX、PDF、逐页 PNG、页级证据映射、备注、版本与修改记录。
- 每页科学论断均可回溯；源保留 diff、PPTX 静态检查、真实渲染日志与视觉检查结论可定位。
- 不确定性逐条含影响与处理；材料缺失、无法判断、运行失败分开记录，不混为成功。
- 保存 `output/evidence_map.json`（页码、主张、事实 ID、来源定位、页面/备注对应关系）与 `output/run_manifest.json`（实际文件、哈希、版本、命令、检查状态）。

最后运行（路径按实际产物替换）：

```bash
python /skills/weekly-skill/scripts/result_guard.py check \
  --case /input/case.json --result /app/output/result.json \
  --artifact /app/output/deck.pptx --artifact /app/output/deck.pdf \
  --artifact /app/output/evidence_map.json --report /app/output/result_check.json
```

若 PDF 因真实失败未交付，不要把它作为必需 artifact 欺骗检查；结果须为 `partial` 并解释。完成标准是可打开、可编辑、主线可讲、证据可查、渲染可复核，不是脚本返回零就等于科学内容正确。
