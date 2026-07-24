import argparse
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from cofat_chat_api.agent_versions.v3_local.main_v3_local_agent import (
    BASE_DIR,
    format_database_value,
    get_allowed_columns,
    quote_name,
    route_test_core,
    sql_query_raw,
    table_sql_name,
)


IMPORTANT_COLUMNS = {
    "SupplierPN",
    "StorageBin",
    "MfgDate",
    "FifoDate",
    "LicensePlateValue",
    "PartNumber",
    "Quantity",
    "PartDescription",
    "SupplierCode",
    "StorageLocation",
    "PlantCode",
    "ContainerType",
    "GrossWeight",
}


def displayed_fields(reply: str) -> Dict[str, str]:
    fields: Dict[str, str] = {}
    in_first_record = False
    for line in reply.splitlines():
        stripped = line.strip()
        if stripped.startswith("1. Enregistrement"):
            in_first_record = True
            continue
        if stripped.startswith("2. Enregistrement"):
            break
        if not in_first_record:
            continue
        match = re.match(r"^-\s*([^:]+)\s*:\s*(.*)$", stripped)
        if match:
            fields[match.group(1).strip()] = match.group(2).strip()
    return fields


def direct_sql_row(table: str, column: str, value: str) -> Dict[str, Any]:
    columns = get_allowed_columns(table)
    if column not in columns:
        raise SystemExit(f"Column {column} is not allowed for table {table}")
    order_col = "IdEdi" if table == "Label" and "IdEdi" in columns else columns[0]
    sql = (
        f"SELECT TOP 1 "
        + ", ".join(quote_name(c) for c in columns)
        + f" FROM {table_sql_name(table)} WHERE LTRIM(RTRIM(CAST({quote_name(column)} AS NVARCHAR(255)))) = ? ORDER BY {quote_name(order_col)} DESC"
    )
    rows = sql_query_raw(sql, (value,), max_rows=1)
    return rows[0] if rows else {}


def make_report(table: str, column: str, value: str, sql_row: Dict[str, Any], reply: str) -> str:
    shown = displayed_fields(reply)
    sql_present = [k for k in sql_row.keys() if k != "XmlContent"]
    non_null = {k: v for k, v in sql_row.items() if v is not None and k != "XmlContent"}
    missing: List[str] = []
    different: List[str] = []
    replaced_by_dash: List[str] = []
    for key, sql_value in non_null.items():
        expected = format_database_value(sql_value)
        actual = shown.get(key)
        if actual is None:
            missing.append(key)
        elif actual == "-":
            replaced_by_dash.append(key)
        elif actual != expected:
            different.append(f"{key}: SQL={expected!r} reply={actual!r}")
    invented = [key for key in shown if key not in sql_row and not key.endswith("Résumé")]
    important_failures = [c for c in IMPORTANT_COLUMNS if c in non_null and (c in missing or c in replaced_by_dash or any(d.startswith(f"{c}:") for d in different))]
    passed = bool(sql_row) and not missing and not different and not replaced_by_dash and not invented and not important_failures
    lines = [
        "# Database Response Parity Report",
        "",
        f"Verdict: {'PASS' if passed else 'FAIL'}",
        f"Table: {table}",
        f"Filter: {column} = {value}",
        "",
        "## Colonnes SQL présentes",
        ", ".join(sql_present) or "aucune ligne SQL",
        "",
        "## Colonnes affichées",
        ", ".join(shown.keys()) or "aucune",
        "",
        "## Colonnes manquantes",
        "\n".join(f"- {c}" for c in missing) or "aucune",
        "",
        "## Valeurs différentes",
        "\n".join(f"- {d}" for d in different) or "aucune",
        "",
        "## Champs remplacés par '-'",
        "\n".join(f"- {c}" for c in replaced_by_dash) or "aucun",
        "",
        "## Champs inventés",
        "\n".join(f"- {c}" for c in invented) or "aucun",
        "",
        "## Réponse moteur",
        "```text",
        reply,
        "```",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--table", required=True)
    parser.add_argument("--column", required=True)
    parser.add_argument("--value", required=True)
    args = parser.parse_args()
    sql_row = direct_sql_row(args.table, args.column, args.value)
    message = f"Donner toutes les informations sur {args.column.lower()} {args.value}"
    result = route_test_core(message, role="Admin", chat_id="database-parity", execute_sql=True, disable_learned_intents=True)
    reply = str(result.get("reply") or "")
    report = make_report(args.table, args.column, args.value, sql_row, reply)
    out = BASE_DIR / "runtime/database_response_parity_report.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report, encoding="utf-8")
    print(report.splitlines()[2])
    print(f"Report: {out}")


if __name__ == "__main__":
    main()
