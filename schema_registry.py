import json
import os
import re
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple


BASE_DIR = Path(__file__).resolve().parents[1]
REGISTRY_FILE = BASE_DIR / "runtime" / "schema_registry.json"
SEMANTICS_FILE = BASE_DIR / "config" / "column_semantics.json"

BASE_ALLOWED_TABLES = {
    ("CWMS_MP", "dbo", "Palettes"),
    ("CWMS_MP", "dbo", "Label"),
    ("CWMS_MP", "dbo", "historique_trensfert"),
    ("CWMS_MP", "dbo", "historique_trensfert_archive_20260324_125244"),
    ("EDI_CWH_NOG", "dbo", "ASN_History"),
    ("UserManagementDB", "dbo", "Roles"),
}
DELFOR_TABLE = ("EDI_CWH_NOG", "dbo", "DelforGM")
ROLE_ALLOWED_COLUMNS = {"RoleId", "RoleName", "Description", "CreatedAt", "UpdatedAt"}
SENSITIVE_PATTERNS = re.compile(r"password|token|secret|api[_ ]?key|pwd|credential", re.I)


def normalize_key(value: str) -> str:
    text = (value or "").strip().lower()
    replacements = {
        "é": "e", "è": "e", "ê": "e", "ë": "e", "à": "a", "â": "a", "ä": "a",
        "î": "i", "ï": "i", "ô": "o", "ö": "o", "ù": "u", "û": "u", "ü": "u", "ç": "c",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def load_column_semantics(path: Path = SEMANTICS_FILE) -> Dict[str, List[str]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return {str(k): [str(x) for x in v] for k, v in data.items() if isinstance(v, list)}
    except Exception:
        return {}


def allowed_table_set(delfor_enabled: Optional[bool] = None) -> set[Tuple[str, str, str]]:
    enabled = os.getenv("DELFOR_ENABLED", "false").lower() in {"1", "true", "yes"} if delfor_enabled is None else delfor_enabled
    tables = set(BASE_ALLOWED_TABLES)
    if enabled:
        tables.add(DELFOR_TABLE)
    return tables


def is_sensitive_column(column: str) -> bool:
    return bool(SENSITIVE_PATTERNS.search(column or ""))


def _semantic_aliases_for(table: str, column: str, semantics: Dict[str, List[str]]) -> List[str]:
    aliases = {column, normalize_key(column), re.sub(r"(?<!^)([A-Z])", r" \1", column).strip()}
    ref = f"{table}.{column}"
    for alias, refs in semantics.items():
        if ref in refs or any(str(r).endswith("." + column) and str(r).split(".", 1)[0] == table for r in refs):
            aliases.add(alias)
            aliases.add(normalize_key(alias))
    return sorted(a for a in aliases if a)


def build_registry_from_rows(rows: Iterable[Dict[str, Any]], delfor_enabled: Optional[bool] = None) -> Dict[str, Any]:
    semantics = load_column_semantics()
    allowed = allowed_table_set(delfor_enabled)
    tables: List[Dict[str, Any]] = []
    table_map: Dict[Tuple[str, str, str], Dict[str, Any]] = {}
    for row in rows:
        database = str(row.get("TABLE_CATALOG") or row.get("table_catalog") or "")
        schema = str(row.get("TABLE_SCHEMA") or row.get("table_schema") or "dbo")
        table = str(row.get("TABLE_NAME") or row.get("table_name") or "")
        key = (database, schema, table)
        if key not in allowed:
            continue
        column = str(row.get("COLUMN_NAME") or row.get("column_name") or "")
        if not column:
            continue
        if table == "Roles" and column not in ROLE_ALLOWED_COLUMNS:
            continue
        sensitive = is_sensitive_column(column)
        entry = table_map.setdefault(key, {"database": database, "schema": schema, "table": table, "enabled": True, "columns": []})
        entry["columns"].append({
            "base": database,
            "schema": schema,
            "table": table,
            "column": column,
            "data_type": str(row.get("DATA_TYPE") or row.get("data_type") or ""),
            "character_maximum_length": row.get("CHARACTER_MAXIMUM_LENGTH"),
            "numeric_precision": row.get("NUMERIC_PRECISION"),
            "numeric_scale": row.get("NUMERIC_SCALE"),
            "datetime_precision": row.get("DATETIME_PRECISION"),
            "nullable": str(row.get("IS_NULLABLE") or "YES").upper() == "YES",
            "ordinal_position": int(row.get("ORDINAL_POSITION") or 0),
            "aliases": _semantic_aliases_for(table, column, semantics),
            "searchable": not sensitive,
            "selectable": not sensitive,
            "sensitive": sensitive,
            "enabled": not sensitive,
        })
    for entry in table_map.values():
        entry["columns"].sort(key=lambda c: int(c.get("ordinal_position") or 0))
        tables.append(entry)
    tables.sort(key=lambda t: (t["database"], t["table"]))
    return {"version": 1, "tables": tables, "table_count": len(tables), "column_count": sum(len(t["columns"]) for t in tables)}


def load_schema_registry(path: Path = REGISTRY_FILE) -> Dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {"version": 1, "tables": [], "table_count": 0, "column_count": 0}


def save_schema_registry(registry: Dict[str, Any], path: Path = REGISTRY_FILE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(registry, ensure_ascii=False, indent=2), encoding="utf-8")


def iter_enabled_tables(registry: Dict[str, Any]) -> Iterable[Dict[str, Any]]:
    for table in registry.get("tables", []):
        if table.get("enabled"):
            yield table


def find_table(registry: Dict[str, Any], table: str, database: str = "", schema: str = "dbo") -> Optional[Dict[str, Any]]:
    for item in iter_enabled_tables(registry):
        if item.get("table") == table and (not database or item.get("database") == database) and (not schema or item.get("schema") == schema):
            return item
    return None


def columns_for_table(table_info: Dict[str, Any], selectable: Optional[bool] = None, searchable: Optional[bool] = None) -> List[str]:
    result = []
    for col in table_info.get("columns", []):
        if not col.get("enabled"):
            continue
        if selectable is True and not col.get("selectable"):
            continue
        if searchable is True and not col.get("searchable"):
            continue
        result.append(str(col.get("column")))
    return result


def column_info(table_info: Dict[str, Any], column: str) -> Optional[Dict[str, Any]]:
    wanted = normalize_key(column)
    for col in table_info.get("columns", []):
        if wanted == normalize_key(str(col.get("column") or "")) and col.get("enabled"):
            return col
    for col in table_info.get("columns", []):
        names = {normalize_key(str(col.get("column") or "")), *(normalize_key(str(a)) for a in col.get("aliases", []))}
        if wanted in names and col.get("enabled"):
            return col
    return None


def resolve_column_in_table(table_info: Dict[str, Any], token: str, *, selectable: bool = False, searchable: bool = False) -> Optional[str]:
    info = column_info(table_info, token)
    if not info:
        return None
    if selectable and not info.get("selectable"):
        return None
    if searchable and not info.get("searchable"):
        return None
    return str(info.get("column"))


def resolve_table_from_requested_columns(requested_fields: List[str], filters: List[Dict[str, Any]], registry: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], List[Dict[str, Any]]]:
    needed_select = [c for c in requested_fields if c and c != "all"]
    needed_filter = [str(f.get("column") or "") for f in filters if f.get("column")]
    matches: List[Dict[str, Any]] = []
    resolved_plans: List[Dict[str, Any]] = []
    for table in iter_enabled_tables(registry):
        resolved_select = []
        resolved_filters = []
        ok = True
        for field in needed_select:
            col = resolve_column_in_table(table, field, selectable=True)
            if not col:
                ok = False
                break
            resolved_select.append(col)
        if not ok:
            continue
        for filt in filters:
            col = resolve_column_in_table(table, str(filt.get("column") or ""), searchable=True)
            if not col:
                ok = False
                break
            item = dict(filt)
            item["column"] = col
            resolved_filters.append(item)
        if ok:
            matches.append(table)
            resolved_plans.append({"select": resolved_select or requested_fields, "filters": resolved_filters})
    if len(matches) == 1:
        return matches[0], [resolved_plans[0]]
    if not matches:
        return None, []
    return None, [{"ambiguous_tables": matches, "resolved": resolved_plans}]


def query_information_schema(query_runner: Callable[[str], List[Dict[str, Any]]], databases: Iterable[str]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    sql = """
SELECT
    TABLE_CATALOG,
    TABLE_SCHEMA,
    TABLE_NAME,
    COLUMN_NAME,
    DATA_TYPE,
    CHARACTER_MAXIMUM_LENGTH,
    NUMERIC_PRECISION,
    NUMERIC_SCALE,
    DATETIME_PRECISION,
    IS_NULLABLE,
    ORDINAL_POSITION
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_SCHEMA = 'dbo'
ORDER BY TABLE_CATALOG, TABLE_NAME, ORDINAL_POSITION
"""
    for database in databases:
        db_sql = sql.replace("FROM INFORMATION_SCHEMA.COLUMNS", f"FROM [{database}].INFORMATION_SCHEMA.COLUMNS")
        rows.extend(query_runner(db_sql))
    return rows
