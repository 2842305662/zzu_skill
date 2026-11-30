# PDF 结构感知解析 Skill（pdf-readorder-evidence）

## 做什么

把科研 PDF 转成带稳定证据 ID 的结构化 JSON：按真实栏间距重排双栏正文，还原章节树、图题注、公式、表格结构与参考文献，页眉页脚单独记录。聚焦"排得对、提得全、拆得清、核得回"，不解释科学含义。

## 依赖

- Python 3.10+
- PyMuPDF（`pip install pymupdf`，2.x 推荐）；评测镜像由 scientific-python 工具提供
- 表格还原依赖 PyMuPDF `find_tables()`；旧版不支持时自动降级，其余功能不受影响
- 仅文本文件，无外部网络请求

## 使用

1. 从 `/input/case.json` 或 `/input/task.md` 读取 PDF 路径，确认文件真实存在。
2. 运行：

   ```bash
   python /skills/weekly-skill/scripts/pdf_readorder.py \
     --case /input/case.json \
     --task /input/task.md \
     --out /app/output/result.json
   ```

   或直接指定 PDF：

   ```bash
   python /skills/weekly-skill/scripts/pdf_readorder.py \
     --pdf /path/to/paper.pdf --case-id demo --out /app/output/result.json
   ```

3. 检查 `/app/output/result.json`：

   - `status=ok`：完成；
   - `status=partial`：查看 `uncertainty`，不当完整结果；
   - `status=unable`：读取原因，不编造结果。

4. 回答问题时用 `cite_id` 引用证据，例如"依据 `p03-B012`（第 3 页，bbox …）"。

## 输出字段

顶层：`case_id`、`input_id`、`status`、`engine`、`document`、`result`、`evidence`、`body_font_size`、`uncertainty`、`changes`。

`result` 内：

- `blocks`：按阅读顺序的文本块，含 `cite_id`、`text`、`page`、`bbox`、`column`、`role`、`font_size`；跨页续接块含 `continued_from`
- `sections` / `headings`：章节树与兼容别名
- `figures`：图题注与位置
- `tables`：行列数、bbox、Markdown 结构文本
- `equations`：公式文本、编号、位置
- `references` / `footnotes`：参考文献与脚注
- `dropped`：页眉/页脚及判定依据

`case.json` 的 `output_contract` 字段原样保留在输出顶层。

## 方法

1. 动态栏间距检测：在页宽 30%–70% 找最宽空白带作栏分隔，不用固定中线；栏数不足退化为单栏。
2. 两阶段页眉判定：全篇字号中位数作正文基准，页顶/页底 8% 且字号不显著大于正文才判页眉，保护页顶大标题。
3. 跨栏块（宽度 > 页宽 60%）按纵坐标插回阅读顺序。
4. 跨页续接：相邻页首尾正文横向对齐且前块未以句末标点结束时标记 `continued_from`。
5. 角色分类：字号 + 编号模式 + 关键词（Fig./Table/References/图/表/参考文献）+ 位置。
6. 表格：PyMuPDF `find_tables()` 提取行列转 Markdown，框内文本块标 `table_cell`。
7. 稳定证据 ID：按阅读顺序分配 `pNN-Bmmm`，重复运行一致。

## 相对基础 Agent 的增益

基础 Agent 直接抽 PDF 文本流时常见串栏、页眉混入、无定位、表格塌成一行。本 Skill 提供动态分栏重排、逐块坐标与稳定引用 ID、结构分字段输出、表格行列结构与角色标签，降低校对与重跑成本。增益以平台统一案例的加载/不加载对照为准，不自报分数。

## 自查清单

- `case_id` 一致、`output_contract` 保留；
- 每个关键块有 `cite_id`、`page`、`bbox`，且 `cite_id` 唯一；
- 章节标题未误判为页眉，参考文献区未吞掉后续正文；
- `status` 与实际一致，`uncertainty` 非空时不写不确定内容为事实。

## 分享

提交目录根的 `GITHUB_URL.txt` 第一行写公开 GitHub 链接（未登录可打开）。如需指定作品文件，第二行写相对路径。
