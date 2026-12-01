---
name: nanopub-workbench
description: Turn a paper passage into fine-grained nanopublication assertions with minimal evidence spans, a complete provenance chain and machine-readable JSON-LD plus Turtle export. Use when asked to decompose claims, bind evidence, build nanopublications, extract structured assertions, or export machine-readable scientific statements.
---

# Nanopublication 工作台（细粒度断言版）

## 用途

把论文段落，变成**拆得细、对得上、追得回、读得懂**的 nanopublication 骨架——每条断言可独立判真假、绑定最小证据、带完整来源链、能被下游程序直接解析。

对应题面四个问题：

- **拆得细**：复合句在从句边界拆成原子断言候选，`may`/`可能`、条件、限定范围被带进每条断言，不丢。
- **对得上**：每条断言绑定它所在的最小从句片段作为直接证据，带精确位置（句序/子句序/原文引）；主体和关系方向显式化。
- **追得回**：`paper → authors → year → version → DOI/源 URI` 链路挂在每条断言上，断言有稳定 nanopub URI。
- **读得懂**：同时输出 JSON-LD 风格结构与符合 nanopub 约定（assertion / provenance / pubinfo 三图）的 Turtle 序列化，无需人工清洗。

## 适用条件 / 触发条件

- 输入：论文段落/摘要（case 内嵌 `text`/`manuscript`/`passage`/`abstract`，或 `file`/`path`/`pdf` 引用），可选来源元数据（title/authors/year/version/doi）。
- 任务：断言拆解、证据绑定、nanopublication 生成、结构化导出、断言校验。
- 不适合：扫描版无文本层（会报 `unable`）；非科研断言文本。

## 调用方式

脚本：`scripts/nanopub_workbench.py`（Python 3.10+，纯标准库；PDF 可选 PyMuPDF）。

```bash
python scripts/nanopub_workbench.py \
  --case /input/case.json --out /app/output/result.json \
  --turtle-out /app/output/nanopubs.ttl
```

- `--case`：案例 JSON；来源元数据字段 `title`/`authors`/`year`/`version`/`doi`/`source_id`；正文 `text`/`manuscript`/`passage`。
- `--turtle-out`：可选，单独导出 Turtle 文件（result.json 内也含 `result.turtle`）。
- `--case-id`、`--out`：显式覆盖 ID / 输出路径。
- 退出码恒为 0；状态在 `result.json` 的 `status`。

## 输出结构（result.json）

| 字段 | 内容 |
|---|---|
| `status` | `ok` / `partial` / `unable`（无文本） |
| `result.source` | 来源元数据 + `source_uri`（DOI 优先，否则标题哈希 URN） |
| `result.assertions` | 每条：`assertion_uri`、`text`、`subject`、`relation`、`qualifiers`、`numeric_values`、`evidence`（最小片段+位置）、`confidence_basis`、`nanopub_uri` |
| `result.quality_issues` | over_broad / insufficient_evidence / relation_unconfirmed / subject_unclear / missing_source_metadata，带 severity |
| `result.relation_vocabulary` | 受控关系词表（REPORTS/USES/OUTPERFORMS/SUPPORTS/...） |
| `result.turtle` | nanopub Turtle 序列化（三图结构） |
| `result.statistics` | 断言数、带限定词数、带证据数、错误数 |
| `evidence` / `uncertainty` / `changes` | 证据锚点、不确定项、处理记录 |

原案例 `output_contract` 完整合并进顶层。

## 关系受控词表

REPORTS（默认保守）、USES、COMPARES、OUTPERFORMS、SUPPORTS、CONTRADICTS、DERIVES_FROM、MEASURES、CAUSES、ASSOCIATED_WITH。关系由线索词判定；无线索时设 `REPORTS` 并标 `relation_unconfirmed` 供 Agent 复核，不臆断。

## Agent 应该怎么用

1. 逐条检查 `assertions` 的 `subject` 与 `relation`；`subject_unclear`/`relation_unconfirmed` 的必须人工绑定。
2. 核对 `evidence.text` 确实支撑该断言；`insufficient_evidence` 的补证据或删断言。
3. `qualifiers` 中的限定词（`may`/`可能`/条件）必须保留在成稿断言中，不得丢弃。
4. `over_broad` 的断言需拆分或加限定。
5. 用 `result.turtle`（或 `--turtle-out` 文件）作为机器可读导出；确认三图结构完整。
6. 缺 `year`/`doi`/`authors` 的来源元数据在交付前补齐。

## 相对基础 Agent 的确定性增益

1. **原子化拆句**：在连接词/分号/CJK 标点处拆从句，把整段切成可独立判断的断言，而不是把摘要塞进一个字段。
2. **限定词守恒**：中英文限定词分别识别（中文无 `\b`），百分比等数值完整保留（`12%` 不被截成 `12`）。
3. **最小证据绑定**：每条断言的证据就是它所在的从句片段，带可回指的位置；证据过短即报错。
4. **完整来源链**：DOI/URN + 稳定断言 URI + nanopub URI，去重可追溯。
5. **机器可读导出**：JSON-LD 风格 + 合规 Turtle 三图，下游直接解析。
6. **诚实状态**：无文本报 `unable`，无断言报 quality error，不编造。

## 异常处理

- 扫描版/PDF 无文本层：报 `unable`，`uncertainty` 写明，不产出空壳。
- 证据跨图表：图表引用（`Fig. 2`/`表3`）进 `figure_table_refs`，证据位置标注，不强行绑定。
- 断言找不到支撑片段：`evidence_status` 标记，`insufficient_evidence` 报错。
- 断言与证据冲突：由 quality check 与 Agent 复核处理，脚本不自行裁决。
- 字段缺失：来源元数据缺失进 `quality_issues.warning`，不臆造。
- 重复运行：确定性输出（stable URI 由内容哈希生成），同一输入骨架一致。

## 资源

- `scripts/nanopub_workbench.py`：核心工作台（版本见脚本 `VERSION`）。
- `example/minimal_example.md`：最小示例（示意输出）。
- `README.md`：完整方法与自查。
