# 最小调用示例（示意输出，非评测案例结果）

## 输入 case.json

```json
{
  "case_id": "demo-001",
  "sources": [
    {
      "source_id": "paper_A",
      "doi": "10.1000/demoA",
      "title": "GNNs for Polymer Prediction",
      "text": "We propose a graph neural network (GNN) framework for predicting polylactic acid (PLA) crystallinity. The GNN model uses molecular graphs and outperforms the baseline regression method on accuracy."
    },
    {
      "source_id": "paper_B",
      "doi": "10.1000/demoB",
      "title": "RAG for Materials Mining",
      "text": "We apply retrieval-augmented generation (RAG) to extract material properties. Compared with keyword search, RAG achieves higher recall on the materials dataset."
    }
  ],
  "output_contract": {"answer_format": "graph", "max_nodes": 100}
}
```

## 调用

```bash
python scripts/kg_workbench.py --case case.json --out result.json \
  --queries "GNN" "RAG" "type:metric"
```

## 示意输出（节选，字段结构示意）

```json
{
  "case_id": "demo-001",
  "status": "ok",
  "version": "3.0.0",
  "result": {
    "sources": [
      {"source_id": "paper_A", "doi": "10.1000/demoA", "char_count": 187},
      {"source_id": "paper_B", "doi": "10.1000/demoB", "char_count": 151}
    ],
    "anchors": [
      {
        "paragraph_id": "P001-par001",
        "source_id": "paper_A",
        "quote": "We propose a graph neural network (GNN) framework for predicting polylactic acid (PLA) crystallinity."
      }
    ],
    "candidate_entities": [
      {
        "label": "GNN",
        "type": "method",
        "form": "short",
        "aliases": ["graph neural network"],
        "status": "candidate",
        "evidence": [
          {"source_id": "paper_A", "paragraph_id": "P001-par001", "basis": "abbr_definition:GNN=graph neural network"}
        ]
      }
    ],
    "candidate_relations": [
      {
        "relation_type": "OUTPERFORMS",
        "cue": "outperforms",
        "subject": null,
        "object": null,
        "status": "candidate_needs_binding",
        "polarity": "author_claim",
        "evidence": [{"source_id": "paper_A", "paragraph_id": "P001-par002"}]
      }
    ],
    "alias_groups": [
      {
        "labels": ["GNN", "graph neural network"],
        "cross_paper": false,
        "decision": "candidate_merge",
        "rationale": "explicit abbreviation definition; Agent must confirm same real-world object"
      }
    ],
    "graph_skeleton": {"nodes": [], "edges": []},
    "queries_executed": [
      {"query": "GNN", "status": "ok", "evidence": [{"source_id": "paper_A", "paragraph_id": "P001-par001"}]}
    ]
  },
  "consistency_checks": [
    {"check": "multi_source", "status": "pass", "detail": "2 source(s)"}
  ],
  "output_contract": {"answer_format": "graph", "max_nodes": 100}
}
```

> 说明：`graph_skeleton.nodes/edges` 与 `candidate_relations.subject/object` 留空，是为让 Agent 依据锚点自行判定并填入，脚本不代替语义判断、不编造关系两端。
