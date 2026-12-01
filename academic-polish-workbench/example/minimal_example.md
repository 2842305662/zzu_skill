# 最小调用示例（示意输出，非真实案例结果）

## 输入 case.json

```json
{
  "case_id": "demo-01",
  "manuscript": "Graph neural networks (GNN) may improve accuracy by 12% [3].\nThe method significantly outperforms the baseline in Table 2.",
  "glossary": [{"term": "Graph neural networks", "translation": "图神经网络", "locked": true}],
  "output_contract": {"score_schema": "v2"}
}
```

## 阶段一：生成骨架

```bash
python scripts/polish_workbench.py --case case.json --phase polish --out result.json
```

示意输出（节选，`result.json`）：

```json
{
  "case_id": "demo-01",
  "status": "ready_for_polish",
  "score_schema": "v2",
  "result": {
    "segments": [
      {
        "seg_id": "S001",
        "source": "Graph neural networks (GNN) may improve accuracy by 12% [3].",
        "revised": "",
        "change_type": "",
        "reason": "",
        "term_hits": ["Graph neural networks"],
        "protected_tokens": [
          {"kind": "number", "text": "12%", "norm": "12%"},
          {"kind": "citation", "text": "[3]", "norm": "[3]"}
        ],
        "strength_fingerprint": {"hedge": ["may"]},
        "self_check": ["核对数字与单位逐字保留", "核对引用编号/作者年不变", "核对限定强度不被加强或削弱"]
      },
      {
        "seg_id": "S002",
        "source": "The method significantly outperforms the baseline in Table 2.",
        "revised": "",
        "change_type": "",
        "reason": "",
        "protected_tokens": [{"kind": "figure_table", "text": "Table 2", "norm": "table2"}],
        "strength_fingerprint": {"booster": ["significantly"]},
        "self_check": ["核对图表号/公式编号/符号不变", "核对限定强度不被加强或削弱"]
      }
    ]
  },
  "note": "POLISHING SKELETON. 请 Agent 填写 revised/change_type/reason。"
}
```

注意：`revised` 全空，说明脚本没有编造润色文本；`12%`、`[3]`、`Table 2` 与 `may`/`significantly` 已被登记为必须守住的对象。

## 阶段二：Agent 填写 + 反向校验

Agent 将两个 segment 的 `revised` 改为润色后文本，`change_type` 填 `term`/`grammar`，`reason` 填修改理由，然后：

```bash
python scripts/polish_workbench.py --case case.json --phase verify --out result.json
```

若 Agent 把 `12%` 误改成 `20%`、把 `may` 删掉，示意校验结果：

```json
{
  "status": "needs_revision",
  "result": {
    "verification": {
      "errors": 1,
      "reviews": 1,
      "issues": [
        {"severity": "error", "seg_id": "S001", "type": "protected_token_lost",
         "detail": "number=12% expected 1 found 0"},
        {"severity": "review", "seg_id": "S001", "type": "strength_shift",
         "class": "hedge", "before": {"may": 1}, "after": {}}
      ],
      "summary": "2/2 segments revised; 1 hard errors, 1 review items, 0 warnings."
    }
  }
}
```

若保守润色（数字/引用/强度全部保留），则 `errors=0`，状态为 `verified` 或 `verified_with_review`。

> 以上输出均为**示意**，真实结果由平台固定案例运行产生。
