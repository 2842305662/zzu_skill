# 最小调用示例（示意输出，非评测案例结果）

## 输入

`case.json`：

```json
{"case_id": "demo-001", "input_id": "demo-001", "pdf": "/abs/path/paper.pdf"}
```

## 第一步：生成骨架

```bash
python scripts/translate_workbench.py --case case.json --out result.json
```

控制台：`{"status": "needs_translation", "segments": 6, "terms": 5, "protected_total": 12, "out": "result.json"}`

## 骨架输出（节选）

```json
{
  "case_id": "demo-001",
  "status": "needs_translation",
  "result": {
    "glossary": [
      {"term": "GNN", "occurrence": 6, "meaning_hint": "Graph Neural Networks",
       "suggested_translation": "", "locked": false}
    ],
    "segments": [
      {
        "seg_id": "S001",
        "role": "body",
        "source": "The GNN model achieves 91.3% accuracy on 240 samples [1].",
        "source_anchor": {"cite_id": "p01-B005", "page": 1, "bbox": [60, 210, 288, 280], "block_id": "p01-b3", "column": "left"},
        "translation": "",
        "translation_status": "pending",
        "term_hits": ["GNN"],
        "protected_tokens": [
          {"kind": "number", "text": "91.3%"},
          {"kind": "number", "text": "240"},
          {"kind": "citation", "text": "[1]"}
        ],
        "self_check": ["核对所有数字与单位逐字保留", "核对文献引用编号/作者年不变"],
        "note": ""
      }
    ]
  },
  "evidence": [{"seg_id": "S001", "cite_id": "p01-B005", "page": 1, "bbox": [60, 210, 288, 280]}],
  "uncertainty": []
}
```

## 第二步：Agent 回填（示意）

```json
{
  "suggested_translation": "图神经网络（GNN）",
  "locked": true,
  "translation": "该 GNN 模型在 240 个样本上达到 91.3% 的准确率 [1]。",
  "translation_status": "translated",
  "note": "GNN 用术语表锁定译名；91.3%、240、[1] 逐字保留"
}
```

> 以上文本、bbox、译法均为演示占位，不代表任何真实论文，也不是评测案例答案。
