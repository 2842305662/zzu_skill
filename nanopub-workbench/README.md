# Nanopublication 工作台 · 使用与方法说明

## 一句话

一个**断言拆解与证据绑定器**：不替你判断科研断言真假，但把论文段落拆成可独立判断的原子断言，给每条绑定最小证据片段和来源链，并导出机器可读的 JSON-LD 结构与 Turtle 三图。

## 为什么这样设计

基础 Agent 做 nanopublication 的真实失败：

1. 把整段摘要塞进一个"断言"字段，无法逐条判断；
2. 复合句的并列/因果被压扁，限定词（`may`/`可能`）丢失；
3. 证据是整段而非最小充分片段，无法回原文定位；
4. 来源元数据（作者/年份/版本/DOI）残缺，追不回原文；
5. 导出格式随意，下游要人工清洗。

本 Skill 把可程序化保证的部分（原子拆句、限定词守恒、最小证据、来源链、序列化）做成脚本，语义判断（主体/关系是否正确）留给 Agent 复核。

## 快速开始

```bash
python scripts/nanopub_workbench.py --case case.json \
  --out result.json --turtle-out nanopubs.ttl
```

`case.json` 关键字段：

- 正文：`text` / `manuscript` / `passage` / `abstract`（字符串或数组）；或 `file`/`path`/`pdf` 引用。
- 来源元数据：`title` / `authors`（数组或字符串）/ `year` / `version` / `doi` / `source_id` / `data_source`。
- `output_contract`：平台字段契约，原样保留进结果。

## 拆解与绑定规则

- **拆句**：先按句末标点切句（保护 `Fig.`/`et al.` 等缩写点），再在连接词（but/however/because/which… 及中文"但/然而/因为/因此"）和分号、CJK 标点处切从句。
- **限定词**：英文 `\b` 词、中文独立匹配（中文无单词边界），`may`/`可能`/条件/百分比完整保留进断言。
- **关系判定**：10 类受控词表按线索词判定；无线索设 `REPORTS` 并标 `relation_unconfirmed`，不臆断。
- **证据**：每条断言的最小证据就是它所在的从句原文，带句序/子句序/字符位置/引文。
- **来源 URI**：DOI 优先（`doi:...`），否则标题+ID 的哈希 URN；断言 URI 由内容哈希稳定生成。

## 输出（result.json）

- `result.source`：来源元数据 + `source_uri`。
- `result.assertions`：断言数组（URI/文本/主体/关系/限定词/数值/证据/置信依据/nanopub_uri）。
- `result.quality_issues`：over_broad / insufficient_evidence / relation_unconfirmed / subject_unclear / missing_source_metadata。
- `result.relation_vocabulary`：受控关系词表。
- `result.turtle`：nanopub Turtle（assertion / provenance / pubinfo 三图）。
- `result.statistics`、`evidence`、`uncertainty`、`changes`、`status`。

## Turtle 三图结构

每条 nanopublication 含三图：

- `#assertion`：claim / subject / relation / evidence
- `#provenance`：hasSource / evidenceLocation
- `#pubinfo`：created（占位时间，非基准事实）/ engine

前缀 `np`（nanopub 约定）、`dct`、`ex` 已声明。

## 状态机

| status | 含义 |
|---|---|
| `ok` | 断言已抽取、证据完整 |
| `partial` | 有断言但有硬错误（如证据过短） |
| `unable` | 无输入文本（扫描版/空材料） |

退出码恒为 0，真实状态在 `status`。

## 自查方法

1. `assertions` 数量与段落可独立判真的断言数相符，URI 唯一。
2. 每条 `qualifiers` 中的限定词在成稿断言里仍在。
3. `evidence.text` 是原文从句，`evidence_status=locatable`。
4. `subject`/`relation` 已复核（`subject_unclear`/`relation_unconfirmed` 已处理）。
5. `turtle` 三图齐全、无空 `ex:` 关系、可被 Turtle 解析器读取。
6. 重复运行两次，`result` 完全一致（稳定哈希 URI）。

## 适用范围与限制

适合中英文科研段落的断言拆解与结构化；不适合扫描版无文本层、非科研断言文本。关系是浅层线索判定，复杂语义需 Agent 复核；主体 Guess 对无显式主语的从句标 `subject_unclear`，不强行指定。

## 版本

脚本版本见 `nanopub_workbench.py` 顶部 `VERSION`。纯标准库；PDF 输入需 PyMuPDF。测试为开发者自测，不随提交包提供。
