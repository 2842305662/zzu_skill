#!/usr/bin/env python3
"""Scaffold and validate result.json without inventing case content.

Only Python's standard library is required. The original case output_contract is
preserved instead of replacing it with a hard-coded schema.
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def case_id(case):
    for key in ("case_id", "id", "caseId"):
        if key in case and isinstance(case[key], (str, int)):
            return case[key]
    return None


def schema_value(schema):
    if not isinstance(schema, dict):
        return None
    if "default" in schema:
        return copy.deepcopy(schema["default"])
    if "const" in schema:
        return copy.deepcopy(schema["const"])
    kind = schema.get("type")
    if isinstance(kind, list):
        kind = next((k for k in kind if k != "null"), "null")
    if kind == "object" or "properties" in schema:
        return {key: schema_value(value) for key, value in schema.get("properties", {}).items()}
    if kind == "array":
        return []
    if kind == "string":
        enum = schema.get("enum")
        if enum:
            return "partial" if "partial" in enum else enum[0]
        return ""
    if kind in ("number", "integer"):
        return None
    if kind == "boolean":
        return False
    return None


def mapping_value(value):
    """Build an empty slot from a plain output-contract mapping, not an answer."""
    if isinstance(value, dict):
        return {k: mapping_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return []
    if isinstance(value, bool):
        return False
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return None
    return ""


def scaffold_contract(contract):
    if isinstance(contract, dict) and ("properties" in contract or contract.get("type") == "object"):
        value = schema_value(contract)
        return value if isinstance(value, dict) else {}
    if isinstance(contract, dict):
        return {key: mapping_value(value) for key, value in contract.items()}
    if isinstance(contract, list):
        result = {}
        for item in contract:
            if isinstance(item, str):
                result[item] = ""
            elif isinstance(item, dict):
                key = item.get("name") or item.get("key") or item.get("field")
                if key:
                    result[str(key)] = mapping_value(item.get("value", item.get("schema")))
        return result
    return {}


def set_status(result):
    for key in ("status", "run_status"):
        if key in result:
            if isinstance(result[key], dict):
                result[key].setdefault("state", "partial")
            else:
                result[key] = "partial"
            return
    result["status"] = "partial"


def scaffold(case):
    contract = case.get("output_contract", {})
    strict = isinstance(contract, dict) and contract.get("additionalProperties") is False
    result = scaffold_contract(contract)
    cid = case_id(case)
    if "case_id" in result or cid is not None:
        result["case_id"] = cid
    if not strict or any(key in result for key in ("status", "run_status")):
        set_status(result)
    # Auxiliary records are added only when the original contract permits them.
    for key in ("sources", "source_files"):
        if key in result:
            if isinstance(result[key], list) and not result[key]:
                result[key] = []
            break
    else:
        if not strict:
            result["sources"] = []
    for key in ("uncertainties", "uncertainty", "limitations"):
        if key in result:
            if isinstance(result[key], list) and not result[key]:
                result[key] = ["Scaffold only: runtime inspection and generation are not yet complete."]
            elif isinstance(result[key], str) and not result[key]:
                result[key] = "Scaffold only: runtime inspection and generation are not yet complete."
            break
    else:
        if not strict:
            result["uncertainties"] = ["Scaffold only: runtime inspection and generation are not yet complete."]
    for key in ("change_records", "changes", "version_history"):
        if key in result:
            if isinstance(result[key], list) and not result[key]:
                result[key] = [{"version": "v0", "change": "Created honest partial result scaffold; no slides generated."}]
            break
    else:
        if not strict:
            result["change_records"] = [{"version": "v0", "change": "Created honest partial result scaffold; no slides generated."}]
    if not strict or "artifacts" in result:
        result.setdefault("artifacts", {})
    return result


def missing_contract_fields(contract, result):
    missing = []
    if isinstance(contract, dict) and "properties" in contract:
        for key in contract.get("properties", {}):
            if key not in result:
                missing.append(key)
    elif isinstance(contract, dict):
        missing.extend(key for key in contract if key not in result)
    elif isinstance(contract, list):
        for item in contract:
            key = item if isinstance(item, str) else (item.get("name") or item.get("key") or item.get("field")) if isinstance(item, dict) else None
            if key and key not in result:
                missing.append(str(key))
    return sorted(set(missing))


def validate_schema(value, schema, path="$"):
    """Small structural subset for common output_contract JSON Schemas."""
    errors = []
    if not isinstance(schema, dict):
        return errors
    kind = schema.get("type")
    if isinstance(kind, list):
        if value is None and "null" in kind:
            return errors
        kind = next((k for k in kind if k != "null"), None)
    checks = {"object": dict, "array": list, "string": str, "boolean": bool}
    if kind in checks and not isinstance(value, checks[kind]):
        return [f"{path}: expected {kind}"]
    if kind == "integer" and (not isinstance(value, int) or isinstance(value, bool)):
        return [f"{path}: expected integer"]
    if kind == "number" and (not isinstance(value, (int, float)) or isinstance(value, bool)):
        return [f"{path}: expected number"]
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: value not in enum")
    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{path}.{key}: required field missing")
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in schema.get("properties", {}):
                    errors.append(f"{path}.{key}: additional field not allowed")
        for key, child in schema.get("properties", {}).items():
            if key in value:
                errors.extend(validate_schema(value[key], child, f"{path}.{key}"))
    if isinstance(value, list) and isinstance(schema.get("items"), dict):
        for index, item in enumerate(value):
            errors.extend(validate_schema(item, schema["items"], f"{path}[{index}]"))
    return errors


def check(case, result, artifacts):
    errors, warnings = [], []
    if not isinstance(result, dict):
        return {"valid": False, "errors": ["result.json root must be an object"], "warnings": []}
    missing = missing_contract_fields(case.get("output_contract", {}), result)
    errors.extend("original output_contract field missing: " + key for key in missing)
    cid = case_id(case)
    if cid is not None and result.get("case_id") != cid:
        errors.append(f"case_id mismatch: expected {cid!r}, got {result.get('case_id')!r}")
    if isinstance(case.get("output_contract"), dict) and ("properties" in case["output_contract"] or case["output_contract"].get("type") == "object"):
        errors.extend(validate_schema(result, case["output_contract"]))
    contract = case.get("output_contract", {})
    strict = isinstance(contract, dict) and contract.get("additionalProperties") is False
    contracted = set(contract.get("properties", {})) if isinstance(contract, dict) else set()
    if (not strict or contracted.intersection(("status", "run_status"))) and not result.get("status", result.get("run_status")):
        errors.append("status/run_status is missing or empty")
    if (not strict or contracted.intersection(("sources", "source_files", "evidence_map", "evidence_map_file"))) and not any(key in result for key in ("sources", "source_files", "evidence_map", "evidence_map_file")):
        errors.append("sources/source_files/evidence_map record is missing")
    if (not strict or contracted.intersection(("uncertainties", "uncertainty", "limitations"))) and not any(key in result for key in ("uncertainties", "uncertainty", "limitations")):
        errors.append("uncertainties/uncertainty/limitations record is missing")
    if (not strict or contracted.intersection(("change_records", "changes", "version_history"))) and not any(key in result for key in ("change_records", "changes", "version_history")):
        errors.append("change_records/changes/version_history record is missing")
    artifact_checks = []
    for name in artifacts:
        path = Path(name)
        exists = path.is_file() and path.stat().st_size > 0
        artifact_checks.append({"path": str(path), "exists_nonempty": exists})
        if not exists:
            errors.append("artifact missing or empty: " + str(path))
    status = result.get("status", result.get("run_status"))
    state = status.get("state") if isinstance(status, dict) else status
    if state in ("success", "complete", "completed") and errors:
        warnings.append("success status is inconsistent with validation errors; use partial until fixed")
    return {"valid": not errors, "case_id": result.get("case_id"), "status": state,
            "errors": errors, "warnings": warnings, "artifacts": artifact_checks,
            "note": "Contract and file checks do not certify scientific correctness or rendering quality."}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    s = sub.add_parser("scaffold", help="Create an early partial result from the actual case contract")
    s.add_argument("--case", type=Path, default=Path("/input/case.json"))
    s.add_argument("--output", type=Path, default=Path("/app/output/result.json"))
    s.add_argument("--force", action="store_true")
    c = sub.add_parser("check", help="Check result fields, case id, status and explicit artifacts")
    c.add_argument("--case", type=Path, default=Path("/input/case.json"))
    c.add_argument("--result", type=Path, default=Path("/app/output/result.json"))
    c.add_argument("--artifact", action="append", default=[])
    c.add_argument("--report", type=Path)
    args = parser.parse_args(argv)
    try:
        case = load_json(args.case)
        if args.command == "scaffold":
            if args.output.exists() and not args.force:
                print(f"Refusing to overwrite existing {args.output}; use check or --force deliberately.", file=sys.stderr)
                return 2
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(scaffold(case), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(json.dumps({"created": str(args.output), "status": "partial"}, ensure_ascii=False))
            return 0
        result = load_json(args.result)
        report = check(case, result, args.artifact)
        text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(text, encoding="utf-8")
        print(text, end="")
        return 0 if report["valid"] else 2
    except (OSError, json.JSONDecodeError, UnicodeError) as exc:
        print(json.dumps({"valid": False, "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
