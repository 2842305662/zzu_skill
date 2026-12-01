---
name: literature-kg-evidence
description: Build an auditable, queryable knowledge graph from one or more real research papers. Surfaces candidate entities and relations with stable paragraph anchors, explicit alias-merge candidates with cross-paper guard rails, evidence-bound relations using a controlled vocabulary, and deterministic graph queries that never fabricate answers. Use when asked to extract entities/relations from literature, build a literature knowledge graph, bind evidence to nodes/edges, align aliases across papers, or query a paper graph with traceable sources.
---

# 文献知识图谱工作台（证据绑定 + 跨篇守护版）

## 用途

把一批真实论文，变成**能查询、能回链、能被复核**的知识图谱骨架，而不是一张凭常识补全的概念网。

解决题面四个核心问题：

- **抽得准**：候选实体只取自材料中真实出现的字面片段（缩写定义、类型线索词），不凭常识补造。
- **连得对**：候选关系只在线索词真实出现处生成，用受控关系词表 + 方向 + 作者/转述极性，不把共现或推测当直接证据。
- **对得齐**：别名归一候选带**显式依据**（缩写=全称、同形归一），跨篇同形一律标 `needs_review`，**绝不自动合并**——通用术语不代表同一物理样品/模型实例/数据集/实验条件。
- **查得到、回得去**：每个节点、每条边带 `source_id` + `paragraph_id` + 原文短引；查询无匹配返回 `unresolved` 并说明未编造。

## 适用条件 / 触发条件

- 输入是结构化论文材料：`corpus-manifest.json`、`material.json`、`primary-material.json`、`secondary-material.json`，或 case 内联 `sources`，或纯文本/Markdown/XML。
- 任务涉及：实体关系抽取、别名归一、来源绑定、图谱导出、关系查询、增量更新。
- 不适合：只有单句且无任何实体类型线索的材料（会返回 partial 并说明）；需要输出特定专有序列化格式（如 Nanopublication RDF）的任务。

## 调用方式

脚本：`scripts/kg_workbench.py`（纯标准库，Python 3.10+，无第三方依赖）。

```bash
python scripts/kg_workbench.py \
  --case /input/case.json \
  --task /input/task.md \
  --out /app/output/result.json \
  --queries "GNN" "PLA" "type:method"
```

- `--case`：案例 JSON；脚本从中读 `sources`/`papers` 内联材料，或递归定位同目录的 material 文件。
- `--task`：task.md（可选，供 Agent 读取任务口径；脚本本体不依赖其内容）。
- `--out`：结果 JSON 路径；脚本自动建目录。
- `--queries`：要执行的查询（可选）；不给时按发现的实体类型自动生成。
- 退出码恒为 0；运行状态写在 `result.json` 的 `status`，不让 Agent 误判为崩溃。

## 输出结构（result.json）

| 字段 | 内容 |
|---|---|
| `case_id` / `input_id` | 输入标识 |
| `status` | `ok` / `partial` / `unable` |
| `version` | 脚本版本 |
| `result.sources` | 每篇来源的 `source_id`、DOI、标题、作者、正文字数 |
| `result.anchors` | 稳定段落锚点：`paragraph_id`(`Pxxx-paryyy`)、`source_id`、原文短引 |
| `result.candidate_entities` | 候选实体：label、type、form、evidence[]、aliases[]、status |
| `result.candidate_relations` | 候选关系：relation_type、cue、方向待绑定、polarity、evidence |
| `result.alias_groups` | 别名归一候选：labels、依据、cross_paper、decision、reason |
| `result.graph_skeleton` | 可直接编辑的 nodes/edges 骨架（id/label/type/evidence/status） |
| `result.queries_executed` | 查询结果子图 + 证据，无匹配标 `unresolved` |
| `relation_vocabulary` | 受控关系词表（含定义） |
| `evidence_policy` | 证据与位置口径说明（JATS 段落 ID，非 PDF 页码） |
| `consistency_checks` | 8 项一致性检查（多来源、跨篇守护、关系绑定、实体证据等） |
| `uncertainty` | 材料缺口与异常 |
| `changes` | 处理记录 |
| `output_contract` | 若 case 提供，原样保留其全部字段 |

### 锚点与证据格式

```json
{"paragraph_id": "P001-par003", "source_id": "paper_A", "doi": "...",
 "text": "原文段落", "quote": "原文短引（≤160字）"}
```

`paragraph_id` 在每个来源内部稳定唯一（`P<来源序>-par<段序>`）。题面明确：位置是组织方 JATS 段落 ID，**不是 PDF 页码**；本工作台不自建页码冒充原 PDF 页。

### 受控关系词表

`USES` / `COMPARES` / `OUTPERFORMS` / `SUPPORTS` / `CONTRADICTS` / `DERIVES_FROM` / `MEASURES` / `AUTHOR_OF` / `REPORTS`。每条关系带 `polarity`（`author_claim` 作者自述 / `reported` 转述）与方向，Agent 需据原文把 `subject`/`object` 绑定到具体节点。

## 关键方法（相对基础 Agent 的增益）

1. **稳定段落锚点**：把多来源文本切成带 `source_id`+`paragraph_id`+短引的锚点，Agent 的每个节点/边都能回到原文。基础 Agent 常把跨篇内容混成一段、无稳定定位。
2. **保守候选抽取**：缩写定义（中英文、ABBR(full) 与 full(ABBR) 双向）与类型线索词只取字面片段；抽不到就标 `needs_review`。基础 Agent 会用常识补全不存在的实体和数值。
3. **显式别名归一 + 跨篇守护**：用并查集把缩写/全称/同形聚成候选组，给出合并依据；**跨篇同形一律 needs_review**，并在 reason 中写明"不同论文样品/模型/数据集/条件不得强制合并"。这正是题面输入修订反复强调的边界。
4. **受控关系抽取**：只在关系线索词出现处生成候选，带方向与极性，subject/object 留空由 Agent 依据原文绑定——脚本绝不替 Agent 编造关系两端。
5. **证据绑定的可查询导出**：graph_skeleton 的 nodes/edges 天然带 evidence，查询执行器返回子图 + 证据，无匹配标 unresolved。基础 Agent 的查询往往是"看起来对"但无证据。
6. **确定性、可复现**：同一输入两次运行的锚点与实体集合完全一致（已回归验证）；`output_contract` 原样保留；状态机 honest，异常不崩。

## 异常与限制

- 无材料 / 无正文 → `status=unable`，`uncertainty` 写明 `no_material_found` / `empty_text`。
- 无任何候选实体 → `status=partial`，提示检查输入。
- 段落少但有实体 → `status=ok`，附"段落较少、确认覆盖"提示。
- 跨篇同名/同形 → 别名组标 `cross_paper=true`、`decision=needs_review`，不自动合并。
- 查询无匹配 → `status=unresolved`、`evidence=[]`，明确"未编造结果"。
- 脚本不生成语义图谱的最终节点/边，也不编造任何实体、关系、数值或来源；这些由 Agent 依据锚点判断并填入 `graph_skeleton`。

## 最小示例

见 `example/minimal_example.md`（示意输出，非评测案例结果）。
