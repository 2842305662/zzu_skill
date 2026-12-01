# 文献知识图谱工作台（literature-kg-evidence）

从真实论文材料构建**可查询、可回链、可复核**的知识图谱骨架。核心是确定性骨架：稳定段落锚点、保守候选实体/关系、显式别名归一与跨篇守护、受控关系词表、证据绑定查询。语义判断留给 Agent，脚本绝不编造实体、关系或数值。

## 文件

- `SKILL.md`：Skill 本体（YAML frontmatter、触发条件、调用方式、输出结构、方法增益、限制）。
- `scripts/kg_workbench.py`：核心脚本，纯标准库，Python 3.10+，版本 3.0.0。
- `example/minimal_example.md`：最小调用示例与示意输出。
- `GITHUB_URL.txt`：公开作品链接。

## 快速开始

```bash
python scripts/kg_workbench.py --case case.json --out result.json \
  --queries "GNN" "PLA" "type:method"
```

输入 `case.json` 支持两种方式提供材料：

1. 内联：`{"case_id": "...", "sources": [{"source_id": "pA", "doi": "...", "text": "..."}]}`
2. 文件：case 所在目录放 `primary-material.json` / `secondary-material.json` / `material.json` / `corpus-manifest.json`，每份含 `source_id`、`text` 或 `paragraphs`。

## 输出要点

`result.json` 里 `status` 为 `ok`/`partial`/`unable`（退出码恒 0）。关键字段：

- `result.anchors`：稳定段落锚点（source_id + paragraph_id + 原文短引）。
- `result.candidate_entities` / `candidate_relations`：保守候选，均带证据。
- `result.alias_groups`：别名归一候选，跨篇同形标 `needs_review`，不自动合并。
- `result.graph_skeleton`：可编辑的 nodes/edges。
- `result.queries_executed`：查询结果子图 + 证据，无匹配标 `unresolved`。
- `consistency_checks`：8 项一致性检查。
- `output_contract`：case 提供时原样保留。

## 设计原则

- **只做确定性骨架**：脚本只抽字面出现的候选，不替 Agent 做语义决断。
- **跨篇守护**：通用方法/材料术语跨篇同形不代表同一对象，绝不强制合并。
- **位置口径**：JATS 段落 ID，不是 PDF 页码；不自建页码冒充原文。
- **证据优先**：每个节点/边/查询都能回到原文片段。
- **诚实状态**：异常写进 `uncertainty`，不崩、不编造。

## 测试

项目根目录（非提交包）有 `test_kg_full.py`（端到端）与 `test_kg_edge.py`（9 项边界），全部通过后再提交。
