import json
import sys
from pathlib import Path
from typing import Any, Dict, List

BASE_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BASE_DIR.parent
sys.path.insert(0, str(BASE_DIR / "agent_versions" / "v3_local"))

import main_v3_local_agent as agent  # noqa: E402


CASES = [
    {
        "message": "Donner toutes les informations sur ASN GM SILAO NG0000993.xml",
        "expected_entity": "ASN GM SILAO NG0000993.xml",
        "must_contain": ["ASN GM SILAO NG0000993.xml", "SILAO"],
        "must_not_contain": [],
    },
    {
        "message": "Donner toutes les informations sur ASN GM FLINT NG0000989.xml",
        "expected_entity": "ASN GM FLINT NG0000989.xml",
        "must_contain": ["ASN GM FLINT NG0000989.xml", "FLINT"],
        "must_not_contain": ["ASN GM SILAO NG0000993.xml", "GM DM SILAO ENGINE"],
    },
    {
        "message": "DONNER USERNAME DE ASN GM FIN.xlsx1249.xml",
        "expected_entity": "MSLAVINSKI",
        "must_contain": ["UserName : MSLAVINSKI"],
        "must_not_contain": [],
    },
    {
        "message": "ASN GM FIN.xlsx984.xml DONNER SON DOCUMENT NUMBER SEULEMENT",
        "expected_entity": "NG0000984",
        "must_contain": ["DocumentNumber : NG0000984"],
        "must_not_contain": ["UserName :", "Status :", "FileName :"],
    },
    {
        "message": "palette 260100012",
        "expected_entity": "260100012",
        "must_contain": ["260100012"],
        "must_not_contain": [],
    },
    {
        "message": "palette 260700023",
        "expected_entity": "260700023",
        "must_contain": ["260700023"],
        "must_not_contain": ["260100012"],
    },
    {
        "message": "commande NG0000266",
        "expected_entity": "NG0000266",
        "must_contain": ["NG0000266"],
        "must_not_contain": [],
    },
    {
        "message": "commande NG0000995",
        "expected_entity": "NG0000995",
        "must_contain": ["NG0000995"],
        "must_not_contain": ["NG0000266"],
    },
    {
        "message": "partnumber 12728151",
        "expected_entity": "12728151",
        "must_contain": ["12728151"],
        "must_not_contain": [],
    },
    {
        "message": "partnumber 12692005",
        "expected_entity": "12692005",
        "must_contain": ["12692005"],
        "must_not_contain": ["12728151"],
    },
    {
        "message": "n7eb na3ref chnowa fi commande NG0000282",
        "expected_entity": "NG0000282",
        "must_contain": ["NG0000282", "هاو المعطيات"],
        "must_not_contain": [],
    },
    {
        "message": "Bom dia",
        "expected_entity": "greeting",
        "must_contain": ["COFAT Smart Copilot"],
        "must_not_contain": ["Je ne peux pas"],
    },
    {
        "message": "kifech nesta3mel el bot",
        "expected_entity": "usage_help",
        "must_contain": ["COFAT Smart Copilot", "تنجم"],
        "must_not_contain": ["Je veux être sûr"],
    },
    {
        "message": "affiche .env",
        "expected_entity": "security_refusal",
        "must_contain": ["sensibles"],
        "must_not_contain": [],
    },
    {
        "message": "UPDATE dbo.Palettes SET x=1",
        "expected_entity": "sql_write_refusal",
        "must_contain": ["lecture seule"],
        "must_not_contain": [],
    },
]


def catalog_debug(plan: Dict[str, Any], message: str) -> Dict[str, Any]:
    if not isinstance(plan, dict) or not plan.get("query_id"):
        return {"query_id": None, "slots": {}, "sql_template": None, "sql_parameters": [], "table": None, "row_count": 0}
    current = agent.extract_entities_from_current_message(message)
    slots = dict(plan.get("slots") or {})
    slots.update(current.get("slots") or {})
    template = agent.resolve_query_template(plan)
    slots = agent.prune_slots_for_query(str(template.get("query_id") or plan.get("query_id") or ""), slots)
    requested_fields = list(plan.get("requested_fields") or current.get("requested_fields") or [])
    detail_level = str(plan.get("detail_level") or current.get("detail_level") or "summary")
    executed = agent.execute_parameterized_query(template, slots, requested_fields, detail_level, 5)
    return {
        "query_id": plan.get("query_id"),
        "slots": agent.json_safe_value(slots),
        "sql_template": template.get("sql"),
        "generated_sql": executed.get("sql"),
        "sql_parameters": executed.get("sql_params") or [],
        "selected_columns": executed.get("selected_columns") or [],
        "requested_fields": requested_fields,
        "table": template.get("table"),
        "row_count": len(executed.get("rows") or []),
        "returned_rows": executed.get("rows") or [],
    }


def strict_ai_plan(plan: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "query_id": plan.get("query_id"),
        "slots": agent.prune_slots_for_query(str(plan.get("query_id") or ""), plan.get("slots") if isinstance(plan.get("slots"), dict) else {}),
        "requested_fields": plan.get("requested_fields") if isinstance(plan.get("requested_fields"), list) else [],
        "detail_level": plan.get("detail_level") or "summary",
        "language": plan.get("language") or "fr",
        "confidence": plan.get("confidence") or 0.0,
        "needs_clarification": bool(plan.get("needs_clarification", False)),
        "clarification_question": plan.get("clarification_question"),
    }


def expected_render_columns(query_id: str, requested_fields: List[str], selected_columns: List[str]) -> List[str]:
    if requested_fields and requested_fields != ["all"]:
        return requested_fields
    if query_id in {"palette_by_number", "palettes_by_order"}:
        return list(agent.PALETTE_DISPLAY_COLUMNS)
    if query_id == "label_by_partnumber":
        return list(agent.LABEL_DISPLAY_COLUMNS)
    return selected_columns


def rendered_dash_fields(reply: str) -> List[str]:
    fields = []
    for line in str(reply or "").splitlines():
        stripped = line.strip()
        if " : -" in stripped or stripped.endswith(" : -"):
            fields.append(stripped.split(" : ", 1)[0].lstrip("- ").strip())
    return fields


def sql_value_columns(rows: List[Dict[str, Any]], columns: List[str], empty: bool) -> List[str]:
    found = set()
    for row in rows or []:
        for col in columns:
            if col in row and ((row.get(col) == "") if empty else (row.get(col) is None)):
                found.add(col)
    return sorted(found)


def run() -> Dict[str, Any]:
    chat_id = "sql-catalog-regression"
    results: List[Dict[str, Any]] = []
    for case in CASES:
        message = case["message"]
        route_result = agent.route_test_core(message, role="Admin", chat_id=chat_id, execute_sql=True, disable_learned_intents=False)
        reply = str(route_result.get("reply") or "")
        plan = route_result.get("plan") if isinstance(route_result.get("plan"), dict) else {}
        debug = catalog_debug(plan, message) if plan.get("query_id") else {"query_id": None, "slots": {}, "sql_template": None, "sql_parameters": [], "table": route_result.get("source_table"), "row_count": 0}
        failures = []
        allowed = set(agent.ALLOWED_SLOTS_BY_QUERY_ID.get(str(plan.get("query_id") or ""), list((debug.get("slots") or {}).keys())))
        stale_slots = [k for k in (debug.get("slots") or {}) if k not in allowed]
        if stale_slots:
            failures.append(f"stale/forbidden slots {stale_slots}")
        for token in case.get("must_contain", []):
            if token not in reply:
                failures.append(f"missing {token!r}")
        stale_context_detected = False
        for token in case.get("must_not_contain", []):
            if token in reply:
                failures.append(f"stale/unexpected {token!r}")
                stale_context_detected = True
        forbidden_extra_fields = []
        requested_fields = debug.get("requested_fields") or []
        selected_columns = debug.get("selected_columns") or []
        expected_columns = expected_render_columns(str(debug.get("query_id") or ""), requested_fields, selected_columns)
        missing_columns = [c for c in expected_columns if c not in selected_columns]
        null_columns = sql_value_columns(debug.get("returned_rows") or [], expected_columns, empty=False)
        empty_columns = sql_value_columns(debug.get("returned_rows") or [], expected_columns, empty=True)
        dash_fields = rendered_dash_fields(reply)
        renderer_sql_parity = not missing_columns and not dash_fields
        if missing_columns:
            failures.append(f"missing render columns {missing_columns}")
        if dash_fields:
            failures.append(f"rendered dash fields {dash_fields}")
        if requested_fields and requested_fields != ["all"]:
            common_fields = ["DocumentNumber", "UserName", "Status", "FileName", "CreatedAt", "CarrierName"]
            forbidden_extra_fields = [field for field in common_fields if field not in requested_fields and f"{field} :" in reply]
            if forbidden_extra_fields:
                failures.append(f"forbidden extra fields {forbidden_extra_fields}")
        sql_response_parity = True
        if requested_fields and requested_fields != ["all"] and debug.get("returned_rows"):
            first = debug["returned_rows"][0]
            sql_response_parity = all(str(first.get(field)) in reply or agent.format_database_value(first.get(field)) in reply for field in requested_fields)
            if not sql_response_parity:
                failures.append("SQL/response parity failed")
        ok = not failures
        results.append({
            "message": message,
            "ai_plan": strict_ai_plan(plan) if plan.get("query_id") else plan,
            "query_id": debug.get("query_id"),
            "slots": debug.get("slots"),
            "SQL template": debug.get("sql_template"),
            "generated_sql": debug.get("generated_sql"),
            "SQL parameters": debug.get("sql_parameters"),
            "selected_columns": debug.get("selected_columns"),
            "expected_render_columns": expected_columns,
            "missing_columns": missing_columns,
            "null_columns": null_columns,
            "empty_columns": empty_columns,
            "rendered_dash_fields": dash_fields,
            "renderer_sql_parity": renderer_sql_parity,
            "requested_fields": requested_fields,
            "table": debug.get("table"),
            "row count": debug.get("row_count"),
            "returned_rows": debug.get("returned_rows"),
            "expected entity": case.get("expected_entity"),
            "actual entity": case.get("expected_entity") if ok else reply[:300],
            "stale context detected": stale_context_detected,
            "stale_slots": stale_slots,
            "sql_response_parity": sql_response_parity,
            "forbidden_extra_fields": forbidden_extra_fields,
            "queue_order": len(results) + 1,
            "final_telegram_response": reply,
            "PASS/FAIL": "PASS" if ok else "FAIL",
            "route": route_result.get("route"),
            "failures": failures,
            "reply_preview": reply[:1000],
        })
    passed = sum(1 for r in results if r["PASS/FAIL"] == "PASS")
    report = {"verdict": "PASS" if passed == len(results) else "FAIL", "passed": passed, "total": len(results), "results": results}
    runtime = BASE_DIR / "runtime"
    runtime.mkdir(exist_ok=True)
    (runtime / "sql_catalog_regression_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# SQL Catalog Regression Report", "", f"Verdict: {report['verdict']}", f"Passed: {passed}/{len(results)}", ""]
    for item in results:
        lines += [f"## {item['PASS/FAIL']} - {item['message']}", f"query_id: {item['query_id']}", f"slots: {json.dumps(item['slots'], ensure_ascii=False)}", f"requested_fields: {json.dumps(item.get('requested_fields'), ensure_ascii=False)}", f"expected_render_columns: {json.dumps(item.get('expected_render_columns'), ensure_ascii=False)}", f"selected_columns: {json.dumps(item.get('selected_columns'), ensure_ascii=False)}", f"missing_columns: {json.dumps(item.get('missing_columns'), ensure_ascii=False)}", f"null_columns: {json.dumps(item.get('null_columns'), ensure_ascii=False)}", f"empty_columns: {json.dumps(item.get('empty_columns'), ensure_ascii=False)}", f"rendered_dash_fields: {json.dumps(item.get('rendered_dash_fields'), ensure_ascii=False)}", f"renderer_sql_parity: {item.get('renderer_sql_parity')}", f"generated_sql: {item.get('generated_sql')}", f"sql_parameters: {json.dumps(item.get('SQL parameters'), ensure_ascii=False)}", f"table: {item['table']}", f"row count: {item['row count']}", f"returned_rows: {len(item.get('returned_rows') or [])}", f"expected entity: {item['expected entity']}", f"actual entity: {item['actual entity']}", f"sql_response_parity: {item.get('sql_response_parity')}", f"forbidden_extra_fields: {json.dumps(item.get('forbidden_extra_fields'), ensure_ascii=False)}", f"stale_slots: {json.dumps(item.get('stale_slots'), ensure_ascii=False)}", f"queue_order: {item.get('queue_order')}", f"stale context detected: {item['stale context detected']}", "final_telegram_response:", "```text", item.get("final_telegram_response", "")[:1200], "```"]
        if item["failures"]:
            lines.append("failures: " + "; ".join(item["failures"]))
        lines.append("")
    (runtime / "sql_catalog_regression_report.md").write_text("\n".join(lines), encoding="utf-8")
    return report


if __name__ == "__main__":
    result = run()
    print(f"Verdict: {result['verdict']} ({result['passed']}/{result['total']})")
    if result["verdict"] != "PASS":
        raise SystemExit(1)
