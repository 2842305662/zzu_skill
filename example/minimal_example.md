# 最小调用示例

以下为**示意**，不是正式案例结果。

## 输入

`case.json`：

```json
{
  "case_id": "demo",
  "pdf": "/tmp/demo.pdf",
  "output_contract": {"answer": ""}
}
```

## 调用

```bash
python /skills/weekly-skill/scripts/pdf_readorder.py \
  --case /tmp/case.json \
  --out /app/output/result.json
```

## 示意输出

```json
{
  "case_id": "demo",
  "input_id": "demo",
  "status": "ok",
  "answer": "",
  "result": {
    "blocks": [
      {
        "block_id": "p1-b3",
        "text": "Abstract ...",
        "page": 1,
        "bbox": [72, 90, 300, 150],
        "column": "left"
      }
    ],
    "headings": [
      {"text": "1 Introduction", "page": 1, "level": 1}
    ],
    "dropped": []
  },
  "evidence": [
    {"block_id": "p1-b3", "page": 1, "bbox": [72, 90, 300, 150], "region": "left"}
  ],
  "uncertainty": [],
  "changes": ["read_order: left-column-before-right-column"]
}
```

注意：示意输出仅说明字段结构，不代表任何真实论文内容或正式评测结果。
