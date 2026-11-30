# 最小调用示例（示意输出，非评测案例结果）

## 输入

`case.json`：

```json
{"case_id": "demo-001", "input_id": "demo-001", "pdf": "/abs/path/paper.pdf"}
```

## 调用

```bash
python scripts/paper_notes.py --case case.json --out result.json
```

控制台输出：

```json
{"status": "ok", "card_fields": 6, "section_notes": 4, "knowledge_points": 9, "out": "result.json"}
```

## 示意输出（节选，字段值仅为示例）

```json
{
  "case_id": "demo-001",
  "status": "ok",
  "result": {
    "paper_card": {
      "research_question": {
        "label": "研究问题 / 论文目标",
        "value": "Research question: can molecular structure predict crystallization behavior?",
        "anchors": [{"cite_id": "p01-B005", "page": 1, "bbox": [60, 210, 288, 320], "role": "body", "quote": "..."}],
        "status": "found"
      },
      "bibliography": {"label": "参考文献条目数", "value": 0, "status": "not_reported", "anchors": []}
    },
    "section_notes": [
      {
        "section": "2 Methods",
        "level": 1,
        "page": 1,
        "summary": "We use a graph neural network with 3 layers...",
        "anchor": {"cite_id": "p01-B009", "page": 1, "bbox": [...], "role": "heading"},
        "evidence_anchors": [{"cite_id": "p01-B010", "page": 1, "bbox": [...], "role": "body"}],
        "status": "found"
      }
    ],
    "knowledge_points": [{"term": "GNN = graph neural network", "kind": "abbreviation", "anchor": {...}}]
  },
  "evidence": [{"cite_id": "p01-B001", "page": 1, "bbox": [...], "role": "heading"}],
  "uncertainty": ["fields_not_reported: bibliography"],
  "changes": ["section_alignment: followed_paper_own_section_tree", "anchors: every_note_links_to_cite_id_page_bbox"]
}
```

> 以上数值、bbox、文本均为演示占位，不代表任何真实论文，也不是评测案例答案。
