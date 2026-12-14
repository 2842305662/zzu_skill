# 合成最小示例（非正式案例结果）

`SYNTHETIC-PPT-001` 仅演示接口、数字/单位/条件保留和页级定位，不是论文答案。包内不含 PPTX/PDF/PNG；`synthetic_template.pptx` 是由测试在临时目录中真实创建的合成模板，含 `Title and Content` layout 及 idx=30 的页脚占位符。

完整接口：

```bash
python scripts/result_guard.py scaffold --case examples/synthetic_case.json --output /tmp/synthetic-result.json
python scripts/pptx_studio.py inspect /tmp/synthetic_template.pptx --output /tmp/template-inspect.json
python scripts/pptx_studio.py build --template /tmp/synthetic_template.pptx --plan examples/synthetic_plan.json --output /tmp/synthetic-deck.pptx
python scripts/pptx_studio.py edit --before /tmp/synthetic-deck.pptx --operations examples/synthetic_operations.json --plan examples/synthetic_plan.json --output /tmp/synthetic-deck-v02.pptx --version v02 --parent-version v01
python scripts/pptx_studio.py rollback --versions /tmp/versions.json --version v01 --output /tmp/synthetic-restored.pptx
```

正式运行时替换为 `/input` 的真实模板、deck 与计划；示例不得用于科学事实。执行 `python -m unittest discover -s tests -v` 可自动创建真实合成模板/PPTX/PNG 并验证 inspect→build→edit→rollback，测试结束自动删除临时二进制。
