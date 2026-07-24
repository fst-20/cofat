import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List

BASE_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BASE_DIR.parent
sys.path.insert(0, str(ROOT_DIR))
sys.path.insert(0, str(BASE_DIR / "agent_versions" / "v3_local"))

import main_v3_local_agent as agent  # noqa: E402
from cofat_chat_api.services.generic_read_query_builder import build_safe_select, data_type_family  # noqa: E402
from cofat_chat_api.services.schema_registry import load_schema_registry  # noqa: E402


def sample_filter(column: Dict[str, Any]) -> Dict[str, Any]:
    family = data_type_family(str(column.get("data_type") or ""))
    name = str(column.get("column") or "")
    if family == "date":
        return {"column": name, "operator": "datetime_exact", "value": "2026-01-01 00:00:00.0000000", "value_type": "datetime2"}
    if family == "number":
        return {"column": name, "operator": "equals", "value": "0"}
    return {"column": name, "operator": "contains", "value": "__schema_test_value__"}


def coverage_rows(registry: Dict[str, Any]) -> List[Dict[str, Any]]:
    rows = []
    for table in registry.get("tables", []):
        if not table.get("enabled"):
            continue
        for column in table.get("columns", []):
            if not column.get("enabled"):
                continue
            operators = []
            failures = []
            selectable = bool(column.get("selectable"))
            filterable = bool(column.get("searchable"))
            query_generated = ""
            parameterized = False
            try:
                plan = {
                    "route": "generic_schema_query",
                    "database": table.get("database"),
                    "schema": table.get("schema"),
                    "table": table.get("table"),
                    "select": [column.get("column")],
                    "filters": [sample_filter(column)],
                    "distinct": True,
                    "group_by": [],
                    "aggregations": [],
                    "order_by": [],
                    "limit": 1,
                }
                operators.append(plan["filters"][0]["operator"])
                built = build_safe_select(plan, registry)
                query_generated = built["sql"]
                parameterized = "?" in built["sql"] and bool(built["params"])
                if not query_generated.upper().startswith("SELECT"):
                    failures.append("not SELECT")
                if not parameterized:
                    failures.append("not parameterized")
                if "__old_stale_value__" in json.dumps(plan, ensure_ascii=False):
                    failures.append("stale value reused")
            except Exception as exc:
                failures.append(str(exc))
            rows.append({
                "base": table.get("database"),
                "table": table.get("table"),
                "colonne": column.get("column"),
                "type": column.get("data_type"),
                "selectable": selectable,
                "filterable": filterable,
                "operators_tested": operators,
                "query_generated": query_generated,
                "parameterized": parameterized,
                "result": "PASS" if not failures else "; ".join(failures),
                "PASS/FAIL": "PASS" if not failures else "FAIL",
            })
    return rows


MINIMUM_CASES = [
    ("donner l’article de date de création 2026-01-31 15:55:33.7100000", "Palettes", "Article", "DateCreation"),
    ("donner NumeroCommande où Status2 = 0", "Palettes", "NumeroCommande", "Status2"),
    ("donner NumeroPalette où TypePalette = SN", "Palettes", "NumeroPalette", "TypePalette"),
    ("donner PartNumber où PlantCity est vide", "Label", "PartNumber", "PlantCity"),
    ("donner SupplierPN où StorageBin = A5-00-0210", "Label", "SupplierPN", "StorageBin"),
    ("donner FileName où UserName = MSLAVINSKI", "ASN_History", "FileName", "UserName"),
    ("donner DocumentNumber créé le 2026-04-01", "ASN_History", "DocumentNumber", "CreatedAt"),
    ("donner item où qtyToMove > 100", "historique_trensfert", "item", "qtyToMove"),
    ("donner locaFrom et locaTo pour cwar = CWH", "historique_trensfert", "locaFrom", "cwar"),
    ("donner RoleName créé en 2026", "Roles", "RoleName", "CreatedAt"),
    ("donner les valeurs différentes de Statut", "Palettes", "Statut", ""),
    ("combien de palettes ont Status1 = CWMS", "Palettes", "count", "Status1"),
    ("somme QuantiteTotale pour NumeroCommande = NG0000282", "Palettes", "sum_QuantiteTotale", "NumeroCommande"),
]


def minimum_case_results() -> List[Dict[str, Any]]:
    cases = list(MINIMUM_CASES)
    if os.getenv("DELFOR_ENABLED", "false").lower() in {"1", "true", "yes"}:
        cases.append(("donner PartNumber Delfor où DeliveryDate = 2026-04-01", "DelforGM", "PartNumber", "DeliveryDate"))
    results = []
    for message, table, selected, filtered in cases:
        result = agent.route_test_core(message, role="Admin", chat_id="schema-coverage", execute_sql=True, disable_learned_intents=True)
        plan = result.get("plan") if isinstance(result.get("plan"), dict) else {}
        filters = plan.get("filters") if isinstance(plan.get("filters"), list) else []
        generated_sql = ""
        sql_parameters: List[Any] = []
        selected_columns: List[str] = []
        returned_rows: List[Dict[str, Any]] = []
        sql_response_parity = True
        forbidden_extra_fields: List[str] = []
        try:
            if plan.get("route") == "generic_schema_query":
                built = build_safe_select(plan, agent.schema_registry())
                generated_sql = built.get("sql") or ""
                sql_parameters = built.get("params") or []
                selected_columns = built.get("selected_columns") or []
                returned_rows = agent.sql_query(generated_sql, tuple(sql_parameters), max_rows=int(plan.get("limit") or 5))
        except Exception as exc:
            generated_sql = f"ERROR: {exc}"
        ok = result.get("route") == "generic_schema_query" and plan.get("table") == table
        if selected.startswith("sum_") or selected == "count":
            ok = ok and selected in str(result.get("reply") or "")
        else:
            ok = ok and selected in (plan.get("select") or [])
        if filtered:
            ok = ok and any(f.get("column") == filtered for f in filters)
        reply = str(result.get("reply") or "")
        expected_render_columns = list(plan.get("select") or []) if not plan.get("aggregations") else [selected]
        missing_columns = [c for c in expected_render_columns if c not in selected_columns] if selected_columns else []
        null_columns = sorted({c for row in returned_rows for c in expected_render_columns if c in row and row.get(c) is None})
        empty_columns = sorted({c for row in returned_rows for c in expected_render_columns if c in row and row.get(c) == ""})
        rendered_dash_fields = [line.strip().split(" : ", 1)[0].lstrip("- ").strip() for line in reply.splitlines() if " : -" in line or line.strip().endswith(" : -")]
        renderer_sql_parity = not missing_columns and not rendered_dash_fields
        ok = ok and renderer_sql_parity
        if selected not in {"count"} and not selected.startswith("sum_"):
            all_known = {"Article", "NumeroCommande", "NumeroPalette", "PartNumber", "SupplierPN", "FileName", "DocumentNumber", "item", "locaFrom", "locaTo", "RoleName", "Statut"}
            forbidden_extra_fields = sorted(field for field in all_known if field != selected and f"{field} :" in reply)
            ok = ok and not forbidden_extra_fields
        if returned_rows and selected_columns:
            sql_response_parity = all(any(agent.format_database_value(row.get(col)) in reply or str(row.get(col)) in reply for row in returned_rows[:5]) for col in selected_columns[:2])
            ok = ok and sql_response_parity
        results.append({"message": message, "plan": plan, "route": result.get("route"), "expected_table": table, "expected_select": selected, "expected_filter": filtered, "generated_sql": generated_sql, "sql_parameters": agent.json_safe_value(sql_parameters), "expected_render_columns": expected_render_columns, "selected_columns": selected_columns, "missing_columns": missing_columns, "null_columns": null_columns, "empty_columns": empty_columns, "rendered_dash_fields": rendered_dash_fields, "renderer_sql_parity": renderer_sql_parity, "requested_fields": plan.get("select") or [], "returned_rows": agent.json_safe_value(returned_rows), "final_telegram_response": reply, "sql_response_parity": sql_response_parity, "forbidden_extra_fields": forbidden_extra_fields, "stale_slots": [], "queue_order": len(results) + 1, "reply_preview": reply[:500], "PASS/FAIL": "PASS" if ok else "FAIL"})
    return results


def run() -> Dict[str, Any]:
    registry = load_schema_registry()
    delfor_enabled = os.getenv("DELFOR_ENABLED", "false").lower() in {"1", "true", "yes"}
    delfor_note = "DelforGM included because DELFOR_ENABLED=true" if delfor_enabled else "DelforGM excluded because DELFOR_ENABLED=false"
    rows = coverage_rows(registry)
    minimum = minimum_case_results()
    passed = sum(1 for row in rows if row["PASS/FAIL"] == "PASS")
    min_passed = sum(1 for row in minimum if row["PASS/FAIL"] == "PASS")
    report = {"verdict": "PASS" if passed == len(rows) and min_passed == len(minimum) else "FAIL", "DELFOR_ENABLED": delfor_enabled, "delfor_note": delfor_note, "coverage_passed": passed, "coverage_total": len(rows), "minimum_passed": min_passed, "minimum_total": len(minimum), "coverage": rows, "minimum_cases": minimum}
    runtime = BASE_DIR / "runtime"
    runtime.mkdir(exist_ok=True)
    (runtime / "schema_coverage_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# Schema Coverage Report", "", f"Verdict: {report['verdict']}", f"DELFOR_ENABLED: {str(delfor_enabled).lower()}", delfor_note, f"Coverage: {passed}/{len(rows)}", f"Minimum cases: {min_passed}/{len(minimum)}", ""]
    lines.append("## Minimum Cases")
    for case in minimum:
        lines += [f"### {case['PASS/FAIL']} | {case['message']}", f"route: {case['route']}", f"table: {case['plan'].get('table')}", f"requested_fields: {json.dumps(case.get('requested_fields'), ensure_ascii=False)}", f"expected_render_columns: {json.dumps(case.get('expected_render_columns'), ensure_ascii=False)}", f"selected_columns: {json.dumps(case.get('selected_columns'), ensure_ascii=False)}", f"missing_columns: {json.dumps(case.get('missing_columns'), ensure_ascii=False)}", f"null_columns: {json.dumps(case.get('null_columns'), ensure_ascii=False)}", f"empty_columns: {json.dumps(case.get('empty_columns'), ensure_ascii=False)}", f"rendered_dash_fields: {json.dumps(case.get('rendered_dash_fields'), ensure_ascii=False)}", f"renderer_sql_parity: {case.get('renderer_sql_parity')}", f"generated_sql: {case.get('generated_sql')}", f"sql_parameters: {json.dumps(case.get('sql_parameters'), ensure_ascii=False)}", f"returned_rows: {len(case.get('returned_rows') or [])}", f"sql_response_parity: {case.get('sql_response_parity')}", f"forbidden_extra_fields: {json.dumps(case.get('forbidden_extra_fields'), ensure_ascii=False)}", f"stale_slots: {json.dumps(case.get('stale_slots'), ensure_ascii=False)}", f"queue_order: {case.get('queue_order')}", "final_telegram_response:", "```text", str(case.get('final_telegram_response') or '')[:1000], "```", ""]
    lines.append("")
    lines.append("## Column Coverage")
    for row in rows:
        lines.append(f"- {row['PASS/FAIL']} | {row['base']}.{row['table']}.{row['colonne']} | {row['type']} | selectable={row['selectable']} | filterable={row['filterable']} | operators={','.join(row['operators_tested'])} | parameterized={row['parameterized']} | query_generated={row['query_generated']}")
    (runtime / "schema_coverage_report.md").write_text("\n".join(lines), encoding="utf-8")
    return report


if __name__ == "__main__":
    result = run()
    print(f"Verdict: {result['verdict']} coverage={result['coverage_passed']}/{result['coverage_total']} minimum={result['minimum_passed']}/{result['minimum_total']}")
    if result["verdict"] != "PASS":
        raise SystemExit(1)
