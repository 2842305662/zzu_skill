# 真实模板与整册一致性验收表

## 继承与占位符

- [ ] 原始模板和起始 deck 只读保留、有哈希，工作从副本开始。
- [ ] 每页均可沿 slide→layout→master→theme 关系到真实部件。
- [ ] layout map 覆盖所有页面，内容写入匹配的 placeholder idx/type。
- [ ] 未把正文塞入 title/footer，未覆盖 logo/页脚机制。
- [ ] 占位符不足优先换同母版 layout；新增形状有理由且未冒称 placeholder。
- [ ] 没有用默认 deck+模板截图冒充继承，未意外清空 notes/master/media。

## 整册一致

- [ ] 封面、章节、方法、图、表、结论和备用页均在 consistency matrix 中。
- [ ] 标题位置/层级、正文样式、主题字体/颜色、版心、页脚页码逐页一致。
- [ ] 封面无页码、全宽图等例外有明确规则，不是随机遗漏。
- [ ] 字体可用性按真实环境确认，实际回退和受影响页有记录。
- [ ] 图片等比 contain；裁切保留轴/图例/单位/关键证据。
- [ ] 未靠不可读字号硬塞，长标题/密正文有减字或拆分记录。

## 源保留与渲染

- [ ] source diff 审查所有 master/layout/theme/media 和页文本/layout 变化。
- [ ] 保留部件的每次变化均有指令依据；无 baseline 时如实标不适用。
- [ ] 页级证据与图表编号、数值、单位、条件保持准确。
- [ ] 真实 Office renderer 命令、版本、退出码和日志齐全。
- [ ] PDF/逐页 PNG 与最终 PPTX 同版，已逐页视觉检查并重渲染修正。
- [ ] result.json 原字段、case_id、状态、不确定性、版本和产物路径完整真实。
