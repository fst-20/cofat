from datetime import datetime, timedelta
import re
from typing import Any, Dict, List, Tuple

from .schema_registry import column_info, find_table


ALLOWED_OPERATORS = {
    "equals", "equals_normalized", "not_equals", "contains", "starts_with", "ends_with", "greater_than", "greater_or_equal",
    "less_than", "less_or_equal", "between", "is_null", "is_not_null", "is_empty", "is_not_empty",
    "less_than_column", "date_exact", "date_day", "date_month", "date_year", "datetime_exact",
    "datetime_second", "datetime_minute", "datetime_range",
}
NUMERIC_TYPES = {"int", "bigint", "smallint", "tinyint", "decimal", "numeric", "float", "real", "money", "smallmoney"}
DATE_TYPES = {"date", "datetime", "datetime2", "smalldatetime", "datetimeoffset", "time"}


def quote_name(name: str) -> str:
    if not re.match(r"^[A-Za-z0-9_]+$", name or ""):
        raise ValueError(f"Invalid SQL identifier: {name}")
    return f"[{name}]"


def table_sql_name(table_info: Dict[str, Any], include_database: bool = True) -> str:
    parts = [str(table_info.get("schema") or "dbo"), str(table_info.get("table") or "")]
    if include_database and table_info.get("database"):
        parts.insert(0, str(table_info.get("database")))
    return ".".join(quote_name(p) for p in parts)


def assert_select_only(sql: str) -> None:
    compact = re.sub(r"\s+", " ", sql or "").strip()
    if not compact.upper().startswith("SELECT"):
        raise ValueError("Only SELECT is allowed")
    if re.search(r"\b(INSERT|UPDATE|DELETE|MERGE|CREATE|ALTER|DROP|TRUNCATE|EXEC|EXECUTE|GRANT|REVOKE)\b", compact, re.I):
        raise ValueError("Unsafe SQL rejected")


def data_type_family(data_type: str) -> str:
    value = (data_type or "").lower()
    if value in NUMERIC_TYPES:
        return "number"
    if value in DATE_TYPES:
        return "date"
    return "text"


def parse_datetime_value(value: str) -> datetime:
    text = str(value or "").strip()
    base = text[:26]
    for fmt in ["%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"]:
        try:
            return datetime.strptime(base, fmt)
        except ValueError:
            continue
    raise ValueError(f"Invalid datetime value: {value}")


def datetime_range_for(operator: str, value: str) -> Tuple[str, str]:
    if operator == "date_year" and re.match(r"^\d{4}$", str(value or "")):
        year = int(str(value))
        return f"{year:04d}-01-01 00:00:00", f"{year + 1:04d}-01-01 00:00:00"
    start = parse_datetime_value(value)
    if operator == "datetime_second":
        end = start + timedelta(seconds=1)
    elif operator == "datetime_minute":
        end = start + timedelta(minutes=1)
    elif operator in {"date_exact", "date_day"}:
        start = datetime(start.year, start.month, start.day)
        end = start + timedelta(days=1)
    elif operator == "date_month":
        start = datetime(start.year, start.month, 1)
        end = datetime(start.year + (1 if start.month == 12 else 0), 1 if start.month == 12 else start.month + 1, 1)
    elif operator == "date_year":
        start = datetime(start.year, 1, 1)
        end = datetime(start.year + 1, 1, 1)
    else:
        raise ValueError(f"Operator is not a range operator: {operator}")
    return start.strftime("%Y-%m-%d %H:%M:%S"), end.strftime("%Y-%m-%d %H:%M:%S")


def validate_requested_columns(table_info: Dict[str, Any], requested: List[str]) -> List[str]:
    if requested == ["all"]:
        return [str(c.get("column")) for c in table_info.get("columns", []) if c.get("enabled") and c.get("selectable")]
    selected = []
    for name in requested:
        info = column_info(table_info, name)
        if not info or not info.get("selectable"):
            raise ValueError(f"Column not selectable: {name}")
        selected.append(str(info.get("column")))
    if not selected:
        raise ValueError("At least one selected column is required")
    return list(dict.fromkeys(selected))


def build_filter_sql(table_info: Dict[str, Any], filter_item: Dict[str, Any]) -> Tuple[str, List[Any]]:
    column = str(filter_item.get("column") or "")
    op = str(filter_item.get("operator") or "equals")
    if op not in ALLOWED_OPERATORS:
        raise ValueError(f"Operator not allowed: {op}")
    info = column_info(table_info, column)
    if not info or not info.get("searchable"):
        raise ValueError(f"Column not searchable: {column}")
    qcol = quote_name(str(info.get("column")))
    family = data_type_family(str(info.get("data_type") or ""))
    value = filter_item.get("value")
    if op in {"equals", "equals_normalized"}:
        if family == "text":
            return f"LTRIM(RTRIM(CAST({qcol} AS NVARCHAR(4000)))) = ?", [value]
        return f"{qcol} = ?", [value]
    if op == "not_equals":
        return f"{qcol} <> ?", [value]
    if op == "contains":
        return f"CAST({qcol} AS NVARCHAR(MAX)) LIKE ?", [f"%{value}%"]
    if op == "starts_with":
        return f"CAST({qcol} AS NVARCHAR(4000)) LIKE ?", [f"{value}%"]
    if op == "ends_with":
        return f"CAST({qcol} AS NVARCHAR(4000)) LIKE ?", [f"%{value}"]
    if op in {"greater_than", "greater_or_equal", "less_than", "less_or_equal"}:
        symbols = {"greater_than": ">", "greater_or_equal": ">=", "less_than": "<", "less_or_equal": "<="}
        return f"{qcol} {symbols[op]} ?", [value]
    if op == "between":
        values = value if isinstance(value, list) else []
        if len(values) != 2:
            raise ValueError("between expects two values")
        return f"{qcol} >= ? AND {qcol} <= ?", [values[0], values[1]]
    if op == "is_null":
        return f"{qcol} IS NULL", []
    if op == "is_not_null":
        return f"{qcol} IS NOT NULL", []
    if op == "is_empty":
        return f"({qcol} IS NULL OR LTRIM(RTRIM(CAST({qcol} AS NVARCHAR(4000)))) = '')", []
    if op == "is_not_empty":
        return f"({qcol} IS NOT NULL AND LTRIM(RTRIM(CAST({qcol} AS NVARCHAR(4000)))) <> '')", []
    if op == "less_than_column":
        other = str(filter_item.get("other_column") or "")
        other_info = column_info(table_info, other)
        if not other_info or not other_info.get("searchable"):
            raise ValueError(f"Comparison column not allowed: {other}")
        return f"{qcol} < {quote_name(str(other_info.get('column')))}", []
    if op == "datetime_exact":
        return f"{qcol} = CONVERT(datetime2(7), ?)", [value]
    if op in {"date_exact", "date_day", "date_month", "date_year", "datetime_second", "datetime_minute"}:
        start, end = datetime_range_for(op, str(value))
        return f"{qcol} >= CONVERT(datetime2(7), ?) AND {qcol} < CONVERT(datetime2(7), ?)", [start, end]
    if op == "datetime_range":
        values = value if isinstance(value, list) else []
        if len(values) != 2:
            raise ValueError("datetime_range expects two values")
        return f"{qcol} >= CONVERT(datetime2(7), ?) AND {qcol} < CONVERT(datetime2(7), ?)", [values[0], values[1]]
    raise ValueError(f"Unhandled operator: {op}")


def build_aggregation(plan: Dict[str, Any], table_info: Dict[str, Any]) -> Tuple[List[str], bool]:
    aggregations = plan.get("aggregations") or []
    if not aggregations:
        return [], False
    pieces = []
    for agg in aggregations:
        func = str(agg.get("function") or "").upper()
        if func == "COUNT":
            pieces.append("COUNT(1) AS [count]")
            continue
        if func == "SUM":
            info = column_info(table_info, str(agg.get("column") or ""))
            if not info or not info.get("selectable"):
                raise ValueError("SUM column not selectable")
            qcol = quote_name(str(info.get("column")))
            pieces.append(f"SUM(CASE WHEN ISNUMERIC(CAST({qcol} AS NVARCHAR(100))) = 1 THEN CONVERT(decimal(18,3), {qcol}) END) AS [sum_{info.get('column')}]")
            continue
        raise ValueError(f"Aggregation not allowed: {func}")
    return pieces, True


def build_safe_select(plan: Dict[str, Any], schema_registry: Dict[str, Any]) -> Dict[str, Any]:
    table_name = str(plan.get("table") or "")
    database = str(plan.get("database") or "")
    schema = str(plan.get("schema") or "dbo")
    table_info = find_table(schema_registry, table_name, database=database, schema=schema)
    if not table_info:
        raise ValueError("Table not allowed")
    limit = max(1, min(int(plan.get("limit") or 5), 100))
    offset = max(0, int(plan.get("offset") or 0))
    agg_select, has_agg = build_aggregation(plan, table_info)
    selected = [] if has_agg else validate_requested_columns(table_info, plan.get("select") or [])
    select_sql = ", ".join(agg_select or [quote_name(c) for c in selected])
    distinct = bool(plan.get("distinct")) and not has_agg
    filters = plan.get("filters") if isinstance(plan.get("filters"), list) else []
    where_parts: List[str] = []
    params: List[Any] = []
    for item in filters:
        where_sql, where_params = build_filter_sql(table_info, item)
        where_parts.append(where_sql)
        params.extend(where_params)
    where = " WHERE " + " AND ".join(where_parts) if where_parts else ""
    order_by = plan.get("order_by") if isinstance(plan.get("order_by"), list) else []
    order_parts = []
    for item in order_by:
        info = column_info(table_info, str(item.get("column") or ""))
        if not info or not info.get("selectable"):
            raise ValueError("ORDER BY column not allowed")
        direction = "DESC" if str(item.get("direction") or "ASC").upper() == "DESC" else "ASC"
        order_parts.append(f"{quote_name(str(info.get('column')))} {direction}")
    if not order_parts and selected:
        order_parts = [quote_name(selected[0])]
    order = " ORDER BY " + ", ".join(order_parts) if order_parts else ""
    top = f"TOP ({limit}) " if offset == 0 else ""
    distinct_sql = "DISTINCT " if distinct else ""
    sql = f"SELECT {distinct_sql}{top}{select_sql} FROM {table_sql_name(table_info)}{where}{order}"
    if offset:
        sql += f" OFFSET {offset} ROWS FETCH NEXT {limit} ROWS ONLY"
    assert_select_only(sql)
    return {
        "sql": sql,
        "params": params,
        "table": table_info,
        "selected_columns": selected,
        "parameterized": bool(params) or not filters,
    }
