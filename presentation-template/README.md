# Real Master / Layout / Placeholder PPT Skill

独立纯文本 Skill，聚焦**真实模板继承、placeholder 内容映射和从封面到备用页的整册一致性**，同时保留论文证据、可编辑性、源版本和真实渲染复核。

## 文件

- `SKILL.md`：template-only/starting-deck/re-template 工作流。
- `references/runtime-playbook.md`：真实输入、契约、版本与 Office renderer 共享手册。
- `references/focus-checklist.md`：模板关系与批量一致性验收。
- `scripts/pptx_audit.py`：标准库 PPTX ZIP/XML、页数、文本风险、slide→layout→master→theme、notes、图像比例、源 diff 和 PDF/PNG 检查。
- `scripts/result_guard.py`：原始 output_contract 脚手架与检查。
- `examples/`：合成最小接口，非正式案例答案。
- `tests/test_core.py`：临时合成 PPTX 测试。

## 安装和运行

完整安装到 `/skills/weekly-skill`，由 Agent 按 `SKILL.md` 读取真实 `/input`。检查脚本只需 Python 3 标准库；PPT 编辑、PDF 解析与 Office 渲染使用资源清单实际提供的工具。

```bash
python scripts/result_guard.py scaffold --case /input/case.json --output /app/output/result.json
python scripts/pptx_audit.py audit /app/output/deck.pptx --expected-slides N --baseline BEFORE.pptx --output /app/output/pptx_audit.json
python scripts/pptx_audit.py diff BEFORE.pptx AFTER.pptx --output /app/output/source_diff.json
python scripts/pptx_audit.py render-check --pdf /app/output/deck.pdf --png-dir /app/output/rendered --expected-slides N --output /app/output/render_check.json
python scripts/result_guard.py check --case /input/case.json --result /app/output/result.json
```

真实路径和 N 来自 case；无起始 deck 去掉 baseline 并说明 diff 不适用。渲染器命令以实际 `environment/resources.yaml` 为准，不能将静态审计称为渲染。

## 测试

```bash
python -m py_compile scripts/pptx_audit.py scripts/result_guard.py tests/test_core.py
python -m unittest discover -s tests -v
```

## 限制

脚本验证关系存在，不判断 layout 是否美观；文本溢出为启发式风险；图片纵横比不能识别所有组合变换/裁切意图；部分 PDF 页数无法静态计数。主题字体是否实际可用、替换是否发生、整册视觉一致性必须由真实 Office 渲染逐页确认。未提供 GitHub 公开地址。
