# paper-notes-evidence — 文献总结与结构化笔记 Skill

把 PDF 论文转成结构化、可回链、可复用的笔记。

## 文件

- `SKILL.md`：Skill 定义（YAML 头）、触发条件、输入输出、方法、限制。
- `scripts/paper_notes.py`：核心脚本，PyMuPDF 解析 + 笔记生成。
- `example/minimal_example.md`：最小调用示例（示意输出）。

## 依赖

- Python 3.10+
- PyMuPDF（`pip install pymupdf`）；脚本同时兼容旧包名 `fitz`。

## 快速开始

```bash
python scripts/paper_notes.py --pdf paper.pdf --case-id demo --out result.json
```

典型 case JSON（路径会被递归识别）：

```json
{"case_id": "demo-001", "input_id": "demo-001", "pdf": "/abs/path/paper.pdf"}
```

## 输出要点

`result.json` 含：论文卡片（7 字段，找不到标 `not_reported`）、按原文章节树的逐节笔记、知识点清单（图表/公式/缩写/表格）、全文证据锚点、状态与不确定性。每条笔记都带 `cite_id` + 页码 + bbox。

## 自查

- 字段没抽到 → 看 `uncertainty` 里的 `fields_not_reported`，不要当成事实。
- 扫描件 → `status=partial` + `no_text_layer`，本 Skill 不做 OCR。
- 加密 → `status=unable`，需解密后重试。
- 核验锚点：用 `cite_id` 在 `evidence` 数组里找到对应页码与 bbox。

## 资源限制

提交包仅含 UTF-8 文本文件；脚本单文件约 20 KB，远低于 500 KB/文件、2 MB 总量上限。无符号链接、无预置答案、无测试 PDF。
