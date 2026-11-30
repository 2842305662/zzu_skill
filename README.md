# PDF 多栏阅读顺序解析 Skill

## 做什么

把科研 PDF 按原版面阅读顺序转成结构化文本，输出每个文本块的页码、坐标和区块编号。聚焦双栏/多栏论文，不处理科学含义。

## 依赖

- Python 3.10+
- PyMuPDF（`pip install pymupdf`）；评测镜像中由 scientific-python 工具提供。

## 使用

1. 确认输入文件真实存在；从 `/input/case.json` 或 `/input/task.md` 读取 PDF 路径。
2. 运行：

   ```bash
   python /skills/weekly-skill/scripts/pdf_readorder.py \
     --case /input/case.json \
     --task /input/task.md \
     --out /app/output/result.json
   ```

3. 检查 `/app/output/result.json`：
   - `status=ok`：完成；
   - `status=partial`：查看 `uncertainty`，不要当成完整结果；
   - `status=unable`：查看原因，不编造结果。

也可直接指定 PDF：

```bash
python /skills/weekly-skill/scripts/pdf_readorder.py \
  --pdf /path/to/paper.pdf --case-id demo --out /app/output/result.json
```

## 输出字段

- `case_id` / `input_id`：输入标识；
- `result.blocks`：按阅读顺序排列的文本块，含 `text`、`page`、`bbox`、`column`、`block_id`；
- `result.headings`：识别出的标题与层级；
- `result.dropped`：被判定为页眉/页脚的区块；
- `evidence`：每个块的页码与坐标；
- `uncertainty`：无法判断或未报告项；
- `changes`：相对 PDF 原始文本顺序的处理记录。

若 `case.json` 含 `output_contract` 字段，输出中原样保留。

## 方法边界

- 页顶 8%、页底 8% 视为页眉/页脚并单独记录；
- 页面中线把文本块分为左右栏，左栏全部输出后再输出右栏；
- 单栏文档自动退化为按纵坐标排序；
- 无文字层扫描件标记 `no_text_layer`，不猜测；
- 加密 PDF 标记 `unable`；
- 不解析表格结构、公式语义或图表科学含义。

## 自查清单

- 结果中 `case_id` 与输入一致；
- 每个关键块都有 `page` 和 `bbox`；
- 页眉页脚未混入正文；
- `status` 与实际完成情况一致；
- `uncertainty` 非空时没有把不确定内容写成事实。

## 分享

提交目录根路径的 `GITHUB_URL.txt` 第一行填写公开 GitHub 链接，未登录浏览器可打开才能拿到附加分。
