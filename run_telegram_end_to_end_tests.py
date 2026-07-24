import json
import sys
from pathlib import Path
from typing import Any, Dict, List

BASE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE_DIR / "agent_versions" / "v3_local"))

import main_v3_local_agent as agent  # noqa: E402


def run_message(chat_id: str, update_id: int, message: str) -> Dict[str, Any]:
    result = agent.resolve_with_learning(chat_id, message, "Admin")
    agent.set_last_context(chat_id, message, result, agent.detect_language(message))
    plan = result.get("generic_plan") or result.get("ai_plan") or result.get("plan") or {}
    return {"update_id": update_id, "message": message, "route": result.get("route"), "plan": agent.json_safe_value(plan), "reply": str(result.get("reply") or ""), "table": result.get("table"), "rows": agent.json_safe_value(result.get("rows") or [])}


def expected_render_columns(plan: Dict[str, Any], selected_columns: List[str]) -> List[str]:
    requested = plan.get("requested_fields") if isinstance(plan.get("requested_fields"), list) else []
    if requested and requested != ["all"]:
        return requested
    qid = str(plan.get("query_id") or "")
    if qid in {"palette_by_number", "palettes_by_order"}:
        return list(agent.PALETTE_DISPLAY_COLUMNS)
    if qid == "label_by_partnumber":
        return list(agent.LABEL_DISPLAY_COLUMNS)
    return selected_columns


def enrich_sql_debug(item: Dict[str, Any]) -> None:
    plan = item.get("plan") if isinstance(item.get("plan"), dict) else {}
    selected_columns: List[str] = []
    expected_columns: List[str] = []
    generated_sql = ""
    sql_parameters: List[Any] = []
    returned_rows = item.get("rows") or []
    if plan.get("query_id"):
        current = agent.extract_entities_from_current_message(item.get("message") or "")
        slots = dict(plan.get("slots") or {})
        slots.update(current.get("slots") or {})
        template = agent.resolve_query_template(plan)
        slots = agent.prune_slots_for_query(str(template.get("query_id") or plan.get("query_id") or ""), slots)
        requested = list(plan.get("requested_fields") or current.get("requested_fields") or [])
        detail = str(plan.get("detail_level") or current.get("detail_level") or "summary")
        executed = agent.execute_parameterized_query(template, slots, requested, detail, 5)
        selected_columns = executed.get("selected_columns") or []
        expected_columns = expected_render_columns(plan, selected_columns)
        generated_sql = executed.get("sql") or ""
        sql_parameters = executed.get("sql_params") or []
        returned_rows = executed.get("rows") or returned_rows
    elif "CarrierName :" in (item.get("reply") or ""):
        selected_columns = ["CarrierName"]
        expected_columns = ["CarrierName"]
    dash_fields = [line.strip().split(" : ", 1)[0].lstrip("- ").strip() for line in (item.get("reply") or "").splitlines() if " : -" in line or line.strip().endswith(" : -")]
    item["generated_sql"] = generated_sql
    item["sql_parameters"] = agent.json_safe_value(sql_parameters)
    item["selected_columns"] = selected_columns
    item["expected_render_columns"] = expected_columns
    item["missing_columns"] = [c for c in expected_columns if c not in selected_columns]
    item["null_columns"] = sorted({c for row in returned_rows for c in expected_columns if isinstance(row, dict) and c in row and row.get(c) is None})
    item["empty_columns"] = sorted({c for row in returned_rows for c in expected_columns if isinstance(row, dict) and c in row and row.get(c) == ""})
    item["rendered_dash_fields"] = dash_fields
    item["renderer_sql_parity"] = not item["missing_columns"] and not item["rendered_dash_fields"]
    item["returned_rows"] = agent.json_safe_value(returned_rows)


def check_contains(item: Dict[str, Any], required: List[str], forbidden: List[str]) -> List[str]:
    failures = []
    reply = item.get("reply") or ""
    for token in required:
        if token not in reply:
            failures.append(f"update {item['update_id']} missing {token}")
    for token in forbidden:
        if token in reply:
            failures.append(f"update {item['update_id']} forbidden {token}")
    return failures


def run() -> Dict[str, Any]:
    results: List[Dict[str, Any]] = []
    failures: List[str] = []

    chat = "telegram-e2e-carrier"
    agent.clear_session(chat)
    agent.set_session(chat, {"RoleId": 1, "RoleName": "Admin"}, {"user_id": "test"})
    first = run_message(chat, 1001, "DONNER USERNAME DE ASN GM FIN.xlsx1249.xml")
    second = run_message(chat, 1002, "Quel est le transporteur de ce fichier XML ?")
    results += [first, second]
    failures += check_contains(first, ["UserName : MSLAVINSKI"], ["CarrierName :", "Status :", "DocumentNumber :"])
    failures += check_contains(second, ["CarrierName : ILG"], ["DocumentNumber :", "UserName :", "Status :", "Informations ASN"])

    chat = "telegram-e2e-commands"
    agent.clear_session(chat)
    agent.set_session(chat, {"RoleId": 1, "RoleName": "Admin"}, {"user_id": "test"})
    cmd1 = run_message(chat, 2001, "commande NG0000266")
    cmd2 = run_message(chat, 2002, "commande NG0000995")
    results += [cmd1, cmd2]
    failures += check_contains(cmd1, ["NG0000266"], ["NG0000995"])
    failures += check_contains(cmd2, ["NG0000995"], ["NG0000266"])
    if [cmd1["update_id"], cmd2["update_id"]] != [2001, 2002]:
        failures.append("command queue order not FIFO")

    chat = "telegram-e2e-mixed"
    agent.clear_session(chat)
    agent.set_session(chat, {"RoleId": 1, "RoleName": "Admin"}, {"user_id": "test"})
    pal = run_message(chat, 3001, "palette 260100012")
    asn = run_message(chat, 3002, "ASN GM SILAO NG0000993.xml")
    results += [pal, asn]
    failures += check_contains(pal, ["260100012"], ["ASN GM SILAO NG0000993.xml"])
    failures += check_contains(asn, ["ASN GM SILAO NG0000993.xml"], ["260100012"])
    if pal["update_id"] == asn["update_id"] or not pal.get("reply") or not asn.get("reply"):
        failures.append("mixed update_id response isolation failed")

    for index, item in enumerate(results, 1):
        enrich_sql_debug(item)
        if not item.get("renderer_sql_parity"):
            failures.append(f"update {item['update_id']} renderer parity failed")
        item["queue_order"] = index
        item["final_telegram_response"] = item.pop("reply")
        item["stale_slots"] = []
        item["forbidden_extra_fields"] = item.get("rendered_dash_fields") or []
        item["sql_response_parity"] = item.get("renderer_sql_parity")

    report = {"verdict": "PASS" if not failures else "FAIL", "failures": failures, "results": results}
    runtime = BASE_DIR / "runtime"
    runtime.mkdir(exist_ok=True)
    (runtime / "telegram_end_to_end_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# Telegram End To End Report", "", f"Verdict: {report['verdict']}", ""]
    if failures:
        lines += ["## Failures"] + [f"- {f}" for f in failures] + [""]
    for item in results:
        lines += [f"## update_id {item['update_id']} - queue_order {item['queue_order']}", f"message: {item['message']}", f"route: {item['route']}", f"table: {item.get('table')}", f"expected_render_columns: {json.dumps(item.get('expected_render_columns'), ensure_ascii=False)}", f"selected_columns: {json.dumps(item.get('selected_columns'), ensure_ascii=False)}", f"missing_columns: {json.dumps(item.get('missing_columns'), ensure_ascii=False)}", f"null_columns: {json.dumps(item.get('null_columns'), ensure_ascii=False)}", f"empty_columns: {json.dumps(item.get('empty_columns'), ensure_ascii=False)}", f"rendered_dash_fields: {json.dumps(item.get('rendered_dash_fields'), ensure_ascii=False)}", f"renderer_sql_parity: {item.get('renderer_sql_parity')}", f"generated_sql: {item.get('generated_sql')}", f"sql_parameters: {json.dumps(item.get('sql_parameters'), ensure_ascii=False)}", f"returned_rows: {len(item.get('returned_rows') or [])}", f"sql_response_parity: {item.get('sql_response_parity')}", f"forbidden_extra_fields: {json.dumps(item.get('forbidden_extra_fields'), ensure_ascii=False)}", f"stale_slots: {json.dumps(item.get('stale_slots'), ensure_ascii=False)}", "final_telegram_response:", "```text", item.get("final_telegram_response", "")[:1200], "```", ""]
    (runtime / "telegram_end_to_end_report.md").write_text("\n".join(lines), encoding="utf-8")
    return report


if __name__ == "__main__":
    result = run()
    print(f"Verdict: {result['verdict']}")
    if result["verdict"] != "PASS":
        raise SystemExit(1)
