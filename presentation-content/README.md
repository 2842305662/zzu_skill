# Audience / Timing / Q&A Academic Talk Skill

独立的纯文本 Skill，面向“同一研究如何按指定听众和时长讲清楚，并能经得住追问”。核心是 **听众目标 → 页级时间预算 → 主张/证据 → 备注过渡 → 可引用问答** 闭环。

## 文件与依赖

- `SKILL.md`：听众、时长、叙事和 Q&A 的执行规范。
- `references/runtime-playbook.md`：真实输入、契约、模板、版本和 Office 渲染共享核心。
- `references/focus-checklist.md`：时间加总与问答专项验收。
- `scripts/result_guard.py`：真实 output_contract 脚手架/检查。
- `scripts/pptx_audit.py`：PPTX ZIP/XML、页数、文本风险、模板关系、notes、图像比例、源 diff、PDF/PNG 文件检查。
- `examples/`：合成最小接口示例，非正式答案。
- `tests/test_core.py`：临时生成 PPTX 的标准库测试。

完整安装到 `/skills/weekly-skill`。检查脚本仅需 Python 3 标准库；论文读取、PPT 编辑与真实渲染依赖以 `environment/resources.yaml` 为准。

## 调用与检查

Agent 读取 `SKILL.md` 后自动执行。手动检查命令：

```bash
python scripts/result_guard.py scaffold --case /input/case.json --output /app/output/result.json
python scripts/pptx_audit.py audit /app/output/deck.pptx --expected-slides N --output /app/output/pptx_audit.json
python scripts/pptx_audit.py diff BEFORE.pptx AFTER.pptx --output /app/output/source_diff.json
python scripts/pptx_audit.py render-check --pdf /app/output/deck.pdf --png-dir /app/output/rendered --expected-slides N --output /app/output/render_check.json
python scripts/result_guard.py check --case /input/case.json --result /app/output/result.json
```

使用真实路径和 N；无起始 deck 不伪造 diff。渲染命令只从实际资源清单取得，本包不生成或伪造 Office 预览。

## 合成测试

```bash
python -m py_compile scripts/pptx_audit.py scripts/result_guard.py tests/test_core.py
python -m unittest discover -s tests -v
```

## 限制

听众属性未提供时必须标未知，时间规划不是现场计时成绩；自动溢出和 PDF 页数检查有技术边界，不能替代视觉检查。问答映射只证明“有来源的回答路径”，不证明科学回答一定充分。未提供 GitHub 公开地址。
