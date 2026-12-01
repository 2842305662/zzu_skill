# 最小调用示例（示意输出，非真实案例结果）

## 输入 case.json + train.yaml

```json
{
  "case_id": "demo-methods",
  "config_file": "train.yaml",
  "manuscript": "First, we preprocess the data. We train on GPU with Python 3.10 and seed 42. We set learning rate = 0.001 and epochs = 100. The baseline is compared under the same budget."
}
```

```yaml
# train.yaml
learning_rate: 0.001
epochs: 100
seed: 42
```

## 调用

```bash
python scripts/methods_workbench.py --case case.json --out result.json
```

## 示意输出（节选）

```json
{
  "case_id": "demo-methods",
  "status": "ready_for_drafting",
  "result": {
    "elements": {
      "elements": {
        "steps": {"label": "方法步骤", "status": "covered",
                  "evidence_sentences": [{"sent": "First, we preprocess the data.", "gap_cue": false}],
                  "draft": ""},
        "dataset": {"label": "数据集与划分", "status": "missing", "draft": ""}
      },
      "missing": ["dataset"]
    },
    "parameter_table": {
      "params": [
        {"param_id": "P001", "name": "learning_rate", "value": "0.001",
         "numeric": "0.001", "source": "file:train.yaml (config_file)", "source_status": "extracted"},
        {"param_id": "P002", "name": "seed", "value": "42",
         "numeric": "42", "source": "file:train.yaml (config_file)"}
      ]
    },
    "number_alignment": {"matched_values": ["0.001", "42", "100"], "prose_only_values": []},
    "reproduction_checklist": {
      "checklist": [
        {"item": "seed", "status": "present"},
        {"item": "commands", "status": "missing"}
      ]
    },
    "gap_questions": [
      {"q_id": "Q001", "type": "missing_element", "question": "请补充数据集与划分的具体内容或指出材料来源。"},
      {"q_id": "Q002", "type": "reproducibility", "question": "复现清单缺少 commands，请提供该信息或标注为未说明。"}
    ]
  },
  "note": "METHODS SKELETON, not drafted prose. Never invent parameters or numbers."
}
```

注意：Python 3.10 是软件版本，未被误列为"无来源数值"；缺失的 `dataset` 要素和 `commands` 变成追问问题，而不是被脚本编造。

> 以上输出均为示意，真实结果由平台固定案例运行产生。
