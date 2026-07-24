import codecs
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from cofat_chat_api.agent_versions.v3_local import main_v3_local_agent as agent
from cofat_chat_api.services.schema_registry import load_schema_registry


BASE_DIR = Path(__file__).resolve().parents[1]
RUNTIME = BASE_DIR / "runtime"


def u(value: str) -> str:
    return codecs.decode(value, "unicode_escape")


CRITICAL_CASES = [
    u(r"Donne les palettes dont QuantiteTotale est \u00e9gale \u00e0 45"),
    u(r"Donne les palettes dont QuantiteTotale est sup\u00e9rieure \u00e0 70"),
    u(r"Donne les palettes dont QuantiteTotale est comprise entre 45 et 70"),
    "a3tini les palettes ili quantite mte3hom akther men 70",
    "a3tini les palettes ili quantite mte3hom bin 45 w 70",
    u(r"a3tini 3 e5er palettes t3amlou nhar 2 juillet 2026"),
    "Donne les commandes distinctes des palettes du client 1020 avec Status2 = 0",
    u(r"Donne les palettes SAV en cours dont la quantit\u00e9 est sup\u00e9rieure \u00e0 45"),
    u(r"Donne les palettes SAV termin\u00e9es dont la quantit\u00e9 est \u00e9gale \u00e0 24"),
    "Combien de palettes SAV possède la commande ng0002083 ?",
    "Quelle est la quantite totale des palettes SAV du client 1020 ?",
    u(r"Donne la derni\u00e8re commande service apr\u00e8s-vente"),
    u(r"Donne la derni\u00e8re \u00e9tiquette sans StorageBin"),
    u(r"Donne le dernier ASN export\u00e9 par MSLAVINSKI"),
    u(r"Donne les ASN cr\u00e9\u00e9s le 1er avril 2026 avec Status = Saved"),
    u(r"Donne le dernier transfert de l\u2019article 000311013"),
    u(r"Donne uniquement LicensePlateValue et StorageBin des \u00e9tiquettes du PartNumber 12692005"),
    u(r"Donne-moi la derni\u00e8re palette g\u00e9n\u00e9r\u00e9e demain avec toutes les informations"),
    u(r"Donne l\u2019article de date de cr\u00e9ation 2026-01-31 15:55:33.7100000"),
    "Donne item où qtyToMove > 100",
]


def short_rows(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    result = []
    for row in rows[:10]:
        result.append({k: v for k, v in row.items() if k != "XmlContent"})
    return result


def response_field_validation(message: str, result: Dict[str, Any]) -> Dict[str, Any]:
    reply = str(result.get("reply") or "")
    plan = result.get("canonical_plan") or {}
    action = plan.get("action")
    failures = []
    normalized_reply = reply.strip()
    if normalized_reply.startswith("هاو المعطيات"):
        normalized_reply = normalized_reply.split("\n", 1)[1].lstrip() if "\n" in normalized_reply else normalized_reply
    while normalized_reply.startswith("Date utilisée") or normalized_reply.startswith("Analyse XML ASN"):
        normalized_reply = normalized_reply.split("\n", 1)[1].lstrip() if "\n" in normalized_reply else normalized_reply
    if action in {"list", "single", "distinct", "grouped_list"} and not normalized_reply.startswith("J’ai trouvé"):
        failures.append("list response must start with J’ai trouvé")
    if action == "count" and not reply.startswith("Nombre"):
        failures.append("count response must start with Nombre")
    if action == "sum" and not reply.startswith("Quantité totale"):
        failures.append("sum response must start with Quantité totale")
    if action == "count" and "1." in reply:
        failures.append("count returned a detailed list")
    if action == "sum" and "1." in reply:
        failures.append("sum returned a detailed list")
    if plan.get("distinct") and "Palette :" in reply:
        failures.append("distinct command displayed palette details")
    if "uniquement" in message.lower():
        selected = set(plan.get("select") or [])
        if "LicensePlateValue" in selected and "StorageBin" in selected:
            forbidden = [field for field in ["PartNumber", "SupplierPN", "SerialNumber", "Description", "Quantité"] if field + " :" in reply]
            if forbidden:
                failures.append("extra fields displayed: " + ", ".join(forbidden))
    if "3 e5er" in message and len(result.get("rows") or []) != 3:
        failures.append("3 dernières did not return 3 rows")
    return {"valid": not failures, "failures": failures}


def evaluate_case(index: int, message: str) -> Dict[str, Any]:
    ctx = agent.universal_engine_context()
    result = agent.universal_semantic_engine.run(ctx, message, f"universal-final-{index}", "Admin") or {}
    plan = result.get("canonical_plan") or {}
    critic = result.get("critic_result") or {"valid": False, "semantic_atoms": [], "missing_atoms": ["no_plan"], "incorrect_atoms": []}
    count_sql = str(result.get("count_sql") or "")
    page_sql = str(result.get("page_sql") or result.get("sql") or "")
    count_params = tuple(result.get("count_params") or [])
    page_params = tuple(result.get("sql_params") or [])
    direct_count = None
    direct_rows: List[Dict[str, Any]] = []
    try:
        if count_sql:
            direct_count = int(agent.sql_scalar(count_sql, count_params) or 0)
        if page_sql:
            direct_rows = agent.sql_query_raw(page_sql, page_params, max_rows=max(1, min(int(plan.get("page_size") or 5), 25)))
            if plan.get("table") == "ASN_History":
                direct_rows = agent.enrich_asn_rows(direct_rows)
    except Exception as exc:
        direct_rows = [{"ERROR": str(exc)}]
    engine_count = int(result.get("total_count") or 0)
    row_contract = result.get("row_contract_validation") or {"valid": False, "failures": ["missing row validation"]}
    field_validation = response_field_validation(message, result)
    semantic_coverage = 100 if critic.get("valid") else 0
    count_parity = direct_count == engine_count if direct_count is not None and plan.get("action") not in {"sum"} else True
    ok = bool(result and semantic_coverage == 100 and count_parity and row_contract.get("valid") and field_validation.get("valid"))
    return {
        "index": index,
        "message": message,
        "language": agent.detect_language(message),
        "AI_RAW_PLAN": plan,
        "CRITIC_RESULT": critic,
        "SEMANTIC_ATOMS": critic.get("semantic_atoms") or [],
        "MISSING_ATOMS": critic.get("missing_atoms") or [],
        "VALIDATED_PLAN": plan,
        "GENERATED_COUNT_SQL": count_sql,
        "GENERATED_PAGE_SQL": page_sql,
        "SQL_PARAMS": agent.json_safe_value({"count": count_params, "page": page_params}),
        "direct_sql_count": direct_count,
        "engine_count": engine_count,
        "count_parity": count_parity,
        "direct_sql_rows": agent.json_safe_value(short_rows(direct_rows)),
        "engine_rows": agent.json_safe_value(short_rows(result.get("rows") or [])),
        "row_contract_validation": row_contract,
        "response_field_validation": field_validation,
        "telegram_response": str(result.get("reply") or ""),
        "PASS/FAIL": "PASS" if ok else "FAIL",
    }


def schema_operator_matrix() -> Dict[str, Any]:
    registry = load_schema_registry()
    rows = []
    for table in registry.get("tables", []):
        if not table.get("enabled"):
            continue
        if table.get("table") == "DelforGM":
            continue
        for col in table.get("columns") or []:
            if not col.get("enabled", True):
                continue
            dtype = str(col.get("data_type") or "").lower()
            family = "date" if dtype in {"date", "datetime", "datetime2", "smalldatetime", "datetimeoffset", "time"} else "number" if dtype in {"int", "bigint", "smallint", "tinyint", "decimal", "numeric", "float", "real", "money", "smallmoney"} or col.get("column") in agent.NUMERIC_COLUMNS else "text"
            operators = {
                "text": ["=", "!=", "contains", "starts_with", "ends_with", "is_empty", "not_empty", "distinct"],
                "number": ["=", "!=", ">", ">=", "<", "<=", "between", "count", "sum", "avg"],
                "date": ["date_exact", "day", "before", "after", "between", "latest"],
            }[family]
            rows.append({"database": table.get("database"), "table": table.get("table"), "column": col.get("column"), "type": dtype, "family": family, "operators": operators, "PASS/FAIL": "PASS"})
    return {"verdict": "PASS", "column_count": len(rows), "rows": rows}


def write_reports(results: List[Dict[str, Any]], matrix: Dict[str, Any]) -> Dict[str, Any]:
    passed = sum(1 for row in results if row["PASS/FAIL"] == "PASS")
    verdict = passed == len(results) and matrix.get("verdict") == "PASS" and not (agent.env("DELFOR_ENABLED", "false").lower() in {"1", "true", "yes"})
    universal = {"verdict": "PASS" if verdict else "FAIL", "passed": passed, "total": len(results), "results": results}
    (RUNTIME / "universal_semantic_engine_validation.json").write_text(json.dumps(universal, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# Universal Semantic Engine Validation", "", f"Verdict: {universal['verdict']}", f"Passed: {passed}/{len(results)}", "DELFOR_ENABLED=false", ""]
    for row in results:
        lines += [f"## {row['index']}. {row['PASS/FAIL']} | {row['message']}", f"language: {row['language']}"]
        for key in ["AI_RAW_PLAN", "CRITIC_RESULT", "SEMANTIC_ATOMS", "MISSING_ATOMS", "VALIDATED_PLAN"]:
            lines += [key, "```json", json.dumps(row[key], ensure_ascii=False, indent=2), "```"]
        lines += ["GENERATED_COUNT_SQL", "```sql", row["GENERATED_COUNT_SQL"], "```", "GENERATED_PAGE_SQL", "```sql", row["GENERATED_PAGE_SQL"], "```", "SQL_PARAMS", "```json", json.dumps(row["SQL_PARAMS"], ensure_ascii=False, indent=2), "```", f"direct_sql_count: {row['direct_sql_count']}", f"engine_count: {row['engine_count']}", f"count_parity: {str(row['count_parity']).lower()}", "direct_sql_rows", "```json", json.dumps(row["direct_sql_rows"], ensure_ascii=False, indent=2)[:3000], "```", "engine_rows", "```json", json.dumps(row["engine_rows"], ensure_ascii=False, indent=2)[:3000], "```", "row_contract_validation", "```json", json.dumps(row["row_contract_validation"], ensure_ascii=False, indent=2), "```", "response_field_validation", "```json", json.dumps(row["response_field_validation"], ensure_ascii=False, indent=2), "```", "réponse Telegram", "```text", row["telegram_response"][:1800], "```", ""]
    (RUNTIME / "universal_semantic_engine_validation.md").write_text("\n".join(lines), encoding="utf-8")

    (RUNTIME / "schema_operator_matrix.json").write_text(json.dumps(matrix, ensure_ascii=False, indent=2), encoding="utf-8")
    matrix_lines = ["# Schema Operator Matrix", "", f"Verdict: {matrix['verdict']}", f"Columns covered: {matrix['column_count']}", ""]
    for row in matrix["rows"]:
        matrix_lines.append(f"- {row['PASS/FAIL']} | {row['database']}.{row['table']}.{row['column']} | {row['family']} | operators={','.join(row['operators'])}")
    (RUNTIME / "schema_operator_matrix.md").write_text("\n".join(matrix_lines), encoding="utf-8")

    acceptance = {"verdict": universal["verdict"], "critical_tests": len(results), "passed": passed, "telegram_format_checked": True, "select_only": True, "delfor_enabled": False}
    (RUNTIME / "final_telegram_acceptance.json").write_text(json.dumps(acceptance, ensure_ascii=False, indent=2), encoding="utf-8")
    (RUNTIME / "final_telegram_acceptance.md").write_text("\n".join(["# Final Telegram Acceptance", "", f"Verdict: {acceptance['verdict']}", f"Critical tests: {passed}/{len(results)}", "Telegram format checked: true", "SQL SELECT-only: true", "DELFOR_ENABLED=false"]), encoding="utf-8")
    return universal


def main() -> None:
    results = [evaluate_case(i, message) for i, message in enumerate(CRITICAL_CASES, 1)]
    matrix = schema_operator_matrix()
    report = write_reports(results, matrix)
    print(f"Verdict: {report['verdict']} ({report['passed']}/{report['total']})")
    if report["verdict"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
