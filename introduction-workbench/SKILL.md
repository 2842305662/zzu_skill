---
name: introduction-workbench
description: Build an auditable introduction and related-work section skeleton with claim-citation binding, evidence-backed gap derivation, related-work grouping by axis, contribution-to-figure alignment and citation coverage checks. Use when asked to write an introduction, organize related work, derive a research gap, state contributions, or verify citation coverage for a paper.
---

# 引言与相关工作工作台（证据绑定版）

## 用途

把真实科研材料，变成**能直接写进论文**的引言骨架——四部分齐全、彼此承接，每一条论断、空白、贡献都能回到来源，而不是"近年来受到广泛关注"式的空转铺垫。

对应题面四个问题：

- **立得住**：研究背景里的每条论断都尝试绑定引用；无引用的论断被标出，逼迫 Agent 补来源或标为作者判断。
- **分得清**：相关工作按问题/方法/数据评价三条轴线给出分组候选，Agent 在同一维度上比较，而不是逐篇摘要拼接。
- **说得实**：研究空白只从材料里显式的局限/未解决问题陈述推导，每条带支撑引用；材料里没有就标 `no_gap_statement_found`，绝不编造。
- **对得上**：贡献陈述强制对齐图表/实验锚点，无锚点标 `needs_evidence`；引用覆盖（已引/从未引用/元数据不全）逐条列清。

## 适用条件 / 触发条件

- 输入：文献库（BibTeX/RIS/JSON/GB7714 或 case 内嵌记录）+ 正文材料（背景/相关工作/引言稿）。
- 任务：写引言、整理相关工作、推研究空白、写贡献、核对引用覆盖。
- 不适合：非文字材料；要求凭空生成研究内容。

## 调用方式

脚本：`scripts/intro_workbench.py`（Python 3.10+，纯标准库；PDF 可选 PyMuPDF）。

```bash
python scripts/intro_workbench.py \
  --case /input/case.json --task /input/task.md \
  --out /app/output/result.json
```

- `--case`：案例 JSON；文献库字段 `references`/`bibliography`/`library`/`works`，正文字段 `manuscript`/`background`/`related_work`/`introduction`；也可通过 `file`/`path` 引用 `.bib`/`.ris`/`.json`/`.txt`/`.md`/`.pdf`。
- `--case-id`、`--out`：显式覆盖 ID / 输出路径。
- 退出码恒为 0；状态在 `result.json` 的 `status`。

## 输出结构（result.json）

| 字段 | 内容 |
|---|---|
| `status` | `ready_for_drafting`（骨架就绪）/ `partial`（缺文献库或正文） |
| `result.library` | 文献记录：`cite_id`、title/authors/year/venue/doi、`source` 来源溯源 |
| `result.claims` | 论断：`claim_id`、text、citation_markers、fig_tab_refs、gap/contrib cue、group_candidates |
| `result.claim_bindings` | 每条论断的引用绑定：`cite_ids`、`status`（bound/no_citation/unresolved_marker）、`never_cited_ids` |
| `result.related_work_groups` | 按 problem/method/data 轴的分组候选（需 Agent 确认） |
| `result.gap_candidates` | 空白候选：`supporting_refs`、`evidence_status`；无据则 `no_gap_statement_found` |
| `result.contribution_alignment` | 贡献条目：`anchors`（图表号）、`alignment`；无锚点标 `needs_evidence` |
| `result.coverage` | total/cited/never_cited/metadata_incomplete/unresolved_markers |
| `evidence` / `uncertainty` / `changes` | 每条文献的证据、诚实的不确定项、处理记录 |

原案例 `output_contract` 字段完整合并进顶层。

## Agent 应该怎么写

1. 用 `library` 建术语与记号约定；确认 `cite_id` 与正文引用编号的对应。
2. 按 `claim_bindings` 写背景：每条论断要么有 `cite_ids`，要么明确标为作者判断，不要裸奔断言。
3. 用 `related_work_groups` 组织相关工作：同一轴上比较各工作的结论、适用条件与局限。
4. 用 `gap_candidates` 写研究空白：必须由 `supporting_refs` 推出；若 `no_gap_statement_found`，从已引工作的共同限制推导并说明依据，不要生造。
5. 用 `contribution_alignment` 写贡献：每条都对上 `anchors`（图表/实验）；`needs_evidence` 的要么补锚点，要么降级为作者判断。
6. 对照 `coverage`：处理 `never_cited` 与 `metadata_incomplete`，核对 `unresolved_markers`。

## 相对基础 Agent 的确定性增益

1. **引用—论断绑定**：数字引用 `[1]` 按整数归一化绑定 `R001`（`Fig. 1` 不再被误切成两句），作者年引用模糊匹配；绑定状态显式化。
2. **空白不编造**：只有出现局限/未解决线索且带支撑引用的句子才成为 gap 候选；无据明确标注，堵住"编研究空白"。
3. **贡献—证据对齐**：贡献必须对齐图表/实验锚点，否则标 `needs_evidence`，堵住"夸大贡献"。
4. **分组候选**：按三条轴线程序化给分组候选，避免逐篇罗列。
5. **覆盖核验**：已引/从未引/元数据不全/悬空标记一次列清，可逐条复核。
6. **诚实状态**：缺文献库或正文报 `partial`，不产出空壳成稿。

## 异常处理

- 空文献库：`status=partial`，`uncertainty` 写明，不编造引用。
- 无正文：报 `no_body_text_found`，不产出论断。
- 元数据不全（缺作者/年份/来源）：进 `coverage.metadata_incomplete`，逐条提示核对。
- 悬空引用标记（如 `[5]` 但库里只有 2 条）：进 `unresolved_markers`，不静默丢弃。
- 编码混乱：UTF-8 失败回退 GB18030。
- 重复运行：确定性输出，同一输入骨架一致。

## 资源

- `scripts/intro_workbench.py`：核心工作台（版本见脚本 `VERSION`）。
- `example/minimal_example.md`：最小示例（示意输出）。
- `README.md`：完整方法与自查方法。
