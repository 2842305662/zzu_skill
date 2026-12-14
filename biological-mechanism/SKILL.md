---
name: biological-mechanism-pathway
description: Create or source-preservingly edit biological mechanism and pathway figures from actual papers and case materials. Use for Figure 3/figure03 evidence tracing, gene/protein/complex naming, activation/inhibition/binding/modification/transport, compartments and membranes, branches and feedback, legends, editable SVG, genuine PNG/PDF exports and contract-complete result.json.
---

# Biological mechanism and pathway figures

Treat the figure as a set of source-bound biological claims. Never generate scientific semantics from an image prompt or domain prior. The actual `/input/case.json`, `/input/task.md`, original output contract and supplied paper take precedence over these defaults.

## 1. Contract first; checkpoint real artifacts early

Inputs are under `/input`, temporary work under `/app/work`, deliverables under `/app/output`; this skill is installed at `/skills/weekly-skill`.

1. Read all of `case.json` and `task.md`; inventory supplied files and inspect `environment/resources.yaml` when present. Copy `case_id` exactly and preserve every original `output_contract` field, nested type, enum and path convention. Do not assume filenames from this guide.
2. Read actual materials rather than inferring content from labels. For PDFs, use text extraction **and rendered page inspection**: extracted text alone misses arrows, panels and membrane placement.
3. Create work/output directories and initialize an honest skeleton:

```bash
python /skills/weekly-skill/scripts/figure_tools.py init-result \
  --case /input/case.json --output /app/output/result.json
```

If `additionalProperties` is false, keep top-level keys to contracted fields plus `case_id`; put extra records in companion files. Empty skeleton fields are incomplete work. Record partial/failed detail in `run_status.json` when the contract has no status field.
4. Hash the source versions:

```bash
python /skills/weekly-skill/scripts/figure_tools.py hash \
  /input/case.json /input/task.md /input/materials \
  --json /app/work/input_manifest.json
```

5. Save a minimal source-correct editable SVG plus genuine exports early, then improve. Suggested 900-second budget: contract/target evidence by 120 s; first artifact group by 330 s; complete semantic content by 650 s; final review and contract closure by 820 s. Do not sacrifice basic deliverables for decoration.

## 2. Lock the Figure 3 / figure03 evidence chain

When the work order names `figure03`, Figure 3, or a panel of it, establish this chain before drawing:

**paper identity and supplied version/hash → exact main Figure 3 and panel/PDF page → caption and associated results/methods → entity and relation IDs → final SVG element IDs.**

- Distinguish main Figure 3 from Extended Data/Supplementary Figure 3 and from a file merely named `figure03`.
- Record title/DOI only when actually verified in supplied material. Inspect original labels, arrowheads/bars, compartments, legend and caption at usable magnification.
- Use caption/body text to resolve graphical ambiguity, but do not silently import a different paper's mechanism. If the original figure conflicts with text, record the conflict and follow the explicit task scope; never hide it.
- If the requested original evidence is missing or unreadable, deliver an honest partial result identifying exactly what cannot be established. Do not substitute a canonical pathway from memory.

## 3. Build an entity and relation ledger before styling

Write `/app/work/figure_spec.json`, then copy the final version to output. Use stable IDs and exact evidence locators. Minimum shape:

```json
{
  "case_id": "copy-actual-id",
  "operation": "create-or-edit",
  "target": {"source_file": "actual path", "figure": "actual figure", "panel": "if requested"},
  "entities": [{
    "id": "entity-A", "label": "Exact source label", "entity_kind": "protein",
    "species": "only if sourced", "source_identifier": "only if sourced",
    "aliases": [], "evidence_locator": "file, page/panel, sentence"
  }],
  "relations": [{
    "id": "rel-1", "source_id": "entity-A", "target_id": "entity-B",
    "type": "activation", "direction": "source_to_target",
    "evidence_locator": "file, page/panel, sentence", "evidence_kind": "direct",
    "svg_element_id": "edge-rel-1"
  }],
  "containers": [], "data_mappings": [],
  "edit_allowlist": {"element_ids": [], "root_attributes": []},
  "requirements": {"canvas": "from task", "exports": "from task"},
  "uncertainties": []
}
```

### Entity naming and identity

- Keep the source's spelling, capitalization and species context. Do not turn a gene into a protein by capitalization, italics or a generic domain rule. Represent `entity_kind` separately (`gene`, `transcript`, `protein`, `complex`, `family`, `metabolite`, `cell_type`, `compartment`, etc.).
- Do not collapse a complex into one subunit, a family into one member, or distinct paralogs/isoforms into one node. Use an enclosing group or explicit membership representation for complexes; membership is not activation.
- Use authoritative IDs, synonyms or old names only when supplied or actually verified and permitted. Record the mapping and version; never invent an accession or resolve an ambiguous symbol silently.
- If the same display name denotes gene and protein, use different stable IDs and explicit kind/kind-specific typography. If species or entity identity is unresolved, flag it rather than guessing.
- Do not add residues, stoichiometry, concentrations, time points, expression values or cellular locations unless sourced or explicitly requested as non-data layout annotations.

### Interaction semantics

- `activation`/`upregulation`: directed filled arrow. `inhibition`/`suppression`: directed perpendicular bar.
- `binding`/`association`: non-directional association line unless the source and requested convention establish direction; it does not imply activation.
- `phosphorylation`, `dephosphorylation`, `ubiquitination`, `deubiquitination`, `acetylation`, `methylation`, `glycosylation`, `cleavage` and other `modification`: directed open arrow with the exact modification labelled. Label site/residue only if sourced. Modification does not automatically mean activation.
- `recruitment`: labelled directed relation distinct from activation. `transport`, `translocation`, `secretion` and `uptake`: directed, labelled open arrow; source and destination entities/locations must agree with evidence.
- `catalysis`: distinct labelled/dashed grammar. `correlation`: non-causal dashed line. `inferred`: dashed arrow only when inference is permitted and disclosed.
- Model expression change, modification, physical binding, catalysis, transport and downstream effect as separate claims when the source separates them. Do not compress a multi-step statement into an unsupported direct edge.

For every edge record source, target, type, direction, evidence and SVG ID. Record direct evidence versus inference and uncertainty. If direction or relation type is absent, omit the edge or use a task-permitted noncausal representation and disclose the limitation; do not choose an arrow because it looks plausible.

## 4. Compartments, membranes, branches and feedback

- Establish compartment identity from the original figure/caption/text. Draw only needed compartments and label them. A layout convention is not evidence for localization.
- A transmembrane entity must visibly cross both membrane boundaries. Keep extracellular/luminal and intracellular/cytosolic sides consistent with the source; do not place a receptor wholly inside a membrane band unless the source does.
- In `containers`, use `kind: "membrane"`, `entity_ids` for contained entities and `spanning_entity_ids` for transmembrane entities. Optional `label_above`/`label_below` must be sourced or explicitly identified as orientational labels.
- Arrange receptor → intracellular → nuclear readout only when supported. Use explicit custom routes for branch and feedback edges so arrow endpoints remain visible and do not cross unrelated nodes.
- A branch means multiple sourced outgoing paths, not decorative duplication. A feedback edge must identify its actual source/target and sign/type; positive/negative feedback is not inferred from the presence of a loop.
- Self-loops require an explicit `route`; inspect them visually. Parallel entities occupy the same hierarchy only when actually parallel.

## 5. Legend and data encoding must be one mapping

Every non-obvious arrowhead, bar, dash, color, shape, abbreviation and evidence style needs a legend or direct label. Keep line semantics and color semantics separate. Use color-blind-aware colors plus redundant line/label encoding.

For expression/significance/confidence/time mappings, record source file/hash, exact sheet/table/columns/cells or rows, units, missing-data policy, range, scale, category order and target SVG IDs. The legend swatch, plotted mark and source data must agree. Never estimate values from a bitmap or invent a gradient. If node size/color is only compositional, state that it carries no quantitative meaning. Add `schematic, not to scale` when appropriate.

## 6A. New layered editable figure

Use deterministic SVG generation. Keep labels as selectable `<text>`, unique IDs, internal markers and meaningful layers (`background`, `containers`, `edges`, `nodes`, `ports`, `labels`, `legend`, `annotations`). Do not embed the whole figure as a raster.

For a new relationship schematic, the optional renderer supports explicit biological relations, compartments/membranes, custom routes and stable IDs. Add geometry as documented in `references/relationship-spec.md`, then run:

```bash
python /skills/weekly-skill/scripts/relationship_svg.py \
  /app/work/figure_spec.json --output /app/output/figure.svg \
  --report /app/output/layout_report.json
python /skills/weekly-skill/scripts/check_mechanism.py \
  /app/output/figure_spec.json --json /app/output/mechanism_validation.json
python /skills/weekly-skill/scripts/figure_tools.py check-spec \
  --spec /app/output/figure_spec.json --svg /app/output/figure.svg \
  --json /app/output/spec_validation.json
```

The renderer does not infer biology. Resolve errors/warnings and visually inspect dense custom routes. For substantial custom apparatus-like biological schematics, author deterministic SVG directly rather than forcing the generic layout.

## 6B. Source-preserving edit of an existing figure

- **SVG/XML:** copy to work, define a minimal allowlist of target IDs/root attributes, and edit only those elements. Retain viewBox, namespaces, groups, metadata, unrequested labels, geometry and styles. Do not rebuild/flatten a figure for a small change.
- **Office/native diagram:** preserve and deliver the required native editable file, modify only target objects, and render genuine PDF/PNG previews. A replacement SVG does not satisfy native editability.
- **Raster only:** a vector result is a reconstruction, not recovery of original layers. Disclose this in `result.json` and `changes.json`.

Record original/output hashes, before/after values or IDs, source evidence and reason in `changes.json`. Render before/where possible. Verify SVG preservation mechanically:

```bash
python /skills/weekly-skill/scripts/figure_tools.py diff-svg \
  /input/materials/original.svg /app/output/figure.svg \
  --allow-id label-target --allow-id edge-target \
  --json /app/output/preservation_diff.json
```

Every detected change must map to `changes.json`; a clean diff alone does not prove the biological edit is correct.

## 7. Genuine exports and independent review

```bash
python /skills/weekly-skill/scripts/figure_tools.py export \
  /app/output/figure.svg --output-dir /app/output \
  --width-px 2400 --dpi 300 --report /app/output/export_report.json
```

Use requested width **and height/physical size** when specified. The bounded helper tries CairoSVG/Inkscape/librsvg, validates output and atomically installs passing files. Missing renderer/font or unresolved checks are reported, not bypassed. If another renderer is used, create a separate audit:

```bash
python /skills/weekly-skill/scripts/figure_tools.py audit \
  /app/output/figure.svg /app/output/figure.png /app/output/figure.pdf \
  --json /app/output/audit_report.json
```

Inspect final PNG at full/intended display size and inspect PDF page/fonts with available tools. Check every entity, relation, direction, compartment, membrane crossing, branch, feedback, legend item and required value against original evidence. Check clipping, collisions, tiny text, ambiguous endpoints and stale exports. File integrity and `scientific_semantics_checked` are separate; update visual/compliance fields only after actually reviewing them.

For source data charts, save deterministic `redraw.py` and exact `data_used.*`, preserve labels/order/signs/units/missing values, and rerun in a clean directory. Do not perform unrequested statistics or normalization. Matplotlib editable text defaults: `svg.fonttype="none"`, `pdf.fonttype=42`.

## 8. Close evidence, changes and result contract

Default companion records, subject to contract: `figure_spec.json`, `provenance.json`, `changes.json`, `export_report.json`, `layout_report.json`, `mechanism_validation.json`, `spec_validation.json`, `result_validation.json`, and `preservation_diff.json` for SVG edits. Provenance maps key nodes/edges/series to source version and exact locators. Never claim human confirmation or software checks that did not occur.

Update `result.json` last with exact `case_id`, real paths, sources, uncertainties, modifications and verification outcomes permitted by schema. Use `completed` only when all required artifacts and semantic/visual/export checks pass; otherwise use allowed partial/failed status with exact limits. Validate finally:

```bash
python /skills/weekly-skill/scripts/figure_tools.py validate-result \
  --case /input/case.json --result /app/output/result.json \
  --output-dir /app/output --json /app/output/result_validation.json
```

See `references/scientific-qa.md` and the clearly synthetic `examples/minimal-invocation.md` / `examples/minimal_spec.json`. No prepared official-case answer or benchmark score belongs in this skill.
