import codecs
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from cofat_chat_api.agent_versions.v3_local import main_v3_local_agent as a


OUT = Path("cofat_chat_api/runtime/compositional_natural_language_validation.md")


def u(value: str) -> str:
    return codecs.decode(value, "unicode_escape")


def run(chat_id: str, message: str) -> dict:
    if not a.get_session(chat_id):
        a.set_session(chat_id, {"RoleId": 1, "RoleName": "Admin"}, {"user_id": 1})
    plan = a.semantic_plan_from_message(message, chat_id)
    coverage = a.validate_semantic_coverage(message, plan or {}) if plan else {"atoms": [], "missing": ["no_plan"], "coverage": 0}
    result = a.execute_semantic_plan(plan or {}) if plan else None
    if not result:
        result = a.analyze_message_fast(message, chat_id, "Admin") or {}
    a.set_last_context(chat_id, message, result, a.detect_language(message))
    return {"message": message, "plan": plan or result.get("semantic_plan") or {}, "coverage": coverage, "result": result}


def has_filter(item: dict, column: str, operator: str | None = None, value: str | None = None) -> bool:
    for current in item["plan"].get("filters") or []:
        if current.get("column") != column:
            continue
        if operator is not None and current.get("operator") != operator:
            continue
        if value is not None and str(current.get("value")) != str(value):
            continue
        return True
    return False


def engine_count_from_sql(result: dict) -> int:
    generated_sql = str(result.get("sql") or "")
    if " FROM " not in generated_sql:
        return 0
    tail = generated_sql.split(" FROM ", 1)[1]
    tail = re.split(r"\s+ORDER\s+BY\s+", tail, maxsplit=1, flags=re.I)[0]
    return int(a.sql_scalar("SELECT COUNT(1) FROM " + tail, tuple(result.get("sql_params") or [])) or 0)


def asn_direct_check(result: dict) -> dict:
    params = ("2026-04-01 00:00:00", "2026-04-02 00:00:00", "Saved")
    direct_count = int(a.sql_scalar(
        "SELECT COUNT(1) FROM [EDI_CWH_NOG].[dbo].[ASN_History] "
        "WHERE [CreatedAt] >= CONVERT(datetime2(7), ?) "
        "AND [CreatedAt] < CONVERT(datetime2(7), ?) "
        "AND LTRIM(RTRIM(CAST([Status] AS NVARCHAR(4000)))) = ?",
        params,
    ) or 0)
    direct_rows = a.sql_query(
        "SELECT [Id], [FileName], [DocumentNumber], [Status], [UserName], [CreatedAt] "
        "FROM [EDI_CWH_NOG].[dbo].[ASN_History] "
        "WHERE [CreatedAt] >= CONVERT(datetime2(7), ?) "
        "AND [CreatedAt] < CONVERT(datetime2(7), ?) "
        "AND LTRIM(RTRIM(CAST([Status] AS NVARCHAR(4000)))) = ? "
        "ORDER BY [CreatedAt] DESC, [Id] DESC",
        params,
        max_rows=max(direct_count, 25),
    )
    engine_rows = result.get("rows") or []
    engine_rows_for_report = [{key: row.get(key) for key in ["Id", "FileName", "DocumentNumber", "Status", "UserName", "CreatedAt"]} for row in engine_rows]
    direct_ids = {row.get("Id") for row in direct_rows}
    engine_ids = {row.get("Id") for row in engine_rows}
    engine_count = engine_count_from_sql(result)
    return {
        "direct_sql_count": direct_count,
        "engine_count": engine_count,
        "direct_sql_rows": a.json_safe_value(direct_rows),
        "engine_rows": a.json_safe_value(engine_rows_for_report),
        "sql_response_parity": direct_count == engine_count and engine_ids.issubset(direct_ids),
    }


def pass_label_empty_storagebin(item: dict) -> tuple[bool, dict]:
    plan = item["plan"]
    result = item["result"]
    rows = result.get("rows") or []
    normalized = result.get("normalized_plan") or {}
    order_by = plan.get("order_by") or []
    sql_response_parity = bool(
        result.get("table") == "Label"
        and has_filter(item, "StorageBin", "is_empty")
        and plan.get("limit") == 1
        and order_by == [{"column": "CreatedDate", "direction": "DESC"}, {"column": "IdEdi", "direction": "DESC"}]
        and plan.get("requested_fields") == []
        and normalized.get("select")
        and "StorageBin" in normalized.get("select")
        and len(rows) == 1
        and not str(rows[0].get("StorageBin") or "").strip()
        and "StorageBin" in str(result.get("reply") or "")
    )
    return item["coverage"].get("coverage") == 100 and sql_response_parity, {"sql_response_parity": sql_response_parity}


def pass_asn_april_saved(item: dict) -> tuple[bool, dict]:
    plan = item["plan"]
    result = item["result"]
    tf = plan.get("time_filter") or {}
    direct = asn_direct_check(result)
    plan_ok = (
        result.get("table") == "ASN_History"
        and tf.get("basis") == "CreatedAt"
        and tf.get("start") == "2026-04-01 00:00:00"
        and tf.get("end") == "2026-04-02 00:00:00"
        and has_filter(item, "Status", "=", "Saved")
        and plan.get("requested_fields") == []
    )
    return item["coverage"].get("coverage") == 100 and plan_ok and bool(direct["sql_response_parity"]), direct


def main() -> None:
    cases = [
        ("latest_label_empty_storagebin", [run("comp-two-1", u(r"Donne la derni\u00e8re \u00e9tiquette sans StorageBin"))], pass_label_empty_storagebin),
        ("asn_april_saved", [run("comp-two-2", u(r"Donne les ASN cr\u00e9\u00e9s le 1er avril 2026 avec Status = Saved"))], pass_asn_april_saved),
    ]
    evaluated = []
    for name, steps, checker in cases:
        ok, extra = checker(steps[-1])
        evaluated.append((name, steps, ok, extra))
    verdict = all(ok for _, _, ok, _ in evaluated)
    lines = ["# Compositional Natural Language Validation", "", "Verdict: " + ("PASS" if verdict else "FAIL"), ""]
    for index, (name, steps, ok, extra) in enumerate(evaluated, 1):
        lines += [f"## {index}. {name}: " + ("PASS" if ok else "FAIL"), ""]
        for step in steps:
            result = step["result"]
            plan = step["plan"]
            coverage = step["coverage"]
            lines += [
                f"message original: {step['message']}",
                "[AI_RAW_PLAN]",
                "```json",
                json.dumps(plan, ensure_ascii=False, indent=2),
                "```",
                "[SEMANTIC_ATOMS]",
                "```json",
                json.dumps(coverage.get("atoms"), ensure_ascii=False, indent=2),
                "```",
                "[MISSING_ATOMS]",
                "```json",
                json.dumps(coverage.get("missing"), ensure_ascii=False, indent=2),
                "```",
                "[VALIDATED_PLAN]",
                "```json",
                json.dumps(result.get("normalized_plan") or {}, ensure_ascii=False, indent=2),
                "```",
                "[GENERATED_SQL]",
                "```sql",
                str(result.get("sql") or ""),
                "```",
                "[SQL_PARAMS]",
                "```json",
                json.dumps(result.get("sql_params") or [], ensure_ascii=False, indent=2),
                "```",
                f"semantic_coverage: {coverage.get('coverage')}%",
                f"table: {result.get('table')}",
                f"returned_rows: {len(result.get('rows') or [])}",
                "direct_sql_count: " + str(extra.get("direct_sql_count", "N/A")),
                "engine_count: " + str(extra.get("engine_count", "N/A")),
                "sql_response_parity: " + str(bool(extra.get("sql_response_parity"))).lower(),
                "direct_sql_rows:",
                "```json",
                json.dumps(extra.get("direct_sql_rows", []), ensure_ascii=False, indent=2)[:3000],
                "```",
                "engine_rows:",
                "```json",
                json.dumps(extra.get("engine_rows", result.get("rows") or []), ensure_ascii=False, indent=2)[:3000],
                "```",
                "reponse Telegram:",
                "```text",
                str(result.get("reply") or "")[:1600],
                "```",
                "",
            ]
        lines += [f"PASS/FAIL: {'PASS' if ok else 'FAIL'}", ""]
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print("Verdict:", "PASS" if verdict else "FAIL")
    for name, _, ok, extra in evaluated:
        if not ok:
            print("FAIL", name, json.dumps(extra, ensure_ascii=False)[:1000])


if __name__ == "__main__":
    main()
