import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from cofat_chat_api.agent_versions.v3_local.main_v3_local_agent import (
    BASE_DIR,
    asn_by_reference,
    extract_xml_filename,
    quote_name,
    route_test_core,
    sql_query_raw,
    table_sql_name,
    xml_suffix_tokens,
)


FILES = [
    "ASN GM SILAO NG0000993.xml",
    "ASN GM FIN.xlsx984.xml",
    "ASN GM FIN.xlsx985.xml",
]


def direct_sql(filename: str) -> List[Dict[str, Any]]:
    select = ["Id", "FileName", "DocumentNumber", "Status", "UserName", "CreatedAt", "FileSize", "XmlContent"]
    attempts: List[Tuple[str, Tuple[Any, ...]]] = [
        ("WHERE LOWER(LTRIM(RTRIM(CAST([FileName] AS NVARCHAR(500))))) = LOWER(LTRIM(RTRIM(?)))", (filename,)),
        ("WHERE LOWER(REPLACE(LTRIM(RTRIM(CAST([FileName] AS NVARCHAR(500)))), ' ', '')) = LOWER(REPLACE(LTRIM(RTRIM(?)), ' ', ''))", (filename,)),
        ("WHERE CAST([FileName] AS NVARCHAR(500)) COLLATE Latin1_General_CI_AI LIKE ?", (f"%{filename}%",)),
    ]
    for token in xml_suffix_tokens(filename):
        attempts.append(("WHERE CAST([FileName] AS NVARCHAR(500)) COLLATE Latin1_General_CI_AI LIKE ?", (f"%{token}%",)))
    for where, params in attempts:
        sql = f"SELECT TOP 20 " + ", ".join(quote_name(c) for c in select) + f" FROM {table_sql_name('ASN_History')} {where} ORDER BY [CreatedAt] DESC"
        rows = sql_query_raw(sql, params, max_rows=20)
        if rows:
            return rows
    return []


def main() -> None:
    results = []
    for file_name in FILES:
        message = f"{file_name} DONNER SON DOCUMENT NUMBER SEULEMENT"
        extracted = extract_xml_filename(message)
        direct_rows = direct_sql(file_name)
        chatbot = asn_by_reference(message) or {}
        filters = chatbot.get("filters") or []
        first_filter = filters[0] if filters else {}
        route = route_test_core(message, role="Admin", chat_id="dynamic-asn", execute_sql=False, disable_learned_intents=True)
        ok = (
            extracted == file_name
            and first_filter.get("column") == "FileName"
            and first_filter.get("value") == file_name
            and bool(chatbot.get("rows")) == bool(direct_rows)
        )
        results.append({
            "file_name": file_name,
            "exists_in_sql": bool(direct_rows),
            "direct_sql_rows": len(direct_rows),
            "agent_extracted_filename": extracted,
            "final_filter_column": first_filter.get("column"),
            "final_filter_value": first_filter.get("value"),
            "chatbot_rows": len(chatbot.get("rows") or []),
            "route": route.get("route"),
            "verdict": "PASS" if ok else "FAIL",
        })
    report = {"ok": all(r["verdict"] == "PASS" for r in results), "results": results}
    runtime = BASE_DIR / "runtime"
    runtime.mkdir(parents=True, exist_ok=True)
    (runtime / "dynamic_asn_filename_search_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# Dynamic ASN Filename Search Report", "", f"Verdict: {'PASS' if report['ok'] else 'FAIL'}", ""]
    for item in results:
        lines += [f"## {item['file_name']}: {item['verdict']}", f"exists_in_sql: {item['exists_in_sql']}", f"agent_extracted_filename: {item['agent_extracted_filename']}", f"final_filter: {item['final_filter_column']} = {item['final_filter_value']}", f"direct_sql_rows: {item['direct_sql_rows']}", f"chatbot_rows: {item['chatbot_rows']}", ""]
    (runtime / "dynamic_asn_filename_search_report.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Verdict: {'PASS' if report['ok'] else 'FAIL'}")


if __name__ == "__main__":
    main()
