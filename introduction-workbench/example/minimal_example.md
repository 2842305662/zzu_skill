# 最小调用示例（示意输出，非真实案例结果）

## 输入 case.json

```json
{
  "case_id": "demo-intro",
  "references": "@article{smith2020, title={Graph neural networks for molecules}, author={Smith, J. and Lee, A.}, year={2020}, journal={Nat. Methods}}",
  "manuscript": "Graph neural networks have been used for molecular property prediction [1].\nHowever, these methods remain limited to small molecules.\nIn this work, we propose a new framework, as shown in Fig. 1.",
  "output_contract": {"schema": "v3"}
}
```

## 调用

```bash
python scripts/intro_workbench.py --case case.json --out result.json
```

## 示意输出（节选）

```json
{
  "case_id": "demo-intro",
  "status": "ready_for_drafting",
  "schema": "v3",
  "result": {
    "library": [
      {"cite_id": "R001", "title": "Graph neural networks for molecules",
       "authors": "Smith, J. and Lee, A.", "year": "2020",
       "venue": "Nat. Methods", "source": "case:references"}
    ],
    "claim_bindings": {
      "bindings": [
        {"claim_id": "C001", "cite_ids": ["R001"], "status": "bound"},
        {"claim_id": "C002", "cite_ids": [], "status": "no_citation"}
      ],
      "never_cited_ids": [], "unresolved_markers": []
    },
    "gap_candidates": {
      "gaps": [
        {"gap_id": "G001", "text": "However, these methods remain limited to small molecules.",
         "supporting_refs": [], "evidence_status": "needs_evidence"}
      ]
    },
    "contribution_alignment": {
      "contributions": [
        {"contribution_id": "K001", "anchors": ["Fig. 1"], "alignment": "anchored"}
      ]
    },
    "coverage": {"total": 1, "cited": 1, "never_cited": [], "metadata_incomplete": []}
  },
  "note": "INTRODUCTION SKELETON, not drafted prose. Agent writes the four sections."
}
```

注意：空白句 C002 因无引用被标 `needs_evidence`，贡献句因 `Fig. 1` 锚点被标 `anchored`——这两处正是基础 Agent 常出错、本工作台锁定之处。

> 以上输出均为示意，真实结果由平台固定案例运行产生。
