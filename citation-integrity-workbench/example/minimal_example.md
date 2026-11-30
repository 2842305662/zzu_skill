# 最小调用示例（示意，非平台正式案例结果）

> 以下内容仅说明接口和流程，所有数值和文献均为构造的示例，不代表评测案例。

## 输入

`/input/case.json`：

```json
{"case_id": "demo", "output_contract": {"case_id": "demo", "report_format": "json"}}
```

`/input/library.bib`：

```bibtex
@article{smith2020,
  title={Deep learning for polymers}, author={Smith, John and Doe, Jane},
  journal={J Polym Sci}, year={2020}, volume={58}, number={4}, pages={512-520},
  doi={10.1002/pol.2020.1234}
}
@article{smith2020preprint,
  title={Deep learning for polymers}, author={Smith, John and Doe, Jane},
  journal={arXiv preprint}, year={2020}, volume={58}, number={4}, pages={512-520}
}
```

`/input/manuscript.txt`：节选

```text
Recent studies show that deep learning significantly improves accuracy [1].
However the sample size is limited. The accuracy reaches 91.3% [2].
```

## 调用

```bash
python scripts/citation_workbench.py --case /input/case.json --input-dir /input --out /app/output
```

控制台（示意）：

```json
{"status": "ok", "files": 2, "records": 2, "clusters": 1, "claims": 2, "markers": 2}
```

## 输出（节选，字段值仅示意）

`result.json`：

```json
{
  "case_id": "demo",
  "status": "ok",
  "report_format": "json",
  "result": {
    "library": {
      "deduplication": {
        "clusters": [{"cluster_id": "C001", "size": 2, "merged": true,
                      "keep_index": 0, "title": "Deep learning for polymers"}]
      }
    },
    "renumbering": {"old_to_new": {"1": 1, "2": 1}, "new_count": 1},
    "consistency": {"cited_numbers": [1, 2], "dangling_citations": [],
                    "uncited_references": []},
    "editable_manuscript": {"insertion_proposals": [], "renumber_edits": [
      {"old": "[2]", "new": "[1]", "reason": "renumber_after_dedup"}]}
  }
}
```

`manuscript_edited.md`：正文 `[2]` 已改为 `[1]`，文末附归并后的新文献表和"引用插入建议（未应用）"区。

## 说明

- 示例里两条记录因"题名归一化相同 + 首作者相同 + 年份差 0"被合并（`signals: title_exact, first_author_exact:smithjohn, year_diff:0`），`[2]` 回写为 `[1]`。
- 插入建议区只在有"需来源但未挂引用"的句子时出现，且明确标注 `proposal_only`，需 Agent 确认后使用。
- 本示例用构造数据演示流程，正式案例由平台提供，参赛者不提交预制答案。
