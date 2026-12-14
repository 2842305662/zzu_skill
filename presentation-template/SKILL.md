---
name: real-master-layout-ppt-consistency
description: 将真实论文和起始deck套入指定PPT模板，保留master/layout/placeholder继承并统一整册字体、颜色、页脚、图表和可编辑性。适用于模板适配、格式批量修正、真实占位符填充、源保留diff及PPTX与真实PDF/逐页PNG一致性交付。
---

# 学术 PPT 模板与格式适配：真实继承与整册一致

## 核心原则

“用了模板”必须能在 OPC 关系中证明：**slide → slideLayout → slideMaster → theme**，并且内容写入真实 placeholder；“整册一致”必须逐页检查，不是只修封面和前三页。内容仍须忠于论文，不能为适配槽位删改科学事实。

开始读取并执行 `references/runtime-playbook.md`。共享脚本 `scripts/result_guard.py` 管理真实契约，`scripts/pptx_audit.py` 检查 ZIP/XML、页数、文本风险、模板关系、notes、图像比例、源 diff 与真实渲染产物。

## 1. 真实输入与不可覆盖约束

完整读取 `/input/case.json`、`/input/task.md`、`environment/resources.yaml`、论文/材料、模板和起始 deck。提取全部 `output_contract`、页数、受众、时长、模板/字体/导出要求和编辑模式，立即 scaffold `/app/output/result.json` 为 partial。

原始模板和起始 deck 只读保留并计算哈希；从副本工作。区分：

- **template-only generate**：以指定模板的 master/layout 创建页面；
- **starting-deck edit**：保留源页和源模板，只改作用域；
- **re-template/adapt**：把现有内容映射到新模板，但记录无法一一对应的槽位和内容取舍。

不得用默认新 deck 加一张模板截图冒充继承，不得为“统一”而清空源母版、备注或媒体。

## 2. 建立真实模板清单与占位符映射

实际解析模板/起始 deck，输出 `/app/work/template_inventory.json`：

- 页面尺寸、slide master/layout/theme 部件及关系；
- 每个 layout 的 `name/type`、是否保留原布局；
- 每个 placeholder 的 `idx/type/name`、位置尺寸、继承层级、默认文本样式；
- 主题 major/minor 字体、中英文字体回退、主题色/强调色；
- 页脚、日期、页码、logo、装饰元素的归属（master/layout/slide）；
- 可用 layout 与适用页型（封面、章节、标题正文、双栏、图、表、结论等）。

随后写 `/app/work/layout_map.json`，每页记录 `slide_id`、`source_slide`、`content_role`、选中的真实 `layout_part/name`、每个内容块对应的 `placeholder_idx/type`、新增形状理由和证据映射。先映射全部页面再批量生成，避免只处理前几页。

选择规则：内容角色匹配 → 占位符容量匹配 → 同母版 → 最少新增形状。占位符不足先换同母版更合适 layout；仍不足才在版心内新增可编辑形状，显式记录它不属于 placeholder，不得假称继承。禁止把正文塞进 title/footer placeholder 或覆盖 logo。

## 3. 内容、图表与字体的适配规则

论文主线和页级证据仍按“问题—方法—关键结果—限制—结论”组织，每页一个主张。所有数字、单位、条件、图号和结论强度与原文一致；页级 `evidence_map.json` 将主张绑定真实论文页/节/图表。

- **文本**：标题过长先压缩语言，正文过密先减字/移备注/在页数允许时拆页；不得用不可读字号硬塞。保留层级，不在每个 run 写死互相冲突的字体。
- **字体**：优先主题字体；仅在实际环境确认字体可用时指定。字体缺失记录实际回退和受影响页，不能声称嵌入未嵌入的字体。
- **颜色**：文本/强调色使用主题色或可解释派生色，保证对比；不要逐页随机取色。
- **图表**：复杂原图保真嵌入，按 intrinsic ratio 等比 contain；裁切是明确决定，必须保留坐标轴、图例、单位与关键区域。简单表格和流程保持可编辑。
- **页脚页码**：保留 master/layout 的真实机制，不在每页叠一套可能错位的假页码。
- **备注**：写讲解重点、证据条件和过渡，随内容移动保持页关系，不能因换模板丢失。

## 4. 批量一致性矩阵与源保留

输出 `/app/output/consistency_audit.json`，按页列出：layout/master/theme、标题 placeholder/位置/字号、正文层级、字体、颜色、页脚、页码、页边距/版心、图片比例、notes、证据状态。对封面、目录/章节、方法、图、表、结论和备用页分别检查，不能只抽查前三页。

统一操作应作用于明确的 master/layout/theme 或经过记录的整册规则，不逐个随机覆盖。局部例外（例如封面无页码、全宽图页）必须在矩阵中注明理由。编辑/改编任务执行：

```bash
python /skills/weekly-skill/scripts/pptx_audit.py diff \
  /input/ACTUAL_STARTING_DECK.pptx /app/output/deck.pptx \
  --output /app/output/source_diff.json
```

检查 master/layout/theme/media 的增删改和逐页文本/layout 变化。保留项被改动必须回退或给出指令依据；无起始 deck 时说明 diff 不适用，不能拿无关文件伪造。

## 5. 静态审计与真实渲染闭环

```bash
python /skills/weekly-skill/scripts/pptx_audit.py audit \
  /app/output/deck.pptx --expected-slides ACTUAL_N \
  --baseline /input/ACTUAL_STARTING_DECK.pptx \
  --output /app/output/pptx_audit.json
```

无起始 deck 去掉 baseline。逐页修复无效关系、越界、文本溢出风险、缺 notes、缺图和图片比例风险；启发式风险须以真实渲染复核，不声称 XML 已测量实际溢出。

只调用 `environment/resources.yaml` 中已有 Office renderer，生成 `/app/output/deck.pdf` 与 `/app/output/rendered/slide-*.png`，记录真实版本、命令、退出码和输出日志。运行 `render-check` 后逐页查看 PNG：字体回退/乱码、文本裁切、图例/坐标轴、图像变形、placeholder 位置、页脚页码、背景和整册一致性。修正时保存 vNN 快照和修改记录，重渲染受影响页及整册，确保 PDF/PNG 与最终 PPTX 同版。

渲染器不可用或失败时，保留 PPTX、静态检查和真实错误日志，状态至少 partial，明确缺 PDF/PNG；不以其他图片或改扩展名冒充。

## 6. 最终交付

按原始 `output_contract` 更新 `/app/output/result.json`，包含真实 case_id、状态、可编辑 PPTX、真实 PDF/逐页 PNG、页级证据、备注、模板清单/layout map、整册一致性矩阵、源保留 diff、版本/修改/不确定性和渲染检查。用 `result_guard.py check` 检查契约和显式产物。

## 完成门槛

每一页都有真实 layout/master/theme 继承；placeholder 映射合理；主题字体/颜色与页脚机制未被破坏；从封面到结论及备用页整册一致；图表不变形且证据准确；源保留可解释；最终 PPTX 可编辑，真实 PDF/PNG 已逐页复核。脚本零退出不自动等于版式或科学质量通过。
