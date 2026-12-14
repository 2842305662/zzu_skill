# 合成最小示例（非正式案例结果）

`SYNTHETIC-PPT-001` 仅演示真实运行时如何读取契约、保留数字/单位/条件并写页级定位。`synthetic_plan.json` 是示意输入计划，不是论文答案，也不含 PPTX/PDF/PNG。

```bash
python scripts/result_guard.py scaffold \
  --case examples/synthetic_case.json --output /tmp/synthetic-result.json
python scripts/result_guard.py check \
  --case examples/synthetic_case.json --result /tmp/synthetic-result.json
```

预期：第一条命令创建 `status=partial` 的脚手架；第二条只做结构检查。即使该最小契约下结构检查通过，也不表示 PPT 已生成或任务已完成；`partial` 和脚手架中的不确定性必须保留到真实交付。完整核心合成测试会临时构造 PPTX ZIP/XML，运行 `python -m unittest discover -s tests -v`，测试结束自动删除二进制临时文件。

正式运行时把示例替换为 `/input/case.json` 和真实材料，严格执行 `references/runtime-playbook.md`；不要复用本示例的科学陈述。
