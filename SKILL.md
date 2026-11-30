---
name: pdf-readorder-evidence
description: 结构感知的科研 PDF 解析器。按原版面阅读顺序提取双栏/多栏正文，还原标题层级、图表题注、公式、表格结构与参考文献，并为每个结果分配可引用的稳定证据 ID。当需要从 PDF 精确提取内容并回指页码/区块证据、或基础文本抽取出现串栏错行时使用。
---

# PDF 结构感知解析与页级证据

## 用途

把科研 PDF 转成一份**可核对、可引用、结构完整**的 JSON。解决基础 Agent 直接读 PDF 时的四类问题：

- **排得对**：双栏/多栏按真实栏间距重排，跨栏块按纵坐标插入，跨页断句标记续接关系；
- **提得全**：正文、章节标题、摘要、图表题注、公式、参考文献、脚注分门别类，页眉页脚单独记录；
- **拆得清**：标题层级按编号点数计算（`1`→1 级，`1.1`→2 级），表格还原为行列结构并转 Markdown；
- **核得回**：每个结果块有唯一 `cite_id`（形如 `p03-B012`）和页码坐标，Agent 回答问题时可直接引用。

不做科学含义理解；公式与图表只按结构元素识别并保留位置。

## 适用条件

- 输入 PDF 由 `/input/case.json` 或 `/input/task.md` 指定；必须读取真实文件，不从领域标签臆测内容。
- 有文字层的双栏/多栏论文效果最好；扫描件会标记 `no_text_layer` 并如实报告，不猜测。
- 依赖 Python 3.10+ 与 PyMuPDF（`pip install pymupdf`）。表格还原用 PyMuPDF 的 `find_tables()`；版本不支持时自动降级为"无表格结构"，其余功能不受影响。

## 调用方式

1. 读取 `/input/case.json`，取 `case_id`、输入路径；字段不符时再查 `/input/task.md`。
2. 确认 PDF 文件真实存在。
3. 运行（脚本位于本 Skill 安装目录下的 `scripts/pdf_readorder.py`）：

   ```bash
   python /skills/weekly-skill/scripts/pdf_readorder.py \
     --case /input/case.json \
     --task /input/task.md \
     --out /app/output/result.json
   ```

   也可直接 `--pdf /path/to/paper.pdf --case-id demo`。

4. 检查 `/app/output/result.json` 的 `status`：
   - `ok`：完成；
   - `partial`：部分完成，必须保留 `uncertainty`，不当成完整结果；
   - `unable`：无法读取（加密/缺文件/无依赖），说明原因，不编造内容。

5. 用 `cite_id` 引用证据：回答问题时写"依据 `p03-B012`（第 3 页，坐标为 …）"，不要只写"文中提到"。

## 输入

| 项 | 说明 |
|---|---|
| `case_id` | 原样写入输出 |
| PDF 路径 | 从 `case.json` / `task.md` 识别，以实际存在的文件为准 |
| `output_contract` | 可选；其中的字段在输出中**原样保留** |

## 输出

顶层字段：

- `case_id`、`input_id`：输入标识；
- `status`：`ok` / `partial` / `unable`；
- `engine`：解析器名称、版本、PyMuPDF 版本；
- `document`：页数、标题、作者线索、摘要、语言判断；
- `result`：主结果（见下）；
- `evidence`：每个块的 `cite_id`、`page`、`bbox`、`region`、`role`；
- `body_font_size`：正文基准字号；
- `uncertainty` / `changes`：不确定项与处理记录。

`result` 内含：

| 字段 | 内容 |
|---|---|
| `blocks` | 按阅读顺序的文本块；每块含 `cite_id`、`text`、`page`、`bbox`、`column`、`role`、`font_size` |
| `sections` | 章节树：`level`、标题、起止 `cite_id` |
| `headings` | `sections` 的兼容别名 |
| `figures` | 图题注及其位置 |
| `tables` | 表格行列数、bbox、`markdown` 结构文本 |
| `equations` | 公式文本、编号、位置 |
| `references` | 参考文献条目 |
| `footnotes` | 脚注条目 |
| `dropped` | 页眉/页脚及判定依据 |

块的 `role` 取值：`title-ish heading`、`body`、`caption`、`equation`、`reference`、`footnote`、`table_cell`、`spanning`。`column` 取值：`left` / `right` / `single` / `spanning`。

## 关键方法

1. **动态栏间距检测**：不用固定页中线，而在页宽 30%–70% 区间寻找最宽空白带作为栏分隔；栏数不足时自动退化为单栏排序。
2. **两阶段页眉判定**：先汇总全篇字号中位数作为正文基准，再要求"位于页顶/页底 8% 且字号不显著大于正文"才判为页眉——页顶的大号章节标题因此被保留。
3. **跨栏块处理**：宽度超过页宽 60% 的块（通栏标题、图表题注、公式）不参与左右栏归类，按纵坐标插回阅读顺序。
4. **跨页续接**：相邻页首尾正文块横向位置接近、且前一块未以句末标点结束时，标记 `continued_from`，避免跨页段落被当成两段。
5. **角色分类**：按字号、编号模式、关键词（Fig./Table/图/表/References/参考文献）与位置判定标题、题注、公式、参考文献、脚注。
6. **表格结构**：调用 PyMuPDF `find_tables()` 提取行列与单元格，转 Markdown；落入表格框内的文本块标记 `table_cell`，不与正文重复计数。
7. **稳定证据 ID**：按最终阅读顺序分配 `pNN-Bmmm`，同一输入重复运行结果一致，可被引用与核验。

## 相对基础文本抽取的增益

基础 Agent 通常直接取 PDF 文本流：双栏串读、页眉混入正文、无页码定位、表格塌成一行。本 Skill 提供：

- 真实栏间距重排 + 跨页续接，顺序可核对；
- 每块 `cite_id` + `bbox`，回答可逐条回指；
- 章节树、题注、公式、表格、参考文献分字段输出，可直接用于后续问答/提取；
- 结构化表格与角色标签，减少人工校对与重跑。

这些增益由统一案例下"加载 / 不加载"的对照结果体现，本 Skill 不自报分数。

## 限制与异常处理

- 无文字层扫描件：`status=partial`，`uncertainty=no_text_layer`，不做 OCR 猜测；
- 加密 PDF：`status=unable`，原因写入 `uncertainty`；
- PDF 不存在或缺 PyMuPDF：`status=unable`；
- 单栏文档：自动退化按纵坐标排序；
- 表格检测在旧版 PyMuPDF 不可用时自动跳过，`uncertainty` 不做假报告；
- 跨行跨列合并单元格、公式语义、图表科学含义不在范围内。

## 自查清单

- `case_id` 与输入一致，`output_contract` 字段已保留；
- 每个关键块都有 `cite_id`、`page`、`bbox`；
- 章节标题未被误判为页眉，参考文献区没有吞掉后续正文；
- `status` 与实际完成情况一致，`uncertainty` 非空时不把不确定内容写成事实；
- `cite_id` 唯一。

## 最小示例

输入：双栏 PDF，`case.json` 中 `case_id=demo`、`pdf=/tmp/demo.pdf`。

```bash
python /skills/weekly-skill/scripts/pdf_readorder.py --pdf /tmp/demo.pdf --case-id demo --out /app/output/result.json
```

示意输出（仅示例，非正式案例结果）：

```json
{
  "case_id": "demo",
  "status": "ok",
  "engine": {"name": "pdf-readorder-evidence", "version": "2.0.0"},
  "result": {
    "blocks": [
      {"cite_id": "p01-B001", "text": "1 Introduction", "page": 1,
       "bbox": [72, 90, 300, 110], "column": "left", "role": "heading"}
    ],
    "sections": [{"level": 1, "text": "1 Introduction", "page": 1, "end_cite": "p01-B004"}],
    "tables": [], "figures": [], "equations": [], "references": [], "footnotes": []
  },
  "evidence": [{"cite_id": "p01-B001", "page": 1, "bbox": [72, 90, 300, 110], "role": "heading"}],
  "uncertainty": [],
  "changes": ["read_order: detected-gutter column sort"]
}
```
