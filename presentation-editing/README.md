# Academic PPT Generate / Edit / Diff Skill

纯文本、独立安装的学术 PPT Skill，重点是**生成与局部编辑共用事实锁，所有修改有作用域、有原因、有版本、有逐页 diff**。不含正式案例答案或预生成 Office 文件。

## 组成

- `SKILL.md`：generate/edit/adapt/mixed 模式与版本链执行规则。
- `references/runtime-playbook.md`：真实输入、模板、Office 渲染和 output_contract 共享流程。
- `references/focus-checklist.md`：局部编辑与版本验收清单。
- `scripts/pptx_audit.py`：标准库 PPTX ZIP/XML、页数、文本风险、模板关系、notes、图像比例、源 diff 和渲染产物检查。
- `scripts/result_guard.py`：保留真实 output_contract 的 partial 脚手架与结果检查。
- `examples/`：合成最小案例、材料和页计划；只演示接口。
- `tests/test_core.py`：临时构造合成 PPTX 的测试。

## 使用

完整安装到 `/skills/weekly-skill`，让 Agent 按 `SKILL.md` 执行。Python 3 标准库足够运行检查脚本；实际 PDF 解析、PPT 编辑与渲染使用资源清单中的工具。

```bash
python scripts/result_guard.py scaffold --case /input/case.json --output /app/output/result.json
python scripts/pptx_audit.py diff BEFORE.pptx AFTER.pptx --output /app/output/source_diff.json
python scripts/pptx_audit.py audit /app/output/deck.pptx --expected-slides N --baseline BEFORE.pptx --output /app/output/pptx_audit.json
python scripts/pptx_audit.py render-check --pdf /app/output/deck.pdf --png-dir /app/output/rendered --expected-slides N --output /app/output/render_check.json
python scripts/result_guard.py check --case /input/case.json --result /app/output/result.json
```

路径和 N 均替换为真实值；生成模式无起始 deck 时去掉 baseline/diff 并记录不适用。Office renderer 的调用命令只能从实际 `environment/resources.yaml` 获取。

## 测试

```bash
python -m py_compile scripts/pptx_audit.py scripts/result_guard.py tests/test_core.py
python -m unittest discover -s tests -v
```

## 已知限制

静态文本溢出是风险提示，不是实际排版测量；diff 以 OPC 部件哈希、页位置、文本和 layout 关系为依据，需结合操作日志判断是否故意修改；PDF 静态页数可能对压缩对象未知；所有自动检查均不替代逐页视觉与科学复核。未提供 GitHub 公开地址。
