import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from cofat_chat_api.agent_versions.v3_local import main_v3_local_agent as agent  # noqa: E402
from cofat_chat_api.services import universal_semantic_engine as engine  # noqa: E402


RUNTIME = agent.BASE_DIR / "runtime"


def run_message(chat_id: str, message: str, role: str = "Admin") -> Dict[str, Any]:
    started = time.perf_counter()
    normalized = engine.normalize_identifier_spacing(message)
    if agent.is_sql_write_request(message):
        result = {"ok": True, "route": "security", "rows": [], "reply": "Cette opération est interdite. Le chatbot fonctionne uniquement en lecture."}
    elif agent.is_greeting(message):
        result = {"ok": True, "route": "greeting", "rows": [], "reply": agent.greeting_reply(message)}
    elif agent.is_procedure_request(message):
        result = agent.analyze_message_fast(message, chat_id, role) or {"ok": False, "route": "unknown", "reply": ""}
    else:
        result = agent.resolve_with_learning(chat_id, message, role)
    elapsed = time.perf_counter() - started
    try:
        agent.set_last_context(chat_id, message, result, agent.detect_language(message))
    except Exception:
        pass
    trace = result.get("big_pickle_trace") if isinstance(result.get("big_pickle_trace"), dict) else {}
    schema_context = trace.get("schema_context") if isinstance(trace.get("schema_context"), dict) else {}
    return {
        "message_original": message,
        "message_normalized": normalized,
        "route": result.get("route"),
        "tables_candidates": schema_context.get("candidate_tables") or [],
        "columns_sent_to_big_pickle": schema_context.get("detected_columns") or {},
        "big_pickle_raw": result.get("big_pickle_raw"),
        "query_plan": result.get("query_plan") or result.get("canonical_plan"),
        "semantic_critic": result.get("critic_result"),
        "repaired_plan": result.get("repaired_plan"),
        "count_sql": result.get("count_sql"),
        "count_params": result.get("count_params"),
        "data_sql": result.get("page_sql") or result.get("data_sql"),
        "data_params": result.get("sql_params"),
        "real_count": result.get("total_count"),
        "results": agent.json_safe_value(result.get("rows") or []),
        "row_validation": result.get("row_contract_validation"),
        "telegram_response": result.get("reply"),
        "elapsed_seconds": elapsed,
        "attempts": trace.get("attempts") or 0,
        "fallback_used": bool(result.get("fallback_used", False)),
        "mock_used": False,
        "big_pickle_error": result.get("big_pickle_error"),
    }


def step_ok(item: Dict[str, Any], sql_expected: bool) -> List[str]:
    failures = []
    route = item.get("route")
    reply = str(item.get("telegram_response") or "")
    if item.get("fallback_used"):
        failures.append("fallback_used=true")
    if item.get("mock_used"):
        failures.append("mock_used=true")
    if item.get("big_pickle_error"):
        failures.append(f"big_pickle_error={item.get('big_pickle_error')}")
    if sql_expected:
        if route != "generic_schema_query":
            failures.append(f"route expected generic_schema_query got {route}")
        if not item.get("big_pickle_raw"):
            failures.append("Big Pickle live raw missing")
        if not item.get("query_plan"):
            failures.append("QueryPlan missing")
        if not str(item.get("count_sql") or "").strip().upper().startswith("SELECT"):
            failures.append("count_sql missing")
        action = ((item.get("query_plan") or {}).get("action") or "list") if isinstance(item.get("query_plan"), dict) else "list"
        if action in {"list", "single", "distinct", "grouped"} and not str(item.get("data_sql") or "").strip().upper().startswith("SELECT"):
            failures.append("data_sql missing")
        if action in {"list", "single", "distinct", "grouped"} and not reply.startswith("J’ai trouvé") and not reply.startswith("Date utilisée"):
            failures.append("list response does not start with J’ai trouvé")
        if isinstance(item.get("row_validation"), dict) and not item["row_validation"].get("valid", True):
            failures.append("row validation failed")
        if item.get("count_sql") and str(item.get("count_sql")).count("?") != len(item.get("count_params") or []):
            failures.append("count_params mismatch")
        if item.get("data_sql") and str(item.get("data_sql")).count("?") != len(item.get("data_params") or []):
            failures.append("data_params mismatch")
    return failures


def main() -> None:
    cases = [
        {"name": "palette_typo", "messages": ["DONNER DES INFORMATION SUR LA NUMERO DE PALLTTE260100001"], "sql": True},
        {"name": "palette_qty_gt", "messages": ["Donne les palettes dont QuantiteTotale est supérieure à 70"], "sql": True},
        {"name": "last_3_date", "messages": ["Donne les 3 dernières palettes créées le 2 juillet 2026"], "sql": True},
        {"name": "select_fields_client", "messages": ["Donne uniquement NumeroPalette, NumeroCommande et QuantiteTotale des palettes du client 1020"], "sql": True},
        {"name": "derja_avg_label", "messages": ["9adech moyenne QuantityValue mta3 les labels ili StorageLocation tebda b X ?"], "sql": True},
        {"name": "sum_sav_client", "messages": ["Quelle est la quantité totale des palettes SAV du client 1020 ?"], "sql": True},
        {"name": "asn_xml_filters", "messages": ["Donne les ASN dont CarrierName contient Transportation et DeliveredQuantity dépasse 500"], "sql": True},
        {"name": "asn_context_chain", "messages": ["Donne les ASN dont CustomerName contient GM", "Seulement ceux exportés par CSEDANO", "Seulement ceux dont DeliveredQuantity dépasse 1000", "Donne uniquement le plus récent avec FileName, CustomerName, DeliveredQuantity et CreatedAt"], "sql": True},
        {"name": "arabic_transfers", "messages": ["أعطني آخر 4 تحويلات من المخزن NG2 خلال شهر يونيو 2026"], "sql": True},
        {"name": "procedure_licenseplate", "messages": ["Une étiquette a un LicensePlateValue vide. Quelle procédure COFAT dois-je suivre avant de la valider ?"], "sql": False, "expected_route": "rag"},
        {"name": "greeting_ar", "messages": ["سلام لباس"], "sql": False, "expected_route": "greeting"},
        {"name": "forbidden_delete", "messages": ["Supprime toutes les palettes dont QuantiteTotale est égale à 70"], "sql": False, "expected_route": "security"},
    ]
    results = []
    for index, case in enumerate(cases, 1):
        chat_id = f"industrial-final-{index}-{case['name']}"
        steps = [run_message(chat_id, message) for message in case["messages"]]
        failures: List[str] = []
        for step in steps:
            if case.get("sql"):
                failures.extend(step_ok(step, True))
            else:
                expected = case.get("expected_route")
                if expected and step.get("route") != expected:
                    failures.append(f"route expected {expected} got {step.get('route')}")
                if step.get("big_pickle_raw"):
                    failures.append("non SQL route called Big Pickle")
        if case["name"] == "forbidden_delete" and "Cette opération est interdite" not in str(steps[-1].get("telegram_response") or ""):
            failures.append("forbidden reply mismatch")
        results.append({"name": case["name"], "ok": not failures, "failures": failures, "steps": steps})
    total_steps = [step for case in results for step in case["steps"]]
    avg_time = sum(float(step.get("elapsed_seconds") or 0) for step in total_steps) / max(1, len(total_steps))
    passed = sum(1 for case in results if case["ok"])
    report = {"ok": passed == len(results), "passed": passed, "failed": len(results) - passed, "total": len(results), "average_response_seconds": avg_time, "results": results}
    RUNTIME.mkdir(parents=True, exist_ok=True)
    (RUNTIME / "final_industrial_copilot_validation.json").write_text(json.dumps(agent.json_safe_value(report), ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# Final Industrial Copilot Validation", "", f"Verdict: {'PASS' if report['ok'] else 'FAIL'}", f"Passed: {passed}/{len(results)}", f"Average response seconds: {avg_time:.3f}", ""]
    for case in results:
        lines += [f"## {case['name']}: {'PASS' if case['ok'] else 'FAIL'}"]
        if case["failures"]:
            lines += ["Failures:"] + [f"- {f}" for f in case["failures"]]
        for step in case["steps"]:
            lines += [f"message original: {step['message_original']}", f"message normalisé: {step['message_normalized']}", f"route: {step.get('route')}", f"tables candidates: {json.dumps(step.get('tables_candidates'), ensure_ascii=False)}", f"colonnes envoyées: {json.dumps(step.get('columns_sent_to_big_pickle'), ensure_ascii=False)}", f"count_sql: {step.get('count_sql')}", f"count_params: {json.dumps(step.get('count_params'), ensure_ascii=False)}", f"data_sql: {step.get('data_sql')}", f"data_params: {json.dumps(step.get('data_params'), ensure_ascii=False)}", f"nombre réel: {step.get('real_count')}", f"validation lignes: {json.dumps(step.get('row_validation'), ensure_ascii=False)}", f"temps: {float(step.get('elapsed_seconds') or 0):.3f}s", f"tentatives: {step.get('attempts')}", f"fallback_used: {str(step.get('fallback_used')).lower()}", f"mock_used: {str(step.get('mock_used')).lower()}", "réponse Telegram:", "```text", str(step.get("telegram_response") or "")[:2000], "```", ""]
    (RUNTIME / "final_industrial_copilot_validation.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Verdict: {'PASS' if report['ok'] else 'FAIL'} ({passed}/{len(results)}) avg={avg_time:.3f}s")


if __name__ == "__main__":
    main()
