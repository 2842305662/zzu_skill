#!/usr/bin/env python3
"""Conservative completeness lint for a biological mechanism specification.

This script checks declared metadata and internal consistency only. It never
infers a biological rule, resolves a name, or certifies source fidelity.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DIRECTED = {
    "activation", "upregulation", "inhibition", "suppression", "inferred",
    "modification", "phosphorylation", "dephosphorylation", "ubiquitination",
    "deubiquitination", "acetylation", "deacetylation", "methylation",
    "demethylation", "glycosylation", "cleavage", "recruitment", "transport",
    "translocation", "secretion", "uptake", "catalysis", "feedback",
}
MODIFICATIONS = {
    "modification", "phosphorylation", "dephosphorylation", "ubiquitination",
    "deubiquitination", "acetylation", "deacetylation", "methylation",
    "demethylation", "glycosylation", "cleavage",
}
TRANSPORT = {"transport", "translocation", "secretion", "uptake"}
EVIDENCE_KEYS = ("evidence", "evidence_locator", "source_refs", "sources", "provenance")


def has_evidence(item: dict[str, Any]) -> bool:
    return any((isinstance(item.get(key), str) and item[key].strip()) or
               (isinstance(item.get(key), (list, dict)) and bool(item[key])) for key in EVIDENCE_KEYS)


def lint(spec: dict[str, Any]) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    entities = spec.get("entities", [])
    relations = spec.get("relations", [])
    containers = spec.get("containers", [])
    if not all(isinstance(value, list) for value in (entities, relations, containers)):
        raise ValueError("entities, relations and containers must be arrays")
    ids = [entity.get("id") for entity in entities]
    if len(ids) != len(set(ids)) or None in ids:
        errors.append("Entity IDs must be present and unique")
    known = set(ids)

    for index, entity in enumerate(entities):
        eid = entity.get("id", f"entities[{index}]")
        if not entity.get("entity_kind"):
            warnings.append(f"{eid}: entity_kind is undeclared; gene/protein/complex identity needs native review")
        if not has_evidence(entity):
            errors.append(f"{eid}: missing evidence")
        if entity.get("aliases") and not entity.get("alias_evidence"):
            warnings.append(f"{eid}: aliases need alias_evidence or an explicit shared source locator")
        if entity.get("source_identifier") and not entity.get("identifier_source"):
            warnings.append(f"{eid}: external/source identifier lacks identifier_source/version")

    relation_ids: list[Any] = []
    for index, relation in enumerate(relations):
        rid = relation.get("id", f"relations[{index}]")
        relation_ids.append(relation.get("id"))
        rtype = str(relation.get("type", "")).lower()
        if relation.get("source_id", relation.get("source")) not in known or relation.get("target_id", relation.get("target")) not in known:
            errors.append(f"{rid}: unknown relation endpoint")
        if not has_evidence(relation):
            errors.append(f"{rid}: missing relation evidence")
        if not relation.get("svg_element_id"):
            errors.append(f"{rid}: missing svg_element_id")
        if rtype in DIRECTED and not relation.get("direction"):
            errors.append(f"{rid}: directed {rtype} relation lacks explicit direction")
        if rtype in {"binding", "association", "correlation"} and relation.get("direction") in {"source_to_target", "A-to-B"}:
            warnings.append(f"{rid}: non-causal {rtype} has directed metadata; verify this is intentional")
        if rtype in MODIFICATIONS and not (relation.get("label") or rtype != "modification"):
            errors.append(f"{rid}: generic modification needs an exact label")
        if relation.get("site") and not relation.get("site_evidence"):
            warnings.append(f"{rid}: modification site needs site_evidence or an exact shared locator")
        if rtype in TRANSPORT and not (relation.get("from_location") and relation.get("to_location")):
            warnings.append(f"{rid}: transport endpoints/locations require native compartment review")
        if rtype == "inferred" and not spec.get("allow_inferred", False):
            errors.append(f"{rid}: inferred relation used without spec.allow_inferred=true")
        if relation.get("evidence_kind") in {"inferred", "hypothesized"} and rtype != "inferred":
            warnings.append(f"{rid}: inferred evidence is not visually disclosed by type=inferred")
        if relation.get("source_id") == relation.get("target_id") and not relation.get("route"):
            errors.append(f"{rid}: self/feedback loop needs an explicit route")
        if relation.get("feedback") or relation.get("role") == "feedback":
            if not relation.get("route"):
                warnings.append(f"{rid}: declared feedback should have an inspected explicit route")
            if not (relation.get("label") or rtype in {"activation", "inhibition", "upregulation", "suppression", "feedback"}):
                warnings.append(f"{rid}: feedback sign/type is not labelled")
    if len(relation_ids) != len(set(relation_ids)) or None in relation_ids:
        errors.append("Relation IDs must be present and unique")

    entity_to_containers: dict[str, list[str]] = {str(eid): [] for eid in known}
    for index, container in enumerate(containers):
        cid = container.get("id", f"containers[{index}]")
        if not has_evidence(container):
            errors.append(f"{cid}: compartment/membrane lacks evidence")
        kind = container.get("kind", "compartment")
        spanning = container.get("spanning_entity_ids", [])
        if kind != "membrane" and spanning:
            errors.append(f"{cid}: spanning entities are only valid for a membrane")
        if kind == "membrane" and spanning and not (container.get("label_above") or container.get("label_below")):
            warnings.append(f"{cid}: membrane side orientation is unlabelled; verify original figure convention")
        for eid in list(container.get("entity_ids", [])) + list(spanning):
            if eid not in known:
                errors.append(f"{cid}: unknown member {eid}")
            else:
                entity_to_containers[str(eid)].append(str(cid))

    return {
        "success": not errors,
        "case_id": spec.get("case_id"),
        "entity_count": len(entities), "relation_count": len(relations),
        "container_count": len(containers), "errors": errors, "warnings": warnings,
        "scientific_semantics_checked": None,
        "note": "Metadata lint only. It does not establish nomenclature authority, biological correctness, localization or visual fidelity.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec")
    parser.add_argument("--json", required=True)
    args = parser.parse_args()
    try:
        spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
        report = lint(spec)
    except Exception as exc:
        report = {"success": False, "errors": [f"{type(exc).__name__}: {exc}"], "scientific_semantics_checked": None}
    output = Path(args.json)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"success": report["success"], "report": str(output), "errors": report.get("errors", [])}, ensure_ascii=False))
    return 0 if report["success"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
