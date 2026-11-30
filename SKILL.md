---
name: pdf-readorder-evidence
description: 解析科研 PDF 的双栏/多栏阅读顺序，并输出带页码与区块坐标的结构化结果。当用户需要从 PDF 提取正文、识别章节标题、排除页眉页脚，且要求每个结果可回指原文证据时使用。
---

# PDF 多栏阅读顺序与页级证据解析

## 用途

从科研 PDF 中按**原版面阅读顺序**提取正文、标题和章节层级，并为每个文本块保留页码、坐标和区块编号。重点解决基础 Agent 直接抽取 PDF 时常见的串栏、错行、页眉页脚混入正文、结果无法回指原文的问题。

不做科学含义理解；图表与公式按结构元素识别并保留位置。

## 适用条件

- 输入为 PDF 文件，路径由 `/input/case.json` 或 `/input/task.md` 指定。
- 有文字层的双栏/多栏论文效果最好；无文字层扫描件会显式标注 `no_text_layer`，不猜测内容。
- 运行环境中可用 Python 3.10+ 与 PyMuPDF；若不可用，按 `README.md` 的降级说明处理。

## 调用方式

在 Agent 环境中加载本 Skill 后，按以下步骤执行：

1. 读取 `/input/case.json`，获取 `case_id` 与输入文件路径；若字段结构不同，再读取 `/input/task.md` 查找 PDF 路径。
2. 确认实际 PDF 文件存在，不要根据文件名或领域标签假定内容。
3. 运行：
   ```bash
   python /skills/weekly-skill/scripts/pdf_readorder.py \
     --case /input/case.json \
     --task /input/task.md \
     --out /app/output/result.json
   ```
   若已知 PDF 路径，也可直接传 `--pdf <path>`。
4. 检查 `/app/output/result.json` 的 `status` 字段：
   - `ok`：完成解析；
   - `partial`：部分完成，必须保留 `uncertainty` 与 `changes`；
   - `unable`：无法判断或无法读取，明确原因，不编造结果。
5. 把结果写回 `/app/output`，保持 `case_id` 与输入一致。若 `case.json` 声明了 `output_contract` 字段，结果中必须原样保留这些字段。

## 输入

| 项 | 说明 |
|---|---|
| `case_id` | 输入案例标识，原样写入输出 |
| PDF 路径 | 从 `case.json` 或 `task.md` 中识别，实际文件为准 |
| `output_contract` | 可选；输出中必须包含的额外字段 |

## 输出

`result.json` 至少包含：

- `case_id`、`input_id`：输入标识；
- `status`：`ok` / `partial` / `unable`；
- `result.blocks`：按阅读顺序排列的文本块，每块含 `text`、`page`、`bbox`、`column`、`block_id`；
- `result.headings`：识别到的标题及层级；
- `result.dropped`：被判定为页眉页脚的区块及判定依据；
- `evidence`：页码、坐标、区域类型；
- `uncertainty`：未报告、无法判断、材料冲突项；
- `changes`：相对原始 PDF 文本顺序的改动记录。

## 关键方法

1. 用 PyMuPDF 读取文本块及其边界框，不依赖 PDF 内部文本顺序。
2. 按页面宽度把文本块聚成左/右栏；先输出左栏（按 y 坐标排序），再输出右栏。
3. 页面顶部 8% 与底部 8% 的区块标记为页眉/页脚，不进入正文，但写入 `dropped` 供复核。
4. 字号显著大于正文中位数字号、或以编号开头的块，标记为标题并给出层级。
5. 每个输出块附带 `page` 与 `bbox`，实现逐块回指。

## 限制与异常处理

- 无文字层扫描件：输出 `status=partial`，`uncertainty` 写明 `no_text_layer`，不尝试猜测。
- 加密 PDF：打开失败时输出 `status=unable`，记录错误信息。
- 单栏文档：自动退化为按 y 坐标排序，不强行分栏。
- 跨页续表、公式语义、图表科学含义不在本 Skill 范围内。

## 最小示例

输入：一份双栏 PDF，`case.json` 中 `case_id=demo`，`pdf=/tmp/demo.pdf`。

调用：
```bash
python /skills/weekly-skill/scripts/pdf_readorder.py --pdf /tmp/demo.pdf --case-id demo --out /app/output/result.json
```

示意输出（仅示例，不是正式案例结果）：
```json
{
  "case_id": "demo",
  "status": "ok",
  "result": {
    "blocks": [
      {"block_id": "p1-b3", "text": "Abstract ...", "page": 1, "bbox": [72, 90, 300, 150], "column": "left"}
    ],
    "headings": [{"text": "1 Introduction", "page": 1, "level": 1}]
  },
  "evidence": [{"block_id": "p1-b3", "page": 1, "bbox": [72, 90, 300, 150]}],
  "uncertainty": [],
  "changes": ["read_order: left-column-before-right-column"]
}
```
