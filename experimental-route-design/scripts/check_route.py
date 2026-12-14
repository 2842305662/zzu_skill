#!/usr/bin/env python3
"""Conservative completeness lint for apparatus and technical-route specs.

Checks declarations, port references, numbering and dependency graphs. It does
not infer connections, flow, order, or experimental/scientific validity.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

DIRECTED = {
    "material_flow", "energy_flow", "information_flow", "data_flow", "waste_flow",
    "recycle", "return_flow", "feedback", "sequence", "process_sequence",
    "next_step", "dependency",
}
FLOW_TYPES = {"material_flow", "energy_flow", "information_flow", "data_flow", "waste_flow", "recycle", "return_flow"}
UNDIRECTED = {"physical_connection", "connection", "assembly", "parallel"}
EVIDENCE_KEYS = ("evidence", "evidence_locator", "source_refs", "sources", "provenance")


def has_evidence(item: dict[str, Any]) -> bool:
    return any((isinstance(item.get(key), str) and item[key].strip()) or
               (isinstance(item.get(key), (list, dict)) and bool(item[key])) for key in EVIDENCE_KEYS)


def unique_ids(items: list[dict[str, Any]], label: str, errors: list[str]) -> set[str]:
    ids = [item.get("id") for item in items]
    if len(ids) != len(set(ids)) or None in ids:
        errors.append(f"{label} IDs must be present and unique")
    return {str(item) for item in ids if item is not None}


def cycle_errors(kind: str, items: list[dict[str, Any]], known: set[str]) -> list[str]:
    errors: list[str] = []
    graph: dict[str, list[str]] = {}
    for item in items:
        iid = str(item.get("id"))
        deps = [str(dep) for dep in item.get("depends_on", [])]
        graph[iid] = deps
        for dep in deps:
            if dep not in known:
                errors.append(f"{kind} {iid}: unknown dependency {dep}")
    state: dict[str, int] = {}

    def visit(node: str, trail: list[str]) -> None:
        if state.get(node) == 2:
            return
        if state.get(node) == 1:
            errors.append(f"{kind} dependency cycle: {' -> '.join(trail + [node])}")
            return
        state[node] = 1
        for dep in graph.get(node, []):
            if dep in graph:
                visit(dep, trail + [node])
        state[node] = 2

    for node in graph:
        visit(node, [])
    return errors


def lint(spec: dict[str, Any]) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    entities = spec.get("entities", [])
    relations = spec.get("relations", [])
    steps = spec.get("steps", [])
    stages = spec.get("stages", [])
    containers = spec.get("containers", [])
    if not all(isinstance(value, list) for value in (entities, relations, steps, stages, containers)):
        raise ValueError("entities, relations, steps, stages and containers must be arrays")
    known_entities = unique_ids(entities, "Entity", errors)
    known_steps = unique_ids(steps, "Step", errors)
    known_stages = unique_ids(stages, "Stage", errors)

    ports: dict[str, set[str]] = {}
    for index, entity in enumerate(entities):
        eid = str(entity.get("id", f"entities[{index}]"))
        if not has_evidence(entity):
            errors.append(f"{eid}: missing component/process evidence")
        if not entity.get("entity_kind"):
            warnings.append(f"{eid}: entity_kind undeclared; distinguish component, process, sensor, junction and output")
        port_items = entity.get("ports", [])
        port_ids = [str(port.get("id")) for port in port_items if port.get("id") is not None]
        if len(port_ids) != len(port_items) or len(port_ids) != len(set(port_ids)):
            errors.append(f"{eid}: port IDs must be present and unique")
        ports[eid] = set(port_ids)

    relation_ids = [relation.get("id") for relation in relations]
    if len(relation_ids) != len(set(relation_ids)) or None in relation_ids:
        errors.append("Relation IDs must be present and unique")
    for index, relation in enumerate(relations):
        rid = str(relation.get("id", f"relations[{index}]"))
        source = str(relation.get("source_id", relation.get("source")))
        target = str(relation.get("target_id", relation.get("target")))
        rtype = str(relation.get("type", "")).lower()
        if source not in known_entities or target not in known_entities:
            errors.append(f"{rid}: unknown relation endpoint")
        if not has_evidence(relation):
            errors.append(f"{rid}: missing connection/flow/order evidence")
        if not relation.get("svg_element_id"):
            errors.append(f"{rid}: missing svg_element_id")
        if rtype in DIRECTED and not relation.get("direction"):
            errors.append(f"{rid}: directed {rtype} lacks explicit direction")
        if rtype in UNDIRECTED and relation.get("direction") in {"source_to_target", "A-to-B"}:
            warnings.append(f"{rid}: {rtype} normally has no direction; verify source evidence")
        for side, eid in (("source_port", source), ("target_port", target)):
            port = relation.get(side)
            if port is not None and str(port) not in ports.get(eid, set()):
                errors.append(f"{rid}: unknown {side} {port!r} on {eid}")
        if rtype in FLOW_TYPES and not relation.get("label"):
            warnings.append(f"{rid}: flow has no material/energy/information label; confirm a generic legend is sufficient")
        if rtype in {"recycle", "return_flow", "feedback"} and not relation.get("route"):
            warnings.append(f"{rid}: return/feedback relation should have an explicit inspected route")
        if source == target and not relation.get("route"):
            errors.append(f"{rid}: self-loop needs an explicit route")
        step_id = relation.get("step_id")
        if step_id is not None and str(step_id) not in known_steps:
            errors.append(f"{rid}: unknown step_id {step_id}")

    for collection_name, collection in (("step", steps), ("stage", stages)):
        for index, item in enumerate(collection):
            iid = str(item.get("id", f"{collection_name}[{index}]"))
            if not item.get("label"):
                errors.append(f"{collection_name} {iid}: missing label")
            if not has_evidence(item):
                errors.append(f"{collection_name} {iid}: missing evidence")
    for step in steps:
        sid = str(step.get("id"))
        stage_id = step.get("stage_id")
        if stage_id is not None and str(stage_id) not in known_stages:
            errors.append(f"step {sid}: unknown stage_id {stage_id}")
        if step.get("display_number") is not None and step.get("number_origin") not in {"source", "layout_assigned"}:
            errors.append(f"step {sid}: display_number requires number_origin=source or layout_assigned")
        if step.get("number_origin") == "layout_assigned" and step.get("step_number") is not None:
            warnings.append(f"step {sid}: keep source step_number distinct from layout-assigned display_number")
    for field in ("step_number", "display_number"):
        seen: dict[str, str] = {}
        for step in steps:
            value = step.get(field)
            if value is None:
                continue
            token = str(value)
            if token in seen:
                errors.append(f"Duplicate {field} {token!r}: {seen[token]} and {step.get('id')}")
            else:
                seen[token] = str(step.get("id"))
    errors.extend(cycle_errors("step", steps, known_steps))
    errors.extend(cycle_errors("stage", stages, known_stages))
    if not steps and not stages:
        warnings.append("No steps/stages declared; acceptable for apparatus-only work, incomplete for a requested technical route")

    for index, container in enumerate(containers):
        cid = str(container.get("id", f"containers[{index}]"))
        if not has_evidence(container):
            errors.append(f"{cid}: container/stage lane lacks evidence")
        for eid in list(container.get("entity_ids", [])) + list(container.get("spanning_entity_ids", [])):
            if str(eid) not in known_entities:
                errors.append(f"{cid}: unknown member {eid}")

    return {
        "success": not errors, "case_id": spec.get("case_id"),
        "entity_count": len(entities), "relation_count": len(relations),
        "step_count": len(steps), "stage_count": len(stages),
        "errors": errors, "warnings": warnings, "scientific_semantics_checked": None,
        "note": "Internal declaration lint only. It does not establish real apparatus connectivity, flow direction, experimental validity or visual fidelity.",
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
