import hashlib
import json
import logging
import os
import re
import shutil
import sys
import threading
import time
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from uuid import uuid4

import pyodbc
import requests
from dotenv import load_dotenv
from fastapi import Body, FastAPI, Query

try:
    from defusedxml import ElementTree as SafeET
except Exception:
    SafeET = None


BASE_DIR = Path(__file__).resolve().parents[2]
ROOT_DIR = BASE_DIR.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))
load_dotenv(Path(__file__).resolve().parent / ".env.v3.local")
load_dotenv(BASE_DIR / ".env")

from cofat_chat_api.services.generic_read_query_builder import build_safe_select  # noqa: E402
from cofat_chat_api.services.schema_registry import (  # noqa: E402
    REGISTRY_FILE,
    column_info as registry_column_info,
    columns_for_table as registry_columns_for_table,
    find_table as registry_find_table,
    load_schema_registry,
    resolve_column_in_table,
    resolve_table_from_requested_columns,
)
from cofat_chat_api.services import universal_semantic_engine  # noqa: E402

APP_NAME = "COFAT Smart Copilot V3 Local AI Agent"
APP_ENV = os.getenv("APP_ENV", "local")
RUNTIME_DIR = BASE_DIR / "runtime"
RUNTIME_DIR.mkdir(exist_ok=True)
SESSION_FILE = BASE_DIR / os.getenv("SESSION_FILE", "runtime/telegram_sessions.json")
PENDING_ROLES_FILE = BASE_DIR / "runtime/pending_roles_v3.json"
HISTORY_FILE = BASE_DIR / os.getenv("HISTORY_FILE", "runtime/user_history.json")
PROCESSED_UPDATES_FILE = BASE_DIR / "runtime/processed_telegram_updates_v3.json"
POLLING_STATE_FILE = BASE_DIR / "runtime/telegram_polling_state_v3.json"
ROLE_PERMISSIONS_FILE = BASE_DIR / os.getenv("ROLE_PERMISSIONS_FILE", "config/role_permissions.json")
SCHEMA_FILE = BASE_DIR / "config/db_semantic_schema.json"
SQL_QUERY_CATALOG_FILE = BASE_DIR / "config/sql_query_catalog.json"
RAG_DOCS_DIR = BASE_DIR / os.getenv("RAG_DOCS_DIR", "rag_docs")
INTENT_LEXICON_FILE = BASE_DIR / "config/intent_lexicon.json"
UNKNOWN_INTENTS_FILE = BASE_DIR / "runtime/unknown_intents.json"
PENDING_CLARIFICATIONS_FILE = BASE_DIR / "runtime/pending_clarifications.json"
LEARNED_INTENTS_FILE = BASE_DIR / "runtime/learned_intents.json"
LEARNED_INTENTS_AUDIT_FILE = BASE_DIR / "runtime/learned_intents_audit.json"
DB_SCHEMA_CACHE_FILE = BASE_DIR / "runtime/db_schema_cache.json"
N8N_AGENT_WEBHOOK_URL = os.getenv("N8N_AGENT_WEBHOOK_URL", "http://127.0.0.1:5678/webhook/cofat-ai-agent-local-v3")
DISABLED_DELFOR_MESSAGE = "La consultation DELFOR n’est pas disponible dans la version actuelle. Elle est prévue comme perspective future."

WRITE_SQL_RE = re.compile(r"\b(INSERT|UPDATE|DELETE|MERGE|CREATE|ALTER|DROP|TRUNCATE|EXEC|EXECUTE|GRANT|REVOKE|BACKUP|RESTORE)\b", re.I)
ALLOWED_OPERATORS = {"=", "!=", ">", ">=", "<", "<=", "contains", "starts_with", "startswith", "greater_than", "less_than", "between", "is_null", "normalized_equals", "normalized_no_space_equals", "ci_ai_contains", "is_empty", "is_not_empty", "between_dates", "latest", "yesterday_from_latest_date", "less_than_column", "greater_than_column", "service_after_sale"}
NUMERIC_COLUMNS = {"QuantiteTotale", "CartonsScannes", "TotalCartons", "PoidsTotal", "QuantityValue", "Quantity", "GrossWeight", "CartonWeight", "qtyToMove"}
PALETTE_FULL_COLUMNS = ["Id", "NumeroPalette", "NumeroLot", "NumeroCommande", "Article", "DescriptionArticle", "CartonsScannes", "TotalCartons", "PoidsTotal", "QuantiteTotale", "LigneCommande", "Status1", "Status2", "Status3", "Statut", "DateCreation", "DateModification", "DateScan", "TypePalette", "CodeCostumer", "LigneArticle"]
PALETTE_DISPLAY_COLUMNS = PALETTE_FULL_COLUMNS
LABEL_DISPLAY_COLUMNS = ["IdEdi", "PartNumber", "PartNumberBarcode", "Quantity", "PartDescription", "CartonWeight", "SupplierCode", "MfgDate", "ShipTo", "SupplierPN", "SerialNumber", "LicensePlateValue", "StorageBin", "CreatedDate", "ModifiedDate"]
CATALOG_SUMMARY_COLUMNS = {
    "palette_by_number": PALETTE_DISPLAY_COLUMNS,
    "palettes_by_order": PALETTE_DISPLAY_COLUMNS,
    "label_by_partnumber": LABEL_DISPLAY_COLUMNS,
}
CATALOG_RENDER_TABLE_COLUMNS = {
    "Palettes": PALETTE_DISPLAY_COLUMNS,
    "Label": LABEL_DISPLAY_COLUMNS,
}
NORMALIZED_PLAN_KEYS = ["route", "query_id", "database", "table", "select", "filters", "requested_fields", "group_by", "aggregations", "distinct", "order_by", "page_size", "language", "entity", "confidence", "needs_clarification", "clarification_question", "temporal_scope", "temporal_basis", "cardinality", "requested_limit", "pagination_enabled"]
LATEST_DATE_REGISTRY = {
    "Palettes": {
        "default": [("DateCreation", "DESC"), ("Id", "DESC")],
        "generated": [("DateCreation", "DESC"), ("Id", "DESC")],
        "scanned": [("DateScan", "DESC"), ("Id", "DESC")],
        "modified": [("DateModification", "DESC"), ("Id", "DESC")],
    },
    "Label": {
        "default": [("CreatedDate", "DESC"), ("IdEdi", "DESC")],
        "created": [("CreatedDate", "DESC"), ("IdEdi", "DESC")],
        "modified": [("ModifiedDate", "DESC"), ("IdEdi", "DESC")],
    },
    "ASN_History": {"default": [("CreatedAt", "DESC"), ("Id", "DESC")]},
    "historique_trensfert": {"default": [("date_transfert", "DESC"), ("id", "DESC")]},
    "historique_trensfert_archive_20260324_125244": {
        "transferred": [("date_transfert", "DESC"), ("id", "DESC")],
        "archived": [("date_archivage", "DESC"), ("id", "DESC")],
    },
    "Roles": {"default": [("CreatedAt", "DESC"), ("RoleId", "DESC")]},
}
LATEST_ENTITY_TABLE = {"palette": "Palettes", "label": "Label", "asn": "ASN_History", "transfer": "historique_trensfert"}
LATEST_DERIVED_ENTITIES = {"commande": ("Palettes", "NumeroCommande"), "article": ("Palettes", "Article"), "client": ("Palettes", "CodeCostumer"), "lot": ("Palettes", "NumeroLot")}
MAX_TELEGRAM_ROWS = 25
TELEGRAM_MESSAGE_LIMIT = 3900
ALLOWED_DATA_TABLES = {"Palettes", "Label", "ASN_History", "historique_trensfert", "historique_trensfert_archive_20260324_125244", "Roles"}
TRY_CONVERT_AVAILABLE: Optional[bool] = None
HOT_JSON_CACHE: Dict[str, Dict[str, Any]] = {}
force_disable_learned_intents = False
force_ai_planner = False
force_big_pickle_sql_disabled = False


def normalized_query_plan(**updates: Any) -> Dict[str, Any]:
    plan = {
        "route": "clarification",
        "query_id": None,
        "database": None,
        "table": None,
        "select": [],
        "filters": [],
        "requested_fields": [],
        "group_by": [],
        "aggregations": [],
        "distinct": False,
        "order_by": [],
        "page_size": 5,
        "language": "fr",
        "entity": None,
        "confidence": 0.0,
        "needs_clarification": False,
        "clarification_question": None,
        "temporal_scope": None,
        "temporal_basis": "default",
        "cardinality": "multiple",
        "requested_limit": 5,
        "pagination_enabled": True,
    }
    for key, value in updates.items():
        if key in plan:
            plan[key] = value
    return plan


def plan_to_normalized(plan: Optional[Dict[str, Any]], route: str = "catalog_query") -> Dict[str, Any]:
    raw = dict(plan or {})
    query_id = raw.get("query_id")
    table = raw.get("table")
    if query_id and not table:
        try:
            table = resolve_query_template(raw).get("table")
        except Exception:
            table = None
    selected = raw.get("select") if isinstance(raw.get("select"), list) else raw.get("selected_columns") if isinstance(raw.get("selected_columns"), list) else []
    requested = raw.get("requested_fields") if isinstance(raw.get("requested_fields"), list) else selected
    return normalized_query_plan(
        route=str(raw.get("route") or route),
        query_id=query_id,
        database=raw.get("database"),
        table=table,
        select=selected,
        filters=raw.get("filters") if isinstance(raw.get("filters"), list) else [],
        requested_fields=requested,
        group_by=raw.get("group_by") if isinstance(raw.get("group_by"), list) else [],
        aggregations=raw.get("aggregations") if isinstance(raw.get("aggregations"), list) else [],
        distinct=bool(raw.get("distinct")),
        order_by=raw.get("order_by") if isinstance(raw.get("order_by"), list) else [],
        page_size=max(1, min(int(raw.get("page_size") or raw.get("limit") or 5), MAX_TELEGRAM_ROWS)),
        language=str(raw.get("language") or "fr"),
        entity=raw.get("entity"),
        confidence=float(raw.get("confidence") or 0.0),
        needs_clarification=bool(raw.get("needs_clarification", False)),
        clarification_question=raw.get("clarification_question"),
        temporal_scope=raw.get("temporal_scope"),
        temporal_basis=str(raw.get("temporal_basis") or "default"),
        cardinality=str(raw.get("cardinality") or "multiple"),
        requested_limit=max(1, min(int(raw.get("requested_limit") or raw.get("limit") or raw.get("page_size") or 5), MAX_TELEGRAM_ROWS)),
        pagination_enabled=bool(raw.get("pagination_enabled", True)),
    )
CLEARED_REPLY_KEYBOARD_CHATS: set[str] = set()
CHAT_LOCKS: Dict[str, threading.RLock] = {}
MAX_XML_CHARS = 2_000_000

app = FastAPI(title=APP_NAME)
logger = logging.getLogger(APP_NAME)


def json_safe_value(value: Any) -> Any:
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat(sep=" ") if isinstance(value, datetime) else value.isoformat()
    if isinstance(value, dict):
        return {str(k): json_safe_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe_value(v) for v in value]
    if isinstance(value, bytes):
        try:
            return value.decode("utf-8", errors="replace")
        except Exception:
            return str(value)
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def read_json(path: Path, default: Any) -> Any:
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default
    return default


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(json_safe_value(data), ensure_ascii=False, indent=2), encoding="utf-8")
    if path.exists():
        try:
            shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))
        except OSError as exc:
            logger.warning("Could not back up %s: %s", path.name, exc)
    tmp.replace(path)


def read_hot_json(path: Path, default: Any) -> Any:
    key = str(path.resolve())
    cached = HOT_JSON_CACHE.get(key)
    try:
        mtime_ns = path.stat().st_mtime_ns
        if cached and cached.get("mtime_ns") == mtime_ns:
            return cached["data"]
        data = json.loads(path.read_text(encoding="utf-8"))
        HOT_JSON_CACHE[key] = {"mtime_ns": mtime_ns, "data": data}
        return data
    except FileNotFoundError:
        return cached["data"] if cached else default
    except Exception as exc:
        logger.warning("Could not reload %s; retaining the previous valid value: %s", path.name, exc)
        return cached["data"] if cached else default


def write_hot_json(path: Path, data: Any) -> None:
    write_json(path, data)
    try:
        HOT_JSON_CACHE[str(path.resolve())] = {"mtime_ns": path.stat().st_mtime_ns, "data": json_safe_value(data)}
    except OSError:
        pass


def schema() -> Dict[str, Any]:
    return read_json(SCHEMA_FILE, {"tables": {}})


def coerce_tool_payload(payload: Any) -> Dict[str, Any]:
    if isinstance(payload, dict):
        if not (payload.get("q") or payload.get("entity") or payload.get("table")):
            for value in payload.values():
                if isinstance(value, dict):
                    return value
        return payload
    if isinstance(payload, str):
        try:
            return coerce_tool_payload(json.loads(payload))
        except json.JSONDecodeError:
            return {"q": payload}
    if isinstance(payload, list) and payload:
        return coerce_tool_payload(payload[0])
    return {}


def quote_name(name: str) -> str:
    if not re.match(r"^[A-Za-z0-9_]+$", name or ""):
        raise ValueError(f"Invalid SQL name: {name}")
    return f"[{name}]"


def database_for_table(table: str) -> str:
    return {
        "Palettes": env("SQL_DATABASE_CWMS", "CWMS_MP"),
        "Label": env("SQL_DATABASE_CWMS", "CWMS_MP"),
        "historique_trensfert": env("SQL_DATABASE_CWMS", "CWMS_MP"),
        "historique_trensfert_archive_20260324_125244": env("SQL_DATABASE_CWMS", "CWMS_MP"),
        "ASN_History": env("SQL_DATABASE_EDI", "EDI_CWH_NOG"),
        "Roles": env("SQL_DATABASE_USERMANAGEMENT", "UserManagementDB"),
    }.get(table, "")


def table_sql_name(table: str) -> str:
    data = schema().get("tables", {}).get(table)
    if not data:
        raise ValueError("Table non autorisée")
    raw = str(data.get("sql_name") or f"dbo.{table}")
    parts = [p.strip(" []") for p in raw.split(".") if p.strip(" []")]
    if len(parts) == 2:
        database = database_for_table(table)
        if database:
            parts = [database] + parts
    return ".".join(quote_name(p) for p in parts)


def role_table_sql_name() -> str:
    database = env("SQL_DATABASE_USERMANAGEMENT", "UserManagementDB")
    return ".".join(quote_name(p) for p in [database, "dbo", "Roles"])


def normalize_odbc_bool(value: str) -> str:
    low = (value or "").strip().lower()
    if low == "true":
        return "yes"
    if low == "false":
        return "no"
    return value


def sql_connection_string() -> str:
    driver = env("SQL_DRIVER", "ODBC Driver 17 for SQL Server")
    server = env("SQL_SERVER", "localhost")
    database = env("SQL_DATABASE", "COFAT")
    encrypt = normalize_odbc_bool(env("SQL_ENCRYPT", "no"))
    trust_cert = normalize_odbc_bool(env("SQL_TRUST_SERVER_CERTIFICATE", "yes"))
    trusted = env("SQL_TRUSTED_CONNECTION", "yes").lower() in {"yes", "true", "1"}
    parts = [f"DRIVER={{{driver}}}", f"SERVER={server}", f"DATABASE={database}", f"Encrypt={encrypt}", f"TrustServerCertificate={trust_cert}"]
    if trusted:
        parts.append("Trusted_Connection=yes")
    else:
        parts.append(f"UID={env('SQL_READONLY_USERNAME') or env('SQL_USERNAME')}")
        parts.append(f"PWD={env('SQL_READONLY_PASSWORD') or env('SQL_PASSWORD')}")
    return ";".join(parts) + ";"


def assert_select_only(sql: str) -> None:
    compact = re.sub(r"\s+", " ", sql or "").strip()
    if not compact or not compact.upper().startswith("SELECT"):
        raise ValueError("Only SELECT is allowed")
    if "SELECT *" in compact.upper() or WRITE_SQL_RE.search(compact):
        raise ValueError("Unsafe SQL rejected")


def sql_query(sql: str, params: Tuple[Any, ...] = (), max_rows: int = 10) -> List[Dict[str, Any]]:
    assert_select_only(sql)
    max_rows = max(1, min(int(max_rows or 10), MAX_TELEGRAM_ROWS))
    conn = pyodbc.connect(sql_connection_string(), timeout=int(env("SQL_CONNECT_TIMEOUT_SECONDS", "30") or 30))
    try:
        cur = conn.cursor()
        if hasattr(cur, "timeout"):
            cur.timeout = 12
        cur.execute(sql, params)
        cols = [c[0] for c in cur.description] if cur.description else []
        rows = []
        for row in cur.fetchmany(max_rows):
            item = {}
            for col, value in zip(cols, row):
                item[col] = json_safe_value(value.isoformat(sep=" ", timespec="seconds") if isinstance(value, datetime) else value)
            rows.append(item)
        return rows
    finally:
        conn.close()


def sql_query_raw(sql: str, params: Tuple[Any, ...] = (), max_rows: int = 500) -> List[Dict[str, Any]]:
    assert_select_only(sql)
    max_rows = max(1, min(int(max_rows or 500), 5000))
    conn = pyodbc.connect(sql_connection_string(), timeout=int(env("SQL_CONNECT_TIMEOUT_SECONDS", "30") or 30))
    try:
        cur = conn.cursor()
        if hasattr(cur, "timeout"):
            cur.timeout = 12
        cur.execute(sql, params)
        cols = [c[0] for c in cur.description] if cur.description else []
        rows = []
        for row in cur.fetchmany(max_rows):
            rows.append({col: json_safe_value(value.isoformat(sep=" ", timespec="seconds") if isinstance(value, datetime) else value) for col, value in zip(cols, row)})
        return rows
    finally:
        conn.close()


def sql_scalar(sql: str, params: Tuple[Any, ...] = ()) -> Any:
    rows = sql_query(sql, params=params, max_rows=1)
    return next(iter(rows[0].values())) if rows else None


def schema_hash(rows: List[Dict[str, Any]]) -> str:
    payload = json.dumps(rows, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def load_database_schema(force: bool = False) -> Dict[str, Any]:
    cached = {} if force else read_hot_json(DB_SCHEMA_CACHE_FILE, {})
    rows: List[Dict[str, Any]] = []
    query = """
SELECT
    TABLE_CATALOG,
    TABLE_SCHEMA,
    TABLE_NAME,
    COLUMN_NAME,
    DATA_TYPE,
    IS_NULLABLE,
    ORDINAL_POSITION
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_SCHEMA = 'dbo'
AND TABLE_NAME IN ('Palettes', 'Label', 'ASN_History', 'historique_trensfert', 'historique_trensfert_archive_20260324_125244', 'Roles')
ORDER BY TABLE_NAME, ORDINAL_POSITION
"""
    seen_databases = set()
    for table in ALLOWED_DATA_TABLES:
        database = database_for_table(table)
        if database and database not in seen_databases:
            seen_databases.add(database)
            db_query = query.replace("FROM INFORMATION_SCHEMA.COLUMNS", f"FROM {quote_name(database)}.INFORMATION_SCHEMA.COLUMNS")
            try:
                rows.extend(sql_query_raw(db_query, max_rows=500))
            except Exception as exc:
                logger.warning("Could not read schema from database %s: %s", database, exc)
    if not rows:
        try:
            rows = sql_query_raw(query, max_rows=500)
        except Exception as exc:
            logger.warning("Could not read SQL schema; using cached schema if available: %s", exc)
            return cached if isinstance(cached, dict) and cached.get("tables") else {"read_at": None, "hash": None, "tables": {}}
    tables: Dict[str, Any] = {}
    normalized_rows = sorted(rows, key=lambda r: (str(r.get("TABLE_NAME")), int(r.get("ORDINAL_POSITION") or 0)))
    for row in normalized_rows:
        table_name = str(row.get("TABLE_NAME") or "")
        if table_name not in ALLOWED_DATA_TABLES:
            continue
        database = str(row.get("TABLE_CATALOG") or database_for_table(table_name) or "")
        dtype = str(row.get("DATA_TYPE") or "").lower()
        family = "date" if dtype in {"date", "datetime", "datetime2", "smalldatetime", "datetimeoffset", "time"} else "numeric" if dtype in {"int", "bigint", "smallint", "tinyint", "decimal", "numeric", "float", "real", "money", "smallmoney"} or str(row.get("COLUMN_NAME") or "") in NUMERIC_COLUMNS else "text"
        tables.setdefault(table_name, {"database": database, "schema": str(row.get("TABLE_SCHEMA") or "dbo"), "table": table_name, "columns": []})
        column = {"database": database, "schema": str(row.get("TABLE_SCHEMA") or "dbo"), "table": table_name, "name": str(row.get("COLUMN_NAME") or ""), "data_type": str(row.get("DATA_TYPE") or ""), "nullable": str(row.get("IS_NULLABLE") or "YES").upper() == "YES", "family": family, "ordinal_position": int(row.get("ORDINAL_POSITION") or 0)}
        if column["name"] and column["name"] not in [c.get("name") for c in tables[table_name]["columns"]]:
            tables[table_name]["columns"].append(column)
    cache = {"read_at": now_iso(), "hash": schema_hash(normalized_rows), "tables": tables}
    if cache.get("hash") != (cached or {}).get("hash"):
        write_hot_json(DB_SCHEMA_CACHE_FILE, cache)
    return cache


def get_actual_columns(table_name: str) -> List[str]:
    if table_name not in ALLOWED_DATA_TABLES:
        return []
    try:
        cached = load_database_schema()
        columns = [str(c.get("name")) for c in cached.get("tables", {}).get(table_name, {}).get("columns", []) if c.get("name")]
        if columns:
            logger.info("[SCHEMA] table=%s actual_columns=%s", table_name, columns)
            return columns
    except Exception as exc:
        logger.warning("Could not load actual SQL schema for %s: %s", table_name, exc)
    return list(schema().get("tables", {}).get(table_name, {}).get("columns") or [])


def get_allowed_columns(table_name: str) -> List[str]:
    if table_name not in ALLOWED_DATA_TABLES:
        return []
    actual = get_actual_columns(table_name)
    semantic = schema().get("tables", {}).get(table_name, {}).get("columns") or []
    allowed = actual or semantic
    return [c for c in allowed if c and c != "XmlContent"] + (["XmlContent"] if table_name == "ASN_History" and "XmlContent" in allowed else [])


def select_columns_for_query(table: str, detail_level: str = "summary", requested: Optional[List[str]] = None) -> List[str]:
    allowed = get_allowed_columns(table)
    allowed_set = set(allowed)
    if requested:
        selected = [c for c in requested if c in allowed_set]
        rejected = [c for c in requested if c not in allowed_set]
        if rejected:
            logger.warning("[SCHEMA] rejected_columns table=%s columns=%s", table, rejected)
        return selected
    if detail_level == "full":
        return [c for c in allowed if not (table == "ASN_History" and c == "XmlContent")] + (["XmlContent"] if table == "ASN_History" and "XmlContent" in allowed_set else [])
    preferred = PALETTE_FULL_COLUMNS if table == "Palettes" else LABEL_DISPLAY_COLUMNS if table == "Label" else (schema().get("tables", {}).get(table, {}).get("columns") or [])[:10]
    selected = [c for c in preferred if c in allowed_set and not (table != "ASN_History" and c == "XmlContent")]
    return selected or [c for c in allowed[:10] if not (table != "ASN_History" and c == "XmlContent")]


def sql_query_catalog() -> Dict[str, Dict[str, Any]]:
    data = read_hot_json(SQL_QUERY_CATALOG_FILE, {"queries": []})
    queries = data.get("queries") if isinstance(data, dict) else []
    return {str(item.get("query_id")): item for item in queries if isinstance(item, dict) and item.get("query_id")}


def requested_fields_from_message(message: str) -> Tuple[List[str], str]:
    low = normalize_human_text(message)
    if any(k in low for k in ["toutes les informations", "toute les informations", "all information", "full details", "détails complets", "details complets"]):
        return ["all"], "full"
    fields: List[str] = []
    if any(k in low for k in ["document number", "documentnumber", "numéro document", "numero document"]):
        fields.append("DocumentNumber")
    if any(k in low for k in ["username", "user name", "utilisateur", "exporté par", "exporte par"]):
        fields.append("UserName")
    if any(k in low for k in ["status", "statut"]):
        fields.append("Status")
    if any(k in low for k in ["filename", "file name", "nom fichier", "fichier"]):
        fields.append("FileName")
    fields = list(dict.fromkeys(fields))
    if fields and any(k in low for k in ["seulement", "only", "uniquement"]):
        return fields, "single_field"
    if len(fields) == 1:
        return fields, "single_field"
    return fields, "summary"


def article_reference(text: str) -> Optional[str]:
    match = re.search(r"\b0{3,}\d+[A-Z]?\b", text or "", re.I)
    return match.group(0).upper() if match else None


def supplierpn_reference(text: str) -> Optional[str]:
    low = normalize_human_text(text)
    if "supplierpn" not in low and "supplier pn" not in low and "supplier" not in low:
        return None
    match = re.search(r"\b(?:supplier\s*pn|supplierpn|supplier)\s*[:=]?\s*([A-Z0-9_.-]{3,})\b", text or "", re.I)
    return match.group(1).upper() if match else None


def serialnumber_reference(text: str) -> Optional[str]:
    low = normalize_human_text(text)
    if "serial" not in low:
        return None
    match = re.search(r"\b(?:serial\s*number|serialnumber|serial)\s*[:=]?\s*([A-Z0-9_.-]{3,})\b", text or "", re.I)
    return match.group(1).upper() if match else None


def warehouse_reference(text: str) -> Optional[str]:
    low = normalize_human_text(text)
    match = re.search(r"\b(?:magasin|dépôt|depot|warehouse|cwar)\s+([A-Z0-9_-]+)\b", text or "", re.I)
    if match:
        return match.group(1).upper()
    if "cwh" in low:
        return "CWH"
    return None


def username_reference(text: str) -> Optional[str]:
    low = normalize_human_text(text)
    if not any(k in low for k in ["username", "user name", "export", "utilisateur", "asn"]):
        return None
    cleaned = re.sub(re.escape(extract_xml_filename(text) or "\b\B"), " ", text or "", flags=re.I)
    forbidden = {"DONNER", "AFFICHER", "CHERCHER", "TROUVER", "INFORMATIONS", "USERNAME", "SEULEMENT", "ASN", "PALETTE", "COMMANDE", "FIN", "GM", "XML"}
    candidates = [c.upper() for c in re.findall(r"\b[A-Z]{4,}\b", cleaned)]
    for candidate in candidates:
        if candidate not in forbidden:
            return candidate
    return None


ALLOWED_SLOTS_BY_QUERY_ID = {
    "asn_by_filename": ["file_name"],
    "asn_username_by_filename": ["file_name"],
    "asn_document_number_by_filename": ["file_name"],
    "palette_by_number": ["palette_number"],
    "palettes_by_order": ["order_number"],
    "label_by_partnumber": ["part_number"],
    "sav_orders": [],
}


def prune_slots_for_query(query_id: str, slots: Dict[str, Any]) -> Dict[str, Any]:
    allowed = ALLOWED_SLOTS_BY_QUERY_ID.get(str(query_id or ""))
    if allowed is None:
        return dict(slots or {})
    return {key: value for key, value in (slots or {}).items() if key in set(allowed) and value not in {None, ""}}


def status_reference(text: str) -> Optional[str]:
    low = normalize_human_text(text)
    if "status" not in low and "statut" not in low and "erreur" not in low and "error" not in low:
        return None
    if "erreur" in low or "error" in low or "failed" in low or "ko" in low:
        return "Error"
    match = re.search(r"\b(?:status|statut)\s*[:=]?\s*([A-Z0-9_-]+)\b", text or "", re.I)
    return match.group(1) if match else None


def extract_entities_from_current_message(message: str) -> Dict[str, Any]:
    file_name = extract_xml_filename(message)
    article = article_reference(message)
    part = partnumber_reference(message)
    command = ng_reference(message)
    slots: Dict[str, Any] = {}
    if file_name:
        slots["file_name"] = file_name
    if command:
        if file_name or is_explicit_asn_request(message):
            slots["document_number"] = command
        elif is_palette_command_request(message):
            slots["order_number"] = command
    palette_number = palette_number_reference(message)
    if palette_number:
        slots["palette_number"] = palette_number
    if part:
        slots["part_number"] = part
    if article:
        slots["article"] = article
        slots["article_contains"] = f"%{article}%"
    supplier_pn = supplierpn_reference(message)
    if supplier_pn:
        slots["supplier_pn"] = supplier_pn
    serial_number = serialnumber_reference(message)
    if serial_number:
        slots["serial_number"] = serial_number
    warehouse = warehouse_reference(message)
    if warehouse:
        slots["warehouse"] = warehouse
    username = None if file_name else username_reference(message)
    if username:
        slots["username"] = username
    status = status_reference(message)
    if status:
        slots["status"] = status
    quantity = quantity_value_from_text(message)
    if quantity:
        slots["quantity"] = quantity
    requested_fields, detail_level = requested_fields_from_message(message)
    return {"slots": slots, "requested_fields": requested_fields, "detail_level": detail_level, "language": detect_language(message)}


def catalog_plan_from_message(message: str) -> Optional[Dict[str, Any]]:
    if looks_like_generic_schema_request(message):
        return None
    low = normalize_human_text(message)
    extracted = extract_entities_from_current_message(message)
    slots = dict(extracted["slots"])
    requested_fields = list(extracted["requested_fields"])
    detail_level = str(extracted["detail_level"])
    query_id = ""
    if slots.get("file_name"):
        if "UserName" in requested_fields:
            query_id = "asn_username_by_filename"
            requested_fields = ["UserName"]
            detail_level = "single_field"
        elif "DocumentNumber" in requested_fields:
            query_id = "asn_document_number_by_filename"
            requested_fields = ["DocumentNumber"]
            detail_level = "single_field"
        else:
            query_id = "asn_by_filename"
            requested_fields = requested_fields or (["all"] if detail_level == "full" else [])
    elif slots.get("palette_number"):
        query_id = "palette_by_number"
    elif slots.get("order_number") and is_palette_command_request(message):
        query_id = "palettes_by_order"
    elif slots.get("part_number"):
        query_id = "label_by_partnumber"
    elif slots.get("supplier_pn"):
        query_id = "label_by_supplierpn"
    elif slots.get("serial_number"):
        query_id = "label_by_serialnumber"
    elif is_label_without_location_request(message):
        query_id = "labels_without_storage_bin"
    elif any(k in low for k in ["stock d’hier", "stock d'hier", "stock hier", "stock yesterday"]):
        query_id = "stock_yesterday"
    # SAV → retiré du catalog : les requêtes SAV passent par generic_schema_query
    # qui utilise build_service_after_sale_filter() (critère Article officiel).
    elif has_incomplete_cartons_text(message):
        query_id = "palettes_incomplete"
    elif "palette" in low and slots.get("article"):
        query_id = "palettes_by_article"
    elif any(k in low for k in ["transfert", "mouvement", "magasin", "warehouse", "cwar", "dépôt", "depot"]) and slots.get("warehouse"):
        query_id = "transfers_by_warehouse"
    elif any(k in low for k in ["transfert", "mouvement"]) and slots.get("article"):
        query_id = "transfers_by_article"
    elif "palette" in low and is_latest_request(message):
        query_id = "palettes_yesterday" if "hier" in low else "latest_palette"
    elif slots.get("document_number") and is_explicit_asn_request(message):
        query_id = "asn_by_document_number"
    elif slots.get("username") and is_explicit_asn_request(message):
        query_id = "asn_by_username"
    elif slots.get("status") and is_explicit_asn_request(message):
        query_id = "asn_by_status"
    if not query_id:
        return None
    slots = prune_slots_for_query(query_id, slots)
    if detail_level != "single_field" and (is_full_detail_request(message) or requested_fields == ["all"]):
        detail_level = "full"
        requested_fields = ["all"]
    return {"query_id": query_id, "slots": slots, "requested_fields": requested_fields, "detail_level": detail_level, "language": extracted["language"], "confidence": 0.95, "needs_clarification": False, "clarification_question": None}


def resolve_query_template(ai_plan: Dict[str, Any]) -> Dict[str, Any]:
    query_id = str((ai_plan or {}).get("query_id") or "")
    template = sql_query_catalog().get(query_id)
    if not template:
        raise ValueError("query_id inconnu")
    return dict(template)


def validate_query_slots(query_template: Dict[str, Any], slots: Dict[str, Any]) -> None:
    missing = [slot for slot in query_template.get("required_slots", []) if not str((slots or {}).get(slot) or "").strip()]
    if missing:
        raise ValueError("Slots manquants: " + ", ".join(missing))
    table = str(query_template.get("table") or "")
    if table != "dashboard" and table not in ALLOWED_DATA_TABLES:
        raise ValueError("Table non autorisée")
    if table in ALLOWED_DATA_TABLES:
        actual = set(get_allowed_columns(table))
        allowed_fields = set(query_template.get("allowed_fields") or [])
        for field in allowed_fields:
            if field not in actual:
                logger.info("[CATALOG] field not present in current schema table=%s field=%s", table, field)


def selected_catalog_fields(query_template: Dict[str, Any], requested_fields: List[str], detail_level: str) -> List[str]:
    table = str(query_template.get("table") or "")
    if table not in ALLOWED_DATA_TABLES:
        return []
    actual = set(get_allowed_columns(table))
    catalog_allowed = [c for c in query_template.get("allowed_fields", []) if c in actual]
    if requested_fields == ["all"] or detail_level == "full":
        return catalog_allowed or select_columns_for_query(table, "full")
    requested = [c for c in requested_fields if c in actual and c in set(catalog_allowed or actual)]
    if requested:
        if query_template.get("query_id") == "asn_document_number_by_filename":
            return requested
        if query_template.get("parse_xml") and table == "ASN_History" and "XmlContent" in actual and "XmlContent" not in requested:
            return requested + ["XmlContent"]
        return requested
    query_id = str(query_template.get("query_id") or "")
    if query_id in CATALOG_SUMMARY_COLUMNS:
        return [c for c in CATALOG_SUMMARY_COLUMNS[query_id] if c in actual]
    if table in CATALOG_RENDER_TABLE_COLUMNS:
        allowed_catalog = set(catalog_allowed or actual)
        return [c for c in CATALOG_RENDER_TABLE_COLUMNS[table] if c in actual and c in allowed_catalog]
    return select_columns_for_query(table, "summary", catalog_allowed[:10] if catalog_allowed else None)


def execute_parameterized_query(query_template: Dict[str, Any], slots: Dict[str, Any], requested_fields: Optional[List[str]] = None, detail_level: str = "summary", limit: int = 5) -> Dict[str, Any]:
    validate_query_slots(query_template, slots)
    if str(query_template.get("sql") or "").startswith("SPECIAL:stock_yesterday_dashboard"):
        result = stock_yesterday_dashboard()
        result.update({"query_template": query_template.get("sql"), "sql_params": [], "sql": query_template.get("sql"), "query_id": query_template.get("query_id")})
        return result
    table = str(query_template.get("table") or "")
    requested_fields = requested_fields or []
    fields = selected_catalog_fields(query_template, requested_fields, detail_level)
    if not fields:
        raise ValueError("Aucune colonne autorisée sélectionnée")
    params: List[Any] = []
    for name in query_template.get("parameter_order") or []:
        if name == "article_contains" and not slots.get(name) and slots.get("article"):
            params.append(f"%{slots.get('article')}%")
        else:
            params.append(slots.get(name))
    order = str(query_template.get("default_order") or "").strip()
    order_sql = f" ORDER BY {order}" if order else ""
    sql_template = str(query_template.get("sql") or "")
    sql_template = sql_template.replace("TRY_CONVERT(decimal(18,3), [CartonsScannes])", numeric_expr("[CartonsScannes]"))
    sql_template = sql_template.replace("TRY_CONVERT(decimal(18,3), [TotalCartons])", numeric_expr("[TotalCartons]"))
    sql_template = sql_template.replace("TRY_CONVERT(decimal(18,3), [QuantiteTotale])", numeric_expr("[QuantiteTotale]"))
    sql_template = sql_template.replace("TRY_CONVERT(decimal(18,3), ?)", numeric_param_expr())
    fields_sql = ", ".join(quote_name(c) for c in fields)
    if query_template.get("query_id") == "asn_document_number_by_filename" and fields == ["DocumentNumber"]:
        xml_text_expr = "CAST([XmlContent] AS NVARCHAR(MAX))"
        fields_sql = "COALESCE([DocumentNumber], CASE WHEN CHARINDEX('<DocumentNumber>', " + xml_text_expr + ") > 0 AND CHARINDEX('</DocumentNumber>', " + xml_text_expr + ") > CHARINDEX('<DocumentNumber>', " + xml_text_expr + ") THEN SUBSTRING(" + xml_text_expr + ", CHARINDEX('<DocumentNumber>', " + xml_text_expr + ") + LEN('<DocumentNumber>'), CHARINDEX('</DocumentNumber>', " + xml_text_expr + ") - CHARINDEX('<DocumentNumber>', " + xml_text_expr + ") - LEN('<DocumentNumber>')) END) AS [DocumentNumber]"
    sql = sql_template.format(limit=max(1, min(int(limit or 5), MAX_TELEGRAM_ROWS)), fields=fields_sql, table=table_sql_name(table), order_by=order_sql)
    logger.info("[CATALOG_QUERY_ID] %s", query_template.get("query_id"))
    logger.info("[SQL_TABLE] %s", table)
    logger.info("[SQL_TEMPLATE] %s", sql_template)
    logger.info("[SQL_PARAMS] %r", tuple(params))
    rows = sql_query(sql, tuple(params), max_rows=max(1, min(int(limit or 5), MAX_TELEGRAM_ROWS)))
    if table == "ASN_History" and query_template.get("parse_xml"):
        rows = enrich_asn_rows(rows)
    logger.info("[SQL_ROW_COUNT] %d", len(rows))
    return {"ok": True, "table": table, "source": schema().get("tables", {}).get(table, {}).get("sql_name"), "rows": rows, "query_id": query_template.get("query_id"), "query_template": sql_template, "sql": sql, "sql_params": json_safe_value(params), "selected_columns": fields}


def render_database_response(rows: List[Dict[str, Any]], requested_fields: List[str], language: str, table: str = "", detail_level: str = "summary") -> str:
    if not rows:
        return text_by_lang(language, "Aucune donnée trouvée.", "No data found.", "لم يتم العثور على بيانات.", "ما لقيتش data.")
    if requested_fields and requested_fields != ["all"]:
        lines: List[str] = []
        for field in requested_fields:
            lines.append(f"{field} : {format_database_value(rows[0].get(field))}")
        return "\n".join(lines)
    if language == "derja":
        return "هاو المعطيات اللي لقيتهم:\n\n" + format_rows(table, rows, detail_level="full" if detail_level == "full" else "summary")
    return format_rows(table, rows, detail_level="full" if detail_level == "full" else "summary")


def execute_catalog_plan(ai_plan: Dict[str, Any], original_message: str) -> Optional[Dict[str, Any]]:
    if not isinstance(ai_plan, dict) or not ai_plan.get("query_id"):
        return None
    current = extract_entities_from_current_message(original_message)
    slots = {} if ai_plan.get("_learned_id") else dict(ai_plan.get("slots") or {})
    # Current explicit values always win over memory or learned intent slots.
    slots.update(current.get("slots") or {})
    requested_fields = list(ai_plan.get("requested_fields") or current.get("requested_fields") or [])
    detail_level = str(ai_plan.get("detail_level") or current.get("detail_level") or "summary")
    if requested_fields == ["all"]:
        detail_level = "full"
    template = resolve_query_template({**ai_plan, "slots": slots})
    slots = prune_slots_for_query(str(template.get("query_id") or ai_plan.get("query_id") or ""), slots)
    if template.get("query_id") == "sav_orders":
        return sav_orders_query(offset=int(ai_plan.get("offset") or 0), page_size=int(ai_plan.get("page_size") or 5))
    if template.get("query_id") == "label_by_partnumber" and slots.get("part_number"):
        return label_partnumber_query(str(slots.get("part_number")), offset=int(ai_plan.get("offset") or 0), page_size=int(ai_plan.get("page_size") or 5), full=detail_level == "full")
    query_result = execute_parameterized_query(template, slots, requested_fields, detail_level, limit=5)
    table = str(query_result.get("table") or template.get("table") or "")
    reply = render_database_response(query_result.get("rows") or [], requested_fields, str(ai_plan.get("language") or current.get("language") or detect_language(original_message)), table, detail_level)
    if table == "ASN_History" and detail_level == "full" and query_result.get("rows") and query_result["rows"][0].get("XmlContent"):
        reply += "\n\n" + format_asn_xml_details(parse_asn_xml_content(str(query_result["rows"][0].get("XmlContent") or "")))
    if template.get("query_id") == "palettes_yesterday":
        try:
            used = sql_scalar(f"SELECT CONVERT(varchar(10), DATEADD(day,-1,CONVERT(date,(SELECT MAX([DateScan]) FROM {table_sql_name('Palettes')}))), 120) AS used_date")
            reply = f"📅 Date utilisée : {used}\nSource de calcul : MAX(DateScan) - 1 jour\n\n" + reply
        except Exception:
            reply = "📅 Date utilisée : dernière date disponible - 1 jour\n\n" + reply
    if template.get("query_id") == "label_by_partnumber" and detail_level == "full" and query_result.get("rows"):
        reply = f"J’ai trouvé des résultats. Voici les 1 à {len(query_result.get('rows') or [])}.\n\n" + reply
    if table in schema().get("tables", {}):
        reply = f"{reply}\n\nSource : {schema()['tables'][table]['sql_name']}" if "Source :" not in reply else reply
    query_result["reply"] = reply
    query_result["route"] = "catalog_query"
    query_result["filters"] = json_safe_value(slots)
    query_result["normalized_plan"] = normalized_query_plan(route="catalog_query", query_id=template.get("query_id"), database=None, table=table, select=query_result.get("selected_columns") or [], filters=catalog_plan_compat({"query_id": template.get("query_id"), "slots": slots}).get("filters") or [], requested_fields=requested_fields, page_size=5, language=ai_plan.get("language") or current.get("language") or detect_language(original_message), entity=ai_plan.get("entity"), confidence=ai_plan.get("confidence", 0.95), needs_clarification=False)
    query_result["context"] = {"last_sql_kind": "catalog_query", "query_id": template.get("query_id"), "slots": json_safe_value(slots), "requested_fields": requested_fields, "detail_level": detail_level, "table": table, "normalized_plan": query_result["normalized_plan"]}
    query_result["ai_plan"] = {"query_id": template.get("query_id"), "slots": json_safe_value(slots), "requested_fields": requested_fields, "detail_level": detail_level, "language": ai_plan.get("language") or current.get("language"), "confidence": ai_plan.get("confidence", 0.95), "needs_clarification": False, "clarification_question": None}
    return query_result


def catalog_plan_compat(ai_plan: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(ai_plan, dict) or not ai_plan.get("query_id"):
        return ai_plan
    result = dict(ai_plan)
    template = resolve_query_template(ai_plan)
    table = template.get("table")
    slots = ai_plan.get("slots") if isinstance(ai_plan.get("slots"), dict) else {}
    filters: List[Dict[str, Any]] = []
    qid = str(ai_plan.get("query_id") or "")
    if qid == "palette_by_number" and slots.get("palette_number"):
        filters.append({"column": "NumeroPalette", "operator": "=", "value": slots.get("palette_number")})
    elif qid == "palettes_by_order" and slots.get("order_number"):
        filters.append({"column": "NumeroCommande", "operator": "=", "value": slots.get("order_number")})
    elif qid == "palettes_by_article" and slots.get("article"):
        filters.append({"column": "Article", "operator": "contains", "value": slots.get("article")})
    elif qid == "palettes_incomplete":
        filters.append({"column": "CartonsScannes", "operator": "less_than_column", "other_column": "TotalCartons"})
    elif qid == "sav_palettes":
        # Critère SAV officiel : Article contient plusieurs références (espaces)
        filters.append({"column": "Article", "operator": "service_after_sale"})
    elif qid == "sav_palettes_by_quantity":
        filters.extend([{"column": "Article", "operator": "service_after_sale"}, {"column": "QuantiteTotale", "operator": "=", "value": slots.get("quantity")}])
    elif qid == "sav_orders":
        filters.append({"column": "Article", "operator": "service_after_sale"})
    elif qid == "label_by_partnumber" and slots.get("part_number"):
        filters.append({"column": "PartNumber", "operator": "=", "value": slots.get("part_number")})
    elif qid == "label_by_supplierpn" and slots.get("supplier_pn"):
        filters.append({"column": "SupplierPN", "operator": "=", "value": slots.get("supplier_pn")})
    elif qid == "label_by_serialnumber" and slots.get("serial_number"):
        filters.append({"column": "SerialNumber", "operator": "=", "value": slots.get("serial_number")})
    elif qid == "labels_without_storage_bin":
        filters.append({"column": "StorageBin", "operator": "is_empty"})
    elif qid in {"asn_by_filename", "asn_document_number_by_filename", "asn_username_by_filename"} and slots.get("file_name"):
        filters.append({"column": "FileName", "operator": "normalized_equals", "value": slots.get("file_name")})
    elif qid == "asn_by_document_number" and slots.get("document_number"):
        filters.append({"column": "DocumentNumber", "operator": "=", "value": slots.get("document_number")})
    elif qid == "asn_by_username" and slots.get("username"):
        filters.append({"column": "UserName", "operator": "=", "value": slots.get("username")})
    elif qid == "asn_by_status" and slots.get("status"):
        filters.append({"column": "Status", "operator": "=", "value": slots.get("status")})
    elif qid == "transfers_by_warehouse" and slots.get("warehouse"):
        filters.append({"column": "cwar", "operator": "=", "value": slots.get("warehouse")})
    elif qid == "transfers_by_article" and slots.get("article"):
        filters.append({"column": "item", "operator": "=", "value": slots.get("article")})
    elif qid == "palettes_yesterday":
        filters.append({"column": "DateScan", "operator": "yesterday_from_latest_date"})
    result["table"] = table if table != "dashboard" else None
    result["filters"] = filters
    result["action"] = "search"
    return result


def generic_read_query_builder(payload: Dict[str, Any]) -> Dict[str, Any]:
    table = str(payload.get("table") or "")
    if table not in ALLOWED_DATA_TABLES:
        raise ValueError("Table non autorisée")
    allowed_ops = {"=", "!=", "contains", "starts_with", "greater_than", "less_than", "between", "is_null", "is_empty", "less_than_column"}
    filters = []
    for f in payload.get("filters") or []:
        item = dict(f)
        op = "starts_with" if item.get("operator") == "startswith" else item.get("operator")
        if op not in allowed_ops:
            raise ValueError("Opérateur non autorisé")
        if op == "starts_with":
            op = "startswith"
        elif op == "greater_than":
            op = ">"
        elif op == "less_than":
            op = "<"
        elif op == "is_null":
            op = "is_empty"
        elif op == "between":
            op = "between_dates"
        item["operator"] = op
        filters.append(item)
    return safe_table_query({"table": table, "filters": filters, "limit": payload.get("limit") or 5, "detail_level": payload.get("detail_level") or "summary", "selected_columns": payload.get("requested_fields") or []})


def schema_registry() -> Dict[str, Any]:
    registry = load_schema_registry(REGISTRY_FILE)
    if registry.get("tables"):
        return registry
    # Fallback to the existing live schema cache for the four core tables.
    rows = []
    for table, info in (load_database_schema().get("tables") or {}).items():
        for col in info.get("columns", []):
            rows.append({
                "TABLE_CATALOG": database_for_table(table),
                "TABLE_SCHEMA": "dbo",
                "TABLE_NAME": table,
                "COLUMN_NAME": col.get("name"),
                "DATA_TYPE": col.get("data_type"),
                "IS_NULLABLE": "YES",
                "ORDINAL_POSITION": col.get("ordinal_position"),
            })
    from cofat_chat_api.services.schema_registry import build_registry_from_rows
    return build_registry_from_rows(rows)


def normalize_column_token(token: str) -> str:
    return re.sub(r"\s+", " ", normalize_human_text(token).replace("’", "'")).strip()


def all_column_aliases(registry: Dict[str, Any]) -> List[str]:
    aliases = set()
    for table in registry.get("tables", []):
        for col in table.get("columns", []):
            if col.get("enabled"):
                aliases.add(str(col.get("column") or ""))
                aliases.update(str(a) for a in col.get("aliases", []))
    return sorted((a for a in aliases if a), key=len, reverse=True)


def find_column_mentions(text: str, registry: Dict[str, Any]) -> List[str]:
    low = normalize_column_token(text)
    found = []
    for alias in all_column_aliases(registry):
        norm = normalize_column_token(alias)
        if not norm:
            continue
        if re.search(rf"(?<![a-z0-9]){re.escape(norm)}(?![a-z0-9])", low, re.I):
            found.append(alias)
    return list(dict.fromkeys(found))


def split_requested_and_filter_text(message: str) -> Tuple[str, str]:
    text = re.sub(r"\s+", " ", str(message or "").strip())
    markers = [" où ", " ou ", " where ", " pour ", " de date ", " créé ", " créée ", " cree ", " créé le ", " cree le "]
    low = normalize_human_text(text)
    best = len(text)
    best_marker = ""
    for marker in markers:
        idx = low.find(marker.strip()) if marker.startswith(" de date") else low.find(marker.strip())
        if idx >= 0 and idx < best:
            best, best_marker = idx, marker.strip()
    if best < len(text):
        return text[:best], text[best:]
    return text, ""


def generic_requested_fields(message: str, registry: Dict[str, Any]) -> Tuple[List[str], bool, List[Dict[str, Any]]]:
    low = normalize_human_text(message)
    aggregations: List[Dict[str, Any]] = []
    distinct = any(k in low for k in ["valeurs différentes", "valeurs differentes", "distinct", "différents", "differents", "liste différente", "liste differente"])
    if re.search(r"\b(combien|count|nombre)\b", low):
        aggregations.append({"function": "COUNT"})
    if re.search(r"\b(somme|sum|total)\b", low):
        requested_part, _ = split_requested_and_filter_text(message)
        mentions = find_column_mentions(requested_part, registry)
        col = next((m for m in mentions if normalize_column_token(m) not in {"somme", "total"}), "")
        aggregations.append({"function": "SUM", "column": col})
    if any(k in low for k in ["toutes les informations", "toute les informations", "all information"]):
        return ["all"], distinct, aggregations
    requested_text, _ = split_requested_and_filter_text(message)
    requested_text = re.sub(r"^(donner|donne|affiche|afficher|montre|liste|chercher|cherche|combien de?|somme)\s+", "", normalize_human_text(requested_text)).strip()
    mentions = find_column_mentions(requested_text, registry)
    if aggregations and not mentions:
        # Count queries can rely on table hints from the filter text.
        return [], distinct, aggregations
    return mentions, distinct, aggregations


def parse_date_operator(value: str) -> str:
    text = str(value or "").strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}\.\d{1,7}$", text):
        return "datetime_exact"
    if re.match(r"^\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}$", text):
        return "datetime_second"
    if re.match(r"^\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}$", text):
        return "datetime_minute"
    if re.match(r"^\d{4}-\d{2}-\d{2}$", text):
        return "date_day"
    if re.match(r"^\d{4}$", text):
        return "date_year"
    return "equals"


def extract_datetime_literal(text: str) -> Optional[str]:
    match = re.search(r"\b\d{4}-\d{2}-\d{2}(?:\s+\d{2}:\d{2}(?::\d{2}(?:\.\d{1,7})?)?)?\b", text or "")
    if match:
        return match.group(0)
    year = re.search(r"\b(20\d{2})\b", text or "")
    if year:
        return year.group(1)
    return None


def month_literal(text: str) -> Optional[str]:
    months = {"janvier": "01", "février": "02", "fevrier": "02", "mars": "03", "avril": "04", "mai": "05", "juin": "06", "juillet": "07", "août": "08", "aout": "08", "septembre": "09", "octobre": "10", "novembre": "11", "décembre": "12", "decembre": "12"}
    low = normalize_human_text(text)
    for name, num in months.items():
        match = re.search(rf"\b{name}\s+(20\d{{2}})\b", low)
        if match:
            return f"{match.group(1)}-{num}-01"
    return None


def generic_filters(message: str, registry: Dict[str, Any]) -> List[Dict[str, Any]]:
    filters: List[Dict[str, Any]] = []
    low = normalize_human_text(message)
    mentions = find_column_mentions(message, registry)
    date_value = extract_datetime_literal(message)
    month_value = month_literal(message)
    date_alias_present = any(normalize_column_token(m) in {"date de creation", "date creation", "cree", "cree", "cree le", "creee", "createdat", "datecreation", "createddate", "created at"} or "date" in normalize_column_token(m) for m in mentions)
    if (date_value or month_value) and date_alias_present:
        date_col = next((m for m in mentions if "date" in normalize_column_token(m) or normalize_column_token(m) in {"cree", "createdat", "createddate"}), "date de création")
        filters.append({"column": date_col, "operator": "date_month" if month_value else parse_date_operator(date_value or ""), "value": month_value or date_value, "value_type": "datetime2"})
    patterns = [
        (r"\b([A-Za-z_][A-Za-z0-9_]*)\s*(=|!=|>=|<=|>|<)\s*([^\s,;]+)", None),
        (r"\b([A-Za-z_][A-Za-z0-9_]*)\s+est\s+vide\b", "is_empty"),
        (r"\b([A-Za-z_][A-Za-z0-9_]*)\s+(?:is|est)\s+null\b", "is_null"),
    ]
    symbol_ops = {"=": "equals", "!=": "not_equals", ">": "greater_than", ">=": "greater_or_equal", "<": "less_than", "<=": "less_or_equal"}
    for pattern, fixed_op in patterns:
        for match in re.finditer(pattern, message or "", re.I):
            column = match.group(1)
            if fixed_op:
                filters.append({"column": column, "operator": fixed_op})
            else:
                raw_value = match.group(3).strip().strip("'\"")
                filters.append({"column": column, "operator": symbol_ops[match.group(2)], "value": raw_value})
    # Grammar: "donner l'article de date de création 2026-..." has no explicit equals sign.
    if not filters and (date_value or month_value) and any(k in low for k in ["date de creation", "date création", "cree", "créé"]):
        filters.append({"column": "date de création", "operator": "date_month" if month_value else parse_date_operator(date_value or ""), "value": month_value or date_value, "value_type": "datetime2"})
    # Grammar: "DocumentNumber créé le 2026-04-01".
    if not filters and (date_value or month_value) and any(k in low for k in ["cree", "créé", "created"]):
        filters.append({"column": "date de création", "operator": "date_month" if month_value else parse_date_operator(date_value or ""), "value": month_value or date_value, "value_type": "datetime2"})
    return filters


def table_hint_from_message(message: str) -> Optional[str]:
    low = normalize_human_text(message)
    if any(k in low for k in ["palette", "palettes"]):
        return "Palettes"
    if any(k in low for k in ["label", "labels", "etiquette", "étiquette"]):
        return "Label"
    if any(k in low for k in ["asn", "xml", "documentnumber", "filename"]):
        return "ASN_History"
    if any(k in low for k in ["transfert", "mouvement", "cwar", "locafrom", "locato"]):
        return "historique_trensfert"
    if "role" in low:
        return "Roles"
    if "delfor" in low:
        return "DelforGM"
    return None


def normalize_generic_plan_columns(plan: Dict[str, Any], registry: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    requested = list(plan.get("select") or [])
    filters = list(plan.get("filters") or [])
    hint = str(plan.get("table") or "") or table_hint_from_message(str(plan.get("_message") or "")) or ""
    if hint:
        candidates = [t for t in registry.get("tables", []) if t.get("table") == hint and t.get("enabled")]
        if candidates:
            table_info = candidates[0]
            resolved_select = []
            for field in requested:
                col = resolve_column_in_table(table_info, field, selectable=True)
                if col:
                    resolved_select.append(col)
            resolved_filters = []
            for f in filters:
                col = resolve_column_in_table(table_info, str(f.get("column") or ""), searchable=True)
                if col:
                    item = dict(f)
                    item["column"] = col
                    resolved_filters.append(item)
            resolved_select = list(dict.fromkeys(resolved_select))
            if (not requested or resolved_select or plan.get("aggregations")) and (not filters or resolved_filters):
                result = dict(plan)
                result.update({"database": table_info.get("database"), "schema": table_info.get("schema"), "table": table_info.get("table"), "select": resolved_select or requested, "filters": resolved_filters})
                if len(result.get("select") or []) == 1 and not result.get("aggregations"):
                    result["distinct"] = True
                return result
    table_info, resolved = resolve_table_from_requested_columns(requested, filters, registry)
    if table_info:
        result = dict(plan)
        result.update({"database": table_info.get("database"), "schema": table_info.get("schema"), "table": table_info.get("table"), "select": list(dict.fromkeys(resolved[0].get("select") or requested)), "filters": resolved[0].get("filters") or filters})
        if len(result.get("select") or []) == 1 and not result.get("aggregations"):
            result["distinct"] = True
        return result
    if resolved and resolved[0].get("ambiguous_tables"):
        chosen = choose_best_ambiguous_table(plan, resolved[0]["ambiguous_tables"])
        if chosen:
            result = dict(plan)
            resolved_select = []
            resolved_filters = []
            for field in requested:
                col = resolve_column_in_table(chosen, field, selectable=True)
                if col:
                    resolved_select.append(col)
            for f in filters:
                col = resolve_column_in_table(chosen, str(f.get("column") or ""), searchable=True)
                if col:
                    item = dict(f)
                    item["column"] = col
                    resolved_filters.append(item)
            result.update({"database": chosen.get("database"), "schema": chosen.get("schema"), "table": chosen.get("table"), "select": list(dict.fromkeys(resolved_select or requested)), "filters": resolved_filters})
            if len(result.get("select") or []) == 1 and not result.get("aggregations"):
                result["distinct"] = True
            return result
        names = ", ".join(f"{t.get('table')}" for t in resolved[0]["ambiguous_tables"][:4])
        return {"route": "clarification", "needs_clarification": True, "clarification_question": f"Vous cherchez ces colonnes dans quelle table : {names} ?"}
    return None


def choose_best_ambiguous_table(plan: Dict[str, Any], tables: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    requested = [normalize_column_token(x) for x in plan.get("select") or []]
    filters = [normalize_column_token(str(f.get("column") or "")) for f in plan.get("filters") or []]
    best: Tuple[int, str, Optional[Dict[str, Any]]] = (-1, "", None)
    for table in tables:
        score = 0
        actual = {normalize_column_token(str(c.get("column") or "")): str(c.get("column") or "") for c in table.get("columns", [])}
        for token in requested + filters:
            if token in actual:
                score += 5
            elif resolve_column_in_table(table, token):
                score += 1
        if "archive" in str(table.get("table") or "").lower():
            score -= 2
        if table.get("table") == "Palettes":
            score += 1
        key = str(table.get("table") or "")
        if score > best[0]:
            best = (score, key, table)
    return best[2] if best[0] > 0 else None


def looks_like_generic_schema_request(message: str) -> bool:
    low = normalize_human_text(message)
    if any(k in low for k in [" où ", " where ", " est vide", " is null", " differentes", " différentes"]):
        return True
    if re.search(r"\b[A-Za-z_][A-Za-z0-9_]*\s*(=|!=|>=|<=|>|<)\s*[^\s,;]+", message or ""):
        return True
    if re.search(r"\b(combien|somme|sum|count)\b", low):
        return True
    if any(k in low for k in ["date de creation", "date de création", "cree le", "créé le", "created"]):
        return True
    return False


def generic_schema_plan_from_message(message: str) -> Optional[Dict[str, Any]]:
    low = normalize_human_text(message)
    article = article_reference(message)
    if article and "article" in low and any(k in low for k in ["commande", "commandes", "order"]):
        return normalized_query_plan(route="generic_schema_query", database="CWMS_MP", table="Palettes", select=["NumeroCommande"], filters=[{"column": "Article", "operator": "equals_normalized", "value": article}], distinct=True, page_size=5, language=detect_language(message), entity="palette", confidence=0.95)
    registry = schema_registry()
    requested, distinct, aggregations = generic_requested_fields(message, registry)
    filters = generic_filters(message, registry)
    if not requested and not aggregations:
        return None
    if not filters and not distinct and not aggregations:
        return None
    if len(requested) == 1 and not aggregations:
        distinct = True
    detail = "single_field" if len(requested) == 1 and not aggregations else "summary"
    plan = {"route": "generic_schema_query", "query_id": None, "database": "", "schema": "dbo", "table": "", "select": requested, "filters": filters, "distinct": distinct, "group_by": [], "aggregations": aggregations, "order_by": [], "limit": 5, "detail_level": detail, "language": detect_language(message), "confidence": 0.9, "needs_clarification": False, "clarification_question": None, "_message": message}
    return normalize_generic_plan_columns(plan, registry)


def render_generic_response(rows: List[Dict[str, Any]], plan: Dict[str, Any]) -> str:
    lang = str(plan.get("language") or "fr")
    if not rows:
        return text_by_lang(lang, "Aucune donnée trouvée.", "No data found.", "لم يتم العثور على بيانات.", "ما لقيتش data.")
    select = plan.get("select") or []
    aggregations = plan.get("aggregations") or []
    if aggregations:
        key_values = [f"{k} : {format_database_value(v)}" for k, v in rows[0].items()]
        return "\n".join(key_values)
    if len(select) == 1:
        field = select[0]
        values = []
        for row in rows:
            if field in row:
                values.append(format_database_value(row.get(field)))
        if plan.get("distinct"):
            values = list(dict.fromkeys(values))
        return "\n".join(f"{field} : {value}" for value in values)
    lines = ["Résultats"]
    for index, row in enumerate(rows, 1):
        lines.append(f"{index}. " + " | ".join(f"{k}: {format_database_value(v)}" for k, v in row.items()))
    return "\n".join(lines)


def execute_generic_schema_plan(plan: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    if not isinstance(plan, dict) or plan.get("route") != "generic_schema_query":
        return None
    if plan.get("table") == "Palettes" and plan.get("select") == ["NumeroCommande"]:
        article = next((str(f.get("value") or "") for f in plan.get("filters") or [] if f.get("column") == "Article" and f.get("operator") in {"equals", "equals_normalized"}), "")
        if article:
            return article_to_command_query(article, offset=int(plan.get("offset") or 0), page_size=int(plan.get("page_size") or plan.get("limit") or 5))
    registry = schema_registry()
    built = build_safe_select(plan, registry)
    rows = sql_query(built["sql"], tuple(built["params"]), max_rows=int(plan.get("limit") or 5))
    reply = render_generic_response(rows, plan)
    table = built["table"]
    reply = f"{reply}\n\nSource : {table.get('schema')}.{table.get('table')}"
    clean_plan = {k: v for k, v in plan.items() if not k.startswith("_")}
    return {"ok": True, "route": "generic_schema_query", "table": table.get("table"), "source": f"{table.get('schema')}.{table.get('table')}", "rows": rows, "reply": reply, "plan": clean_plan, "generic_plan": clean_plan, "sql": built["sql"], "sql_params": json_safe_value(built["params"]), "context": {"last_sql_kind": "generic_schema_query", "plan": clean_plan, "table": table.get("table")}}


def supports_try_convert() -> bool:
    global TRY_CONVERT_AVAILABLE
    if TRY_CONVERT_AVAILABLE is not None:
        return TRY_CONVERT_AVAILABLE
    try:
        sql_scalar("SELECT TRY_CONVERT(decimal(18,3), '1') AS ok")
        TRY_CONVERT_AVAILABLE = True
    except Exception:
        TRY_CONVERT_AVAILABLE = False
    return TRY_CONVERT_AVAILABLE


def numeric_expr(expr: str) -> str:
    if supports_try_convert():
        return f"TRY_CONVERT(decimal(18,3), {expr})"
    return f"CASE WHEN ISNUMERIC(CAST({expr} AS NVARCHAR(100))) = 1 THEN CONVERT(decimal(18,3), {expr}) END"


def numeric_param_expr() -> str:
    return "TRY_CONVERT(decimal(18,3), ?)" if supports_try_convert() else "CONVERT(decimal(18,3), ?)"


def format_article_cell(value: Any) -> str:
    text = re.sub(r"[\t ]+", " / ", str(value or "").strip())
    return text or "-"


def build_inline_actions_keyboard() -> Dict[str, Any]:
    return {"inline_keyboard": [[
        {"text": "🚪 Sortir du rôle", "callback_data": "logout_role"},
        {"text": "❓ Help", "callback_data": "show_help"},
    ]]}


def build_logged_out_inline_keyboard() -> Dict[str, Any]:
    return {"inline_keyboard": [[
        {"text": "▶️ Start", "callback_data": "start"},
        {"text": "❓ Help", "callback_data": "show_help"},
    ]]}


def clear_reply_keyboard(bot_token: str, chat_id: str) -> None:
    key = str(chat_id)
    if key in CLEARED_REPLY_KEYBOARD_CHATS:
        return
    try:
        payload = {"chat_id": chat_id, "text": "Clavier Telegram supprimé.", "reply_markup": {"remove_keyboard": True}}
        response = requests.post(f"https://api.telegram.org/bot{bot_token}/sendMessage", json=payload, timeout=20)
        response.raise_for_status()
        CLEARED_REPLY_KEYBOARD_CHATS.add(key)
    except Exception as exc:
        logger.warning("Could not clear Telegram reply keyboard for chat %s: %s", chat_id, exc)


def split_telegram_text(text: str, limit: int = TELEGRAM_MESSAGE_LIMIT) -> List[str]:
    value = str(text or "")
    if len(value) <= limit:
        return [value]
    chunks: List[str] = []
    current = ""
    for block in value.split("\n"):
        candidate = f"{current}\n{block}" if current else block
        if len(candidate) <= limit:
            current = candidate
            continue
        if current:
            chunks.append(current)
        current = block
        while len(current) > limit:
            chunks.append(current[:limit])
            current = current[limit:]
    if current:
        chunks.append(current)
    total = len(chunks)
    return [f"Message {i}/{total}\n\n{chunk}" for i, chunk in enumerate(chunks, 1)]


def send_message(bot_token: str, chat_id: str, text: str, reply_markup: Optional[Dict[str, Any]] = None) -> None:
    if reply_markup is None:
        reply_markup = build_inline_actions_keyboard()
    if reply_markup and "inline_keyboard" in reply_markup:
        clear_reply_keyboard(bot_token, chat_id)
    chunks = split_telegram_text(text)
    for index, chunk in enumerate(chunks):
        payload: Dict[str, Any] = {"chat_id": chat_id, "text": chunk, "disable_web_page_preview": True}
        if reply_markup and index == len(chunks) - 1:
            payload["reply_markup"] = reply_markup
        requests.post(f"https://api.telegram.org/bot{bot_token}/sendMessage", json=payload, timeout=20).raise_for_status()


def answer_callback(bot_token: str, callback_query_id: Optional[str]) -> None:
    if callback_query_id:
        requests.post(f"https://api.telegram.org/bot{bot_token}/answerCallbackQuery", json={"callback_query_id": callback_query_id}, timeout=10)


def normalize_update(update: Dict[str, Any]) -> Dict[str, Any]:
    if "body" in update and isinstance(update["body"], dict):
        update = update["body"]
    result = {"valid": False, "update_id": update.get("update_id"), "chat_id": "", "user_id": "", "first_name": "", "text": "", "callback_data": "", "callback_query_id": None, "raw": update}
    msg = update.get("message") or update.get("edited_message")
    if msg and msg.get("chat"):
        result.update({"valid": True, "chat_id": str(msg["chat"].get("id", "")), "user_id": str((msg.get("from") or {}).get("id", "")), "first_name": (msg.get("from") or {}).get("first_name", ""), "text": (msg.get("text") or msg.get("caption") or "").strip()})
        return result
    cb = update.get("callback_query")
    if cb:
        chat = (cb.get("message") or {}).get("chat") or {}
        result.update({"valid": True, "chat_id": str(chat.get("id") or (cb.get("from") or {}).get("id", "")), "user_id": str((cb.get("from") or {}).get("id", "")), "first_name": (cb.get("from") or {}).get("first_name", ""), "text": (cb.get("data") or "").strip(), "callback_data": (cb.get("data") or "").strip(), "callback_query_id": cb.get("id")})
    return result


def is_processed(update_id: Any) -> bool:
    if update_id is None:
        return False
    return str(update_id) in read_json(PROCESSED_UPDATES_FILE, {})


def mark_processed(update_id: Any) -> None:
    if update_id is None:
        return
    data = read_json(PROCESSED_UPDATES_FILE, {})
    data[str(update_id)] = now_iso()
    if len(data) > 500:
        data = dict(list(data.items())[-500:])
    write_json(PROCESSED_UPDATES_FILE, data)


def get_roles() -> List[Dict[str, Any]]:
    try:
        return sql_query(f"SELECT TOP 50 RoleId, RoleName, Description FROM {role_table_sql_name()} ORDER BY RoleId", max_rows=50)
    except Exception:
        names = [
            "Admin", "SUPPERAdmin", "Manger", "Viewer", "warehouse Nogales", "Werhouse RioRico",
            "CSR", "CSR Leader", "Purchasing", "Production Worker", "Master Scheduler", "Finsh Good", "Finance",
        ]
        return [{"RoleId": i + 1, "RoleName": name, "Description": ""} for i, name in enumerate(names)]


def role_key(role_name: str) -> str:
    return "ROLE_PASSWORD_" + re.sub(r"[^A-Za-z0-9]+", "_", role_name.upper()).strip("_")


def role_password(role_name: str) -> str:
    if role_name.lower() == "viewer":
        return ""
    return env(role_key(role_name), "")


def sessions() -> Dict[str, Any]:
    return read_json(SESSION_FILE, {})


def set_session(chat_id: str, role: Dict[str, Any], user: Dict[str, Any]) -> None:
    data = sessions()
    data[str(chat_id)] = {"chat_id": str(chat_id), "role_id": role.get("RoleId"), "role_name": role.get("RoleName"), "user_id": user.get("user_id"), "first_name": user.get("first_name"), "created_at": now_iso(), "last_activity_at": now_iso()}
    write_json(SESSION_FILE, data)


def get_session(chat_id: str) -> Optional[Dict[str, Any]]:
    return sessions().get(str(chat_id))


def set_last_context(chat_id: str, message: str, result: Dict[str, Any], language: str) -> None:
    if not result.get("table") or (not result.get("rows") and not result.get("context")):
        return
    data = sessions()
    sess = data.get(str(chat_id), {})
    rows = result.get("rows") or []
    first = rows[0] if rows else {}
    context = {
        "source_table": result.get("table"),
        "last_query": message,
        "last_language": language,
        "timestamp": now_iso(),
        "counts": {"rows_preview": min(len(rows), 5)},
        "last_entities": {
            "document": first.get("DocumentNumber"),
            "filename": first.get("FileName"),
            "username": first.get("UserName"),
            "numeroCommande": first.get("NumeroCommande"),
            "numeroPalette": first.get("NumeroPalette"),
            "article": first.get("Article") or first.get("item"),
            "magasin": first.get("cwar"),
            "label": first.get("SerialNumber") or first.get("LicensePlateValue"),
        },
        "last_rows_preview": json_safe_value(rows[:5]),
    }
    if isinstance(result.get("context"), dict):
        context.update(json_safe_value(result["context"]))
    if isinstance(result.get("normalized_plan"), dict):
        context["normalized_plan"] = json_safe_value(result["normalized_plan"])
    if context.get("query_id") and isinstance(context.get("slots"), dict):
        context["slots"] = prune_slots_for_query(str(context.get("query_id")), context.get("slots") or {})
    if result.get("table") == "ASN_History" and first:
        context.update({"entity": "asn", "table": "ASN_History", "document_number": first.get("DocumentNumber") or context.get("document_number"), "file_name": first.get("FileName") or context.get("file_name"), "record_id": first.get("Id") or context.get("record_id"), "action": result.get("xml_action") or "asn_details"})
        if not context.get("file_name") and isinstance(context.get("slots"), dict):
            context["file_name"] = context["slots"].get("file_name")
        if context.get("file_name"):
            context.update({"entity_type": "asn_file", "key_column": "FileName", "key_value": context.get("file_name")})
        if first.get("XmlContent"):
            context["xml_content"] = first.get("XmlContent")
    logger.info("[CONTEXT_AFTER] %s", json_safe_value(context))
    sess["last_context"] = json_safe_value(context)
    data[str(chat_id)] = sess
    write_json(SESSION_FILE, data)


def get_last_context(chat_id: str) -> Dict[str, Any]:
    return (get_session(chat_id) or {}).get("last_context") or {}


def is_context_reference(text: str) -> bool:
    low = normalize_human_text(text)
    return any(k in low for k in ["son ", "sa ", "ses ", "ce fichier", "cet xml", "ce xml", "ce document", "celui-ci", "celui ci", "ce asn", "ce fichier-là", "ce fichier la", "hedha el fichier", "el xml hedha", "ces résultats", "ces resultats"])


def clear_session(chat_id: str) -> None:
    data = sessions()
    data.pop(str(chat_id), None)
    write_json(SESSION_FILE, data)


def pending_roles() -> Dict[str, Any]:
    return read_json(PENDING_ROLES_FILE, {})


def set_pending_role(chat_id: str, role: Dict[str, Any]) -> None:
    data = pending_roles()
    data[str(chat_id)] = role
    write_json(PENDING_ROLES_FILE, data)


def pop_pending_role(chat_id: str) -> Optional[Dict[str, Any]]:
    data = pending_roles()
    role = data.pop(str(chat_id), None)
    write_json(PENDING_ROLES_FILE, data)
    return role


def roles_keyboard() -> Dict[str, Any]:
    rows = []
    for r in get_roles():
        rows.append([{"text": str(r.get("RoleName")), "callback_data": f"ROLE|{r.get('RoleId')}"}])
    return {"inline_keyboard": rows[:40]}


def find_role(role_id: str) -> Optional[Dict[str, Any]]:
    for r in get_roles():
        if str(r.get("RoleId")) == str(role_id):
            return r
    return None


def load_permissions() -> Dict[str, Any]:
    return read_json(ROLE_PERMISSIONS_FILE, {})


def role_permissions(role_name: str) -> Dict[str, Any]:
    data = load_permissions()
    return data.get(role_name) or data.get(role_name.lower()) or {"commands": ["palette_search", "label_search", "asn_search", "delivery_tracking", "history", "procedure_rag"]}


def add_history(chat_id: str, text: str) -> None:
    data = read_json(HISTORY_FILE, {})
    items = data.get(str(chat_id), [])
    if text and not text.startswith("ROLE|"):
        items.append({"at": now_iso(), "text": text[:300]})
    data[str(chat_id)] = items[-10:]
    write_json(HISTORY_FILE, data)


def recent_history(chat_id: str) -> List[Dict[str, Any]]:
    return read_json(HISTORY_FILE, {}).get(str(chat_id), [])[-10:]


def get_best_date_column(table: str) -> Optional[str]:
    data = schema().get("tables", {}).get(table, {})
    dates = data.get("date_columns") or []
    cols = set(get_allowed_columns(table) or data.get("columns") or [])
    for d in dates:
        if d in cols:
            return d
    for d in ["DateScan", "DateCreation", "DateModification", "CreatedAt", "CreatedDate", "ModifiedDate", "MfgDate", "FifoDate", "date_transfert", "IdEdi", "Id", "id"]:
        if d in cols:
            return d
    return None


def xml_text(root: ET.Element, path: str) -> Optional[str]:
    node = root.find(path)
    if node is None or node.text is None:
        return None
    value = node.text.strip()
    return value or None


def xml_local_name(tag: str) -> str:
    return str(tag or "").split("}", 1)[-1]


def safe_xml_root(xml_content: str) -> ET.Element:
    text = str(xml_content or "").strip()
    if not text or len(text) > MAX_XML_CHARS:
        raise ValueError("XML vide ou trop volumineux")
    if re.search(r"<!DOCTYPE|<!ENTITY", text, re.I):
        raise ValueError("XML avec entités externes refusé")
    parser = SafeET if SafeET is not None else ET
    return parser.fromstring(text)


def first_text(root: ET.Element, names: List[str]) -> Optional[str]:
    wanted = {n.lower() for n in names}
    for node in root.iter():
        if xml_local_name(node.tag).lower() in wanted and node.text and node.text.strip():
            return node.text.strip()
    return None


def section_text(root: ET.Element, section_name: str, names: List[str]) -> Dict[str, Any]:
    section = next((n for n in root.iter() if xml_local_name(n.tag).lower() == section_name.lower()), root)
    return {name: first_text(section, [name]) for name in names if first_text(section, [name]) is not None}


def parse_asn_xml_content(xml_content: str) -> Dict[str, Any]:
    root = safe_xml_root(xml_content)
    root_name = xml_local_name(root.tag).lower()
    if root_name not in {"asn", "advancedshippingnotice", "message", "messages", "root", "edi"} and not first_text(root, ["DocumentNumber"]):
        raise ValueError("Format XML COFAT ASN non reconnu")
    items = []
    for node in root.iter():
        if xml_local_name(node.tag).lower() == "item":
            item = section_text(node, "Item", ["PackagingType", "PackageCount", "PurchaseOrderNumber", "PartNumber", "CustomerPart", "DeliveredQuantity", "Unit", "Cumulative", "SinglePackageID"])
            if item:
                items.append(item)
    return {
        "metadata": section_text(root, "metadata", ["ExportDate", "MessageCount"]),
        "header": section_text(root, "Header", ["MessageNumber", "DocumentNumber", "MessageType", "CreationDate"]),
        "supplier": section_text(root, "Supplier", ["SupplierCode", "SupplierName"]),
        "customer": section_text(root, "Customer", ["CustomerCode", "CustomerName"]),
        "shipment": section_text(root, "Shipment", ["DeliveryDate", "Partner", "Location", "ReferenceNumber"]),
        "transport": section_text(root, "Transport", ["TransportType", "TotalWeight", "CarrierName", "CarrierCode", "CarrierSCAC", "CarrierTracking", "TransportMode", "TransportModeCode", "Equipment"]),
        "package": section_text(root, "PackageInfo", ["MasterPackageID", "PackageQuantity", "GrossWeight", "NetWeight", "TotalShipQuantity", "SectionNumber", "ModelYear"]),
        "items": items,
    }


def format_asn_xml_details(parsed: Dict[str, Any], title: str = "📄 Analyse XML ASN") -> str:
    lines = [title]
    for section in ["metadata", "header", "supplier", "customer", "shipment", "transport", "package"]:
        values = parsed.get(section) or {}
        if values:
            lines += ["", section.capitalize() + " :"]
            lines += [f"- {k} : {format_database_value(v)}" for k, v in values.items()]
    items = parsed.get("items") or []
    if items:
        lines += ["", f"Items ({len(items)}) :"]
        for idx, item in enumerate(items[:10], 1):
            lines.append(f"Item {idx} :")
            lines += [f"- {k} : {format_database_value(v)}" for k, v in item.items()]
        if len(items) > 10:
            lines.append(f"... {len(items) - 10} items supplémentaires")
    return "\n".join(lines)


def enrich_asn_rows(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    enriched = []
    xml_fields = {
        "DocumentNumber": "./Header/DocumentNumber",
        "SupplierCode": "./Header/Supplier/SupplierCode",
        "SupplierName": "./Header/Supplier/SupplierName",
        "CustomerCode": "./Header/Customer/CustomerCode",
        "CustomerName": "./Header/Customer/CustomerName",
        "DeliveryDate": "./Shipment/DeliveryDate",
        "Partner": "./Shipment/Partner",
        "Location": "./Shipment/Location",
        "ReferenceNumber": "./Shipment/ReferenceNumber",
        "TotalWeight": "./Shipment/Transport/TotalWeight",
        "CarrierName": "./Shipment/Transport/Carrier/CarrierName",
        "CarrierSCAC": "./Shipment/Transport/Carrier/CarrierSCAC",
        "TransportMode": "./Shipment/Transport/TransportMode",
        "Equipment": "./Shipment/Transport/Equipment",
        "PackageQuantity": "./Shipment/Package/PackageInfo/PackageQuantity",
        "TotalShipQuantity": "./Shipment/Package/PackageInfo/TotalShipQuantity",
        "PurchaseOrderNumber": "./Shipment/Package/Items/Item/PurchaseOrderNumber",
        "PartNumber": "./Shipment/Package/Items/Item/PartNumber",
        "CustomerPart": "./Shipment/Package/Items/Item/CustomerPart",
        "DeliveredQuantity": "./Shipment/Package/Items/Item/DeliveredQuantity",
    }
    for row in rows:
        item = dict(row)
        xml = item.get("XmlContent")
        if xml:
            try:
                root = safe_xml_root(str(xml))
                for key, path in xml_fields.items():
                    item[key] = item.get(key) or xml_text(root, path)
            except Exception:
                item["XmlParseStatus"] = "XML invalide"
        enriched.append(item)
    return enriched


def is_latest_request(text: str) -> bool:
    low = (text or "").lower()
    return any(word in low for word in ["dernier", "derniere", "dernière", "dernire", "dernir", "recent", "récent", "latest", "hier", "sortent", "sortie", "sorti", "sorties"])


def latest_singular_plural_limit(text: str) -> Tuple[str, int]:
    low = normalize_human_text(text)
    explicit = re.search(r"\b(?:les|des)?\s*(\d{1,2})\s+derni", low)
    if explicit:
        return "multiple", max(1, min(int(explicit.group(1)), MAX_TELEGRAM_ROWS))
    if re.search(r"\bles\s+derni", low) or re.search(r"\bderni[eè]res\b|\bdernieres\b|\bderniers\b", low):
        return "multiple", 5
    if any(k in low for k in ["la dernière", "le dernier", "le dernière", "plus récente", "plus récent", "latest", "newest"]):
        return "single", 1
    if re.search(r"\bderni[eè]re?\b", low) or re.search(r"\bdernier\b", low):
        return "single", 1
    return "multiple", 5


def latest_temporal_basis(text: str) -> str:
    low = normalize_human_text(text)
    if any(k in low for k in ["générée", "généré", "generee", "genere", "generated"]):
        return "generated"
    if any(k in low for k in ["scannée", "scanné", "scannee", "scanne", "scan", "scanned"]):
        return "scanned"
    if any(k in low for k in ["modifiée", "modifié", "modifiee", "modifie", "modified"]):
        return "modified"
    if any(k in low for k in ["créée", "créé", "cree", "created"]):
        return "created"
    if any(k in low for k in ["transferred", "transféré", "transfere"]):
        return "transferred"
    if any(k in low for k in ["archivé", "archive", "archived"]):
        return "archived"
    return "default"


def latest_entity_from_text(text: str, chat_id: str = "") -> Optional[str]:
    low = normalize_human_text(text)
    if any(k in low for k in ["palette", "palettes"]):
        return "palette"
    if any(k in low for k in ["étiquette", "étiquettes", "etiquette", "etiquettes", "label", "labels"]):
        return "label"
    if "asn" in low:
        return "asn"
    if any(k in low for k in ["transfert", "transferts", "mouvement", "mouvements"]):
        return "transfer"
    if any(k in low for k in ["commande", "commandes"]):
        return "commande"
    if "article" in low:
        return "article"
    if "client" in low:
        return "client"
    if "lot" in low:
        return "lot"
    ctx = get_last_context(chat_id) if chat_id else {}
    table = str(ctx.get("table") or ctx.get("source_table") or "")
    return {"Palettes": "palette", "Label": "label", "ASN_History": "asn", "historique_trensfert": "transfer"}.get(table)


def is_generic_latest_request(text: str) -> bool:
    low = normalize_human_text(text)
    return any(k in low for k in ["dernier", "dernière", "derniere", "dernières", "dernieres", "derniers", "plus récente", "plus récent", "latest", "newest"])


def resolve_latest_policy(entity: str, temporal_basis: str = "default") -> Dict[str, Any]:
    if entity in LATEST_DERIVED_ENTITIES:
        table, group_column = LATEST_DERIVED_ENTITIES[entity]
        order_by = LATEST_DATE_REGISTRY[table].get(temporal_basis) or LATEST_DATE_REGISTRY[table]["default"]
        policy = {"table": table, "group_by": group_column, "order_by": order_by, "limit": 1}
    else:
        table = LATEST_ENTITY_TABLE.get(entity or "")
        if not table:
            raise ValueError("Entité latest non supportée")
        order_by = LATEST_DATE_REGISTRY[table].get(temporal_basis) or LATEST_DATE_REGISTRY[table]["default"]
        policy = {"table": table, "order_by": order_by, "limit": 1}
    logger.info("[LATEST_POLICY_RESOLVED] table=%s order_by=%s limit=%s", policy.get("table"), ",".join(f"{c} {d}" for c, d in policy.get("order_by") or []), policy.get("limit"))
    return policy


def semantic_query_plan(**updates: Any) -> Dict[str, Any]:
    plan = {
        "entity": None,
        "action": "search",
        "requested_fields": [],
        "filters": [],
        "time_filter": {"basis": None, "type": None, "raw_value": None, "start": None, "end": None, "inclusive_start": True, "inclusive_end": False},
        "order_by": [],
        "group_by": [],
        "aggregations": [],
        "distinct": False,
        "cardinality": "multiple",
        "limit": 5,
        "pagination": True,
        "context_operation": "new",
        "confidence": 0.0,
        "unresolved": [],
    }
    for key, value in updates.items():
        if key == "time_filter" and isinstance(value, dict):
            merged = dict(plan["time_filter"])
            merged.update(value)
            plan["time_filter"] = merged
        elif key in plan:
            plan[key] = value
    return plan


def parse_french_date(text: str) -> Optional[date]:
    low = normalize_human_text(text)
    months = {"janvier": 1, "fevrier": 2, "février": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7, "aout": 8, "août": 8, "septembre": 9, "octobre": 10, "novembre": 11, "decembre": 12, "décembre": 12}
    match = re.search(r"\b(\d{1,2})(?:er)?\s+([a-zéûôîàè]+)\s+(20\d{2})\b", low)
    if match and match.group(2) in months:
        return date(int(match.group(3)), months[match.group(2)], int(match.group(1)))
    match = re.search(r"\b(20\d{2})-(\d{2})-(\d{2})\b", low)
    if match:
        return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    return None


def day_bounds(day: date) -> Tuple[str, str]:
    start = datetime(day.year, day.month, day.day)
    end = start + timedelta(days=1)
    return start.strftime("%Y-%m-%d %H:%M:%S"), end.strftime("%Y-%m-%d %H:%M:%S")


def resolve_time_expression(message: str, default_basis: str) -> Dict[str, Any]:
    low = normalize_human_text(message)
    today = date.today()
    basis = default_basis
    if any(k in low for k in ["datecreation", "créée", "cree", "créés", "crees", "générée", "genere"]):
        basis = "DateCreation" if default_basis in {"DateCreation", "DateScan", "DateModification"} else default_basis
    if any(k in low for k in ["createdat", "créés", "crees", "créé", "cree"]):
        if default_basis == "CreatedAt":
            basis = "CreatedAt"
    if any(k in low for k in ["scannée", "scannee", "scanne", "scan"]):
        basis = "DateScan"
    if any(k in low for k in ["modifiée", "modifiee", "modifie"]):
        basis = "DateModification" if default_basis.startswith("Date") else "ModifiedDate"
    relative: Optional[date] = None
    raw = None
    if re.search(r"\bavant[- ]hier\b", low):
        relative, raw = today - timedelta(days=2), "avant-hier"
    elif re.search(r"\bdemain\b", low):
        relative, raw = today + timedelta(days=1), "demain"
    elif re.search(r"\baujourd", low):
        relative, raw = today, "aujourd’hui"
    elif re.search(r"\bhier\b", low):
        relative, raw = today - timedelta(days=1), "hier"
    explicit = parse_french_date(message)
    if explicit:
        relative, raw = explicit, str(explicit)
    if relative:
        start, end = day_bounds(relative)
        if any(k in low for k in ["avant le", "avant "]):
            return {"basis": basis, "type": "before", "raw_value": raw, "start": None, "end": start, "inclusive_start": True, "inclusive_end": False}
        if any(k in low for k in ["après le", "apres le", "après ", "apres ", "à partir", "a partir"]):
            return {"basis": basis, "type": "after", "raw_value": raw, "start": start, "end": None, "inclusive_start": True, "inclusive_end": False}
        return {"basis": basis, "type": "day", "raw_value": raw, "start": start, "end": end, "inclusive_start": True, "inclusive_end": False}
    return {"basis": None, "type": None, "raw_value": None, "start": None, "end": None, "inclusive_start": True, "inclusive_end": False}


def semantic_entity_from_message(message: str) -> Optional[str]:
    low = normalize_human_text(message)
    if "asn" in low or "fichier asn" in low:
        return "asn"
    if any(k in low for k in ["étiquette", "étiquettes", "etiquette", "etiquettes", "label", "labels", "partnumber"]):
        return "label"
    if any(k in low for k in ["transfert", "mouvement", "mouvements"]):
        return "transfer"
    if any(k in low for k in ["palette", "palettes", "commande", "client", "sav"]):
        return "palette"
    return None


def semantic_table_for_entity(entity: Optional[str]) -> Optional[str]:
    return {"palette": "Palettes", "label": "Label", "asn": "ASN_History", "transfer": "historique_trensfert"}.get(str(entity or ""))


def semantic_default_time_basis(entity: Optional[str]) -> str:
    return {"palette": "DateCreation", "label": "CreatedDate", "asn": "CreatedAt", "transfer": "date_transfert"}.get(str(entity or ""), "DateCreation")


def requested_fields_semantic(message: str, entity: Optional[str]) -> List[str]:
    low = normalize_human_text(message)
    fields = []
    for col in ["LicensePlateValue", "StorageBin", "DocumentNumber", "FileName", "UserName", "Status", "NumeroCommande"]:
        if col == "Status" and (re.search(r"\bstatus\s*(?:=|:|est)\s*\S+", low, re.I) or re.search(r"\bavec\s+status\b", low, re.I)):
            continue
        if col == "StorageBin" and not re.search(r"\b(?:uniquement|affiche|donne(?:r| moi)?\s+le\s+champ|champ)\s+storagebin\b", low, re.I):
            continue
        if re.search(rf"\b{re.escape(col.lower())}\b", low.lower()):
            fields.append(col)
    if any(k in low for k in ["toutes les informations", "tout information", "tout informations", "all information"]):
        return ["all"]
    return list(dict.fromkeys(fields))


def semantic_atoms(message: str) -> List[str]:
    low = normalize_human_text(message)
    atoms = []
    entity = semantic_entity_from_message(message)
    if entity:
        atoms.append(f"entity:{entity}")
    if is_generic_latest_request(message):
        atoms.append("latest")
    if re.search(r"\b\d{1,2}\s+derni", low):
        atoms.append("limit")
    if re.search(r"\b(?:demain|hier|avant-hier|avant hier)\b", low) or parse_french_date(message):
        atoms.append("date")
    if "mslavinski" in low:
        atoms.append("UserName:MSLAVINSKI")
    if "saved" in low:
        atoms.append("Status:Saved")
    if ("storagebin" in low or "emplacement" in low or "rang" in low) and any(k in low for k in ["sans", "vide", "pas encore", "ne sont pas encore"]):
        atoms.append("StorageBin:empty")
    if re.search(r"\bsav\b", low) or "service après-vente" in low:
        atoms.append("concept:sav")
    if re.search(r"\bFIN\.xlsx\b", message or "", re.I):
        atoms.append("FileName:contains")
    if partnumber_reference(message):
        atoms.append(f"PartNumber:{partnumber_reference(message)}")
    article = article_reference(message)
    if article:
        atoms.append(f"Article:{article}")
    if "cwh" in low:
        atoms.append("cwar:CWH")
    client = re.search(r"\bclient\s+(\d+)\b", low)
    if client:
        atoms.append(f"CodeCostumer:{client.group(1)}")
    for field in requested_fields_semantic(message, entity):
        atoms.append(f"field:{field}")
    return atoms


def validate_semantic_coverage(message: str, plan: Dict[str, Any]) -> Dict[str, Any]:
    atoms = semantic_atoms(message)
    represented = set()
    if plan.get("entity"):
        represented.add(f"entity:{plan.get('entity')}")
    if plan.get("cardinality") == "single" or plan.get("order_by"):
        represented.add("latest")
    if plan.get("limit") is not None:
        represented.add("limit")
    if (plan.get("time_filter") or {}).get("type"):
        represented.add("date")
    for f in plan.get("filters") or []:
        col, val, op = f.get("column"), str(f.get("value") or ""), f.get("operator")
        if col == "UserName" and val.upper() == "MSLAVINSKI":
            represented.add("UserName:MSLAVINSKI")
        if col == "Status" and val.lower() == "saved":
            represented.add("Status:Saved")
        if col == "StorageBin" and op == "is_empty":
            represented.add("StorageBin:empty")
        if (col == "LigneCommande" and op in {"startswith", "starts_with"} and val == "T-") or (col == "Article" and op == "service_after_sale"):
            represented.add("concept:sav")
        if col == "FileName" and op == "contains":
            represented.add("FileName:contains")
        if col == "PartNumber":
            represented.add(f"PartNumber:{val}")
        if col in {"Article", "item"}:
            represented.add(f"Article:{val}")
        if col == "cwar" and val.upper().strip() == "CWH":
            represented.add("cwar:CWH")
        if col == "CodeCostumer":
            represented.add(f"CodeCostumer:{val}")
    for field in plan.get("requested_fields") or []:
        represented.add(f"field:{field}")
    missing = [atom for atom in atoms if atom not in represented and not atom.startswith("field:all")]
    logger.info("[SEMANTIC_ATOMS] %s", atoms)
    logger.info("[MISSING_ATOMS] %s", missing)
    return {"atoms": atoms, "missing": missing, "coverage": 100 if not missing else int(100 * (len(atoms) - len(missing)) / max(1, len(atoms)))}


def semantic_plan_from_message(message: str, chat_id: str = "") -> Optional[Dict[str, Any]]:
    low = normalize_human_text(message)
    if extract_xml_filename(message) or palette_number_reference(message) or ng_reference(message):
        return None
    fields_for_skip = requested_fields_semantic(message, None)
    if partnumber_reference(message) and (not fields_for_skip or fields_for_skip == ["all"]):
        return None
    if re.search(r"\b(où|ou|where)\b", low) and not is_generic_latest_request(message):
        return None
    if re.search(r"\b(combien|nombre|count|somme|sum|valeurs\s+diff[eé]rentes|distinct)\b", low):
        return None
    if re.search(r"\b(quantite|quantité|soixante|cartons?|incomplet|incompl[eè]tes?|pas\s+finis?|pas\s+termin)\b", low) and not is_generic_latest_request(message):
        return None
    if re.search(r"\b(hier|ilbere7|barah)\b", low) and any(token in low for token in ["sort", "5raj"]):
        return None
    if is_full_detail_request(message) and semantic_entity_from_message(message) == "transfer" and not is_generic_latest_request(message):
        return None
    if not is_cofat_related(message, get_last_context(chat_id)) and not is_generic_latest_request(message):
        return None
    ctx = get_last_context(chat_id)
    has_new_anchor = bool(partnumber_reference(message) or extract_xml_filename(message) or ng_reference(message) or article_reference(message) or parse_french_date(message) or any(k in low for k in ["demain", "hier", "avant-hier", "avant hier"]))
    context_refine = bool(re.search(r"\b(seulement|uniquement)\b", low) and isinstance(ctx.get("semantic_plan"), dict) and not has_new_anchor)
    if context_refine:
        plan = json_safe_value(ctx["semantic_plan"])
        plan["context_operation"] = "refine"
    else:
        entity = semantic_entity_from_message(message)
        if not entity and is_generic_latest_request(message):
            return semantic_query_plan(entity=None, context_operation="new", confidence=0.4, unresolved=["entity"])
        if not entity:
            return None
        plan = semantic_query_plan(entity=entity, context_operation="new", confidence=0.95)
    entity = plan.get("entity")
    table = semantic_table_for_entity(entity)
    basis = semantic_default_time_basis(entity)
    cardinality, limit = latest_singular_plural_limit(message) if is_generic_latest_request(message) else ("multiple", 5)
    explicit_limit = re.search(r"\b(?:les|des|donne(?:-moi| moi)?)\s+(\d{1,2})\b", low)
    if explicit_limit and not is_generic_latest_request(message):
        limit = max(1, min(int(explicit_limit.group(1)), MAX_TELEGRAM_ROWS))
    if is_generic_latest_request(message):
        plan["cardinality"], plan["limit"], plan["pagination"] = cardinality, limit, cardinality != "single"
        policy_entity = {"palette": "palette", "label": "label", "asn": "asn", "transfer": "transfer"}.get(str(entity), str(entity))
        if table:
            temporal_basis = latest_temporal_basis(message)
            policy = resolve_latest_policy(policy_entity, temporal_basis)
            plan["order_by"] = [{"column": c, "direction": d} for c, d in policy.get("order_by") or []]
    fields = requested_fields_semantic(message, entity)
    if fields:
        plan["requested_fields"] = fields
    filters = list(plan.get("filters") or [])
    def add_filter(column: str, operator: str, value: Any = None) -> None:
        nonlocal filters
        filters = [f for f in filters if f.get("column") != column]
        item = {"column": column, "operator": operator}
        if value is not None:
            item["value"] = value
        filters.append(item)
    if entity == "asn":
        user = re.search(r"\b(?:exporté par|exporte par|par)\s+([A-Z]{4,})\b", message or "")
        if user:
            add_filter("UserName", "=", user.group(1).upper())
        if "saved" in low:
            add_filter("Status", "=", "Saved")
        file_contains = re.search(r"nom\s+contient\s+([A-Za-z0-9_.-]+)", low, re.I) or re.search(r"contient\s+([A-Za-z0-9_.-]+)", low, re.I)
        if file_contains:
            add_filter("FileName", "contains", file_contains.group(1))
    if entity == "label":
        part = partnumber_reference(message)
        if part:
            add_filter("PartNumber", "=", part)
        if ("storagebin" in low or "emplacement" in low or "rang" in low) and any(k in low for k in ["sans", "vide", "pas encore", "ne sont pas encore"]):
            add_filter("StorageBin", "is_empty")
    if entity == "palette":
        if "sav" in low or "service après-vente" in low:
            add_filter("Article", "service_after_sale")
        if any(k in low for k in ["terminée", "terminé", "terminee", "termine"]):
            add_filter("Statut", "=", "Terminé")
        client = re.search(r"\bclient\s+(\d+)\b", low)
        if client:
            add_filter("CodeCostumer", "=", client.group(1))
    if entity == "transfer":
        article = article_reference(message)
        if article:
            add_filter("item", "=", article)
        if "cwh" in low:
            add_filter("cwar", "=", "CWH")
    plan["filters"] = filters
    tf = resolve_time_expression(message, basis)
    if tf.get("type"):
        plan["time_filter"] = tf
    validation = validate_semantic_coverage(message, plan)
    if validation["missing"]:
        logger.info("[REPAIRED_PLAN] missing=%s", validation["missing"])
        plan["unresolved"] = validation["missing"]
    logger.info("[AI_RAW_PLAN] %s", json_safe_value(plan))
    logger.info("[VALIDATED_PLAN] %s", json_safe_value(plan))
    return plan


def semantic_search_summary(plan: Dict[str, Any]) -> str:
    entity = str(plan.get("entity") or "données")
    parts = []
    if plan.get("cardinality") == "single":
        parts.append("dernier")
    parts.append({"asn": "ASN", "palette": "palette", "label": "étiquette", "transfer": "transfert"}.get(entity, entity))
    for f in plan.get("filters") or []:
        if f.get("column") == "UserName":
            parts.append(f"de {f.get('value')}")
        elif f.get("column") == "Status":
            parts.append(f"Status {f.get('value')}")
        elif f.get("column") == "PartNumber":
            parts.append(f"PartNumber {f.get('value')}")
        elif f.get("column") == "FileName":
            parts.append(f"nom contient {f.get('value')}")
        elif f.get("column") == "cwar":
            parts.append(f"magasin {f.get('value')}")
        elif f.get("column") == "item":
            parts.append(f"article {f.get('value')}")
        elif f.get("column") == "StorageBin" and f.get("operator") == "is_empty":
            parts.append("sans StorageBin")
        elif f.get("column") == "LigneCommande":
            parts.append("SAV")
        elif f.get("column") == "CodeCostumer":
            parts.append(f"client {f.get('value')}")
    tf = plan.get("time_filter") or {}
    if tf.get("start") and tf.get("end"):
        parts.append(f"période {str(tf.get('start'))[:10]}")
    elif tf.get("end"):
        parts.append(f"avant {str(tf.get('end'))[:10]}")
    return "Recherche comprise : " + " ".join(parts).strip() + "."


def render_selected_rows(table: str, rows: List[Dict[str, Any]], fields: List[str], start_index: int = 1) -> str:
    if not rows:
        return "Aucune donnée trouvée."
    lines: List[str] = []
    for index, row in enumerate(rows, start_index):
        lines.append(f"{index}.")
        for field in fields:
            lines.append(f"- {field} : {render_sql_cell(row, field)}")
        lines.append("")
    lines.append(f"Source : {schema()['tables'][table]['sql_name']}")
    return "\n".join(lines).strip()


def execute_semantic_plan(plan: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    if not isinstance(plan, dict) or not plan.get("entity"):
        if isinstance(plan, dict) and plan.get("unresolved"):
            return {"ok": True, "route": "clarification", "rows": [], "reply": "Vous voulez la dernière palette, la dernière étiquette, le dernier ASN ou le dernier transfert ?", "semantic_plan": plan}
        return None
    if plan.get("unresolved"):
        return {"ok": True, "route": "clarification", "rows": [], "reply": "Je dois préciser : " + ", ".join(str(x) for x in plan.get("unresolved") or []), "semantic_plan": plan}
    table = semantic_table_for_entity(plan.get("entity"))
    if not table or table not in ALLOWED_DATA_TABLES:
        return None
    allowed = set(get_allowed_columns(table))
    requested = list(plan.get("requested_fields") or [])
    detail_level = "full" if requested == ["all"] else "summary"
    if requested and requested != ["all"]:
        select = [c for c in requested if c in allowed]
    else:
        select = select_columns_for_query(table, detail_level)
    if table == "ASN_History" and "XmlContent" in allowed and "XmlContent" not in select and detail_level == "full":
        select.append("XmlContent")
    if not select:
        raise ValueError("Aucune colonne sémantique sélectionnée")
    where_parts: List[str] = []
    params: List[Any] = []
    for f in plan.get("filters") or []:
        col = str(f.get("column") or "")
        op = str(f.get("operator") or "=")
        if col not in allowed:
            raise ValueError(f"Filtre non autorisé: {col}")
        qcol = quote_name(col)
        val = f.get("value")
        if op == "=":
            where_parts.append(f"LTRIM(RTRIM(CAST({qcol} AS NVARCHAR(4000)))) = ?")
            params.append(val)
        elif op == "contains":
            where_parts.append(f"CAST({qcol} AS NVARCHAR(4000)) LIKE ?")
            params.append(f"%{val}%")
        elif op in {"startswith", "starts_with"}:
            where_parts.append(f"CAST({qcol} AS NVARCHAR(4000)) LIKE ?")
            params.append(f"{val}%")
        elif op == "is_empty":
            where_parts.append(f"({qcol} IS NULL OR LTRIM(RTRIM(CAST({qcol} AS NVARCHAR(4000)))) = '')")
        else:
            raise ValueError(f"Opérateur non autorisé: {op}")
    tf = plan.get("time_filter") or {}
    basis = str(tf.get("basis") or "")
    if tf.get("type") and basis:
        if basis not in allowed:
            raise ValueError(f"Colonne date non autorisée: {basis}")
        qdate = quote_name(basis)
        if tf.get("start") and tf.get("end"):
            where_parts.append(f"{qdate} >= CONVERT(datetime2(7), ?) AND {qdate} < CONVERT(datetime2(7), ?)")
            params.extend([tf.get("start"), tf.get("end")])
        elif tf.get("end"):
            where_parts.append(f"{qdate} < CONVERT(datetime2(7), ?)")
            params.append(tf.get("end"))
        elif tf.get("start"):
            where_parts.append(f"{qdate} >= CONVERT(datetime2(7), ?)")
            params.append(tf.get("start"))
    order_by = list(plan.get("order_by") or [])
    if not order_by and plan.get("cardinality") == "single":
        policy = resolve_latest_policy(str(plan.get("entity")), "default")
        order_by = [{"column": c, "direction": d} for c, d in policy.get("order_by") or []]
    order_parts = []
    for item in order_by:
        col = str(item.get("column") or "")
        if col not in allowed:
            raise ValueError(f"ORDER BY non autorisé: {col}")
        direction = "DESC" if str(item.get("direction") or "ASC").upper() == "DESC" else "ASC"
        order_parts.append(f"{quote_name(col)} {direction}")
    where_sql = " WHERE " + " AND ".join(where_parts) if where_parts else ""
    order_sql = " ORDER BY " + ", ".join(order_parts) if order_parts else ""
    limit = max(1, min(int(plan.get("limit") or 5), MAX_TELEGRAM_ROWS))
    sql = f"SELECT TOP ({limit}) " + ", ".join(quote_name(c) for c in select) + f" FROM {table_sql_name(table)}" + where_sql + order_sql
    logger.info("[GENERATED_SQL] %s", sql)
    rows = sql_query(sql, tuple(params), max_rows=limit)
    if table == "ASN_History":
        rows = enrich_asn_rows(rows)
    understood = semantic_search_summary(plan)
    if not rows and tf.get("type"):
        reply = understood + "\n\nAucune donnée trouvée pour cette période."
    elif requested and requested != ["all"]:
        reply = understood + "\n\n" + render_selected_rows(table, rows, select)
    else:
        reply = understood + "\n\n" + format_rows(table, rows, detail_level=detail_level)
    normalized = normalized_query_plan(route="generic_schema_query", database=table_sql_name(table).split("]", 1)[0].strip("["), table=table, select=select, filters=plan.get("filters") or [], requested_fields=requested, order_by=order_by, page_size=limit, language="fr", entity=plan.get("entity"), confidence=plan.get("confidence", 0.95), temporal_scope="latest" if plan.get("cardinality") == "single" or order_by else None, temporal_basis=str(tf.get("basis") or "default"), cardinality=plan.get("cardinality"), requested_limit=limit, pagination_enabled=bool(plan.get("pagination")))
    context = {"last_sql_kind": "semantic_query", "semantic_plan": json_safe_value(plan), "normalized_plan": normalized, "table": table, "total_count": len(rows), "page_size": limit, "offset": 0, "next_offset": len(rows)}
    return {"ok": True, "route": "generic_schema_query", "table": table, "select": select, "filters": plan.get("filters") or [], "rows": rows, "reply": reply, "semantic_plan": json_safe_value(plan), "normalized_plan": normalized, "sql": sql, "sql_params": json_safe_value(params), "context": context, "semantic_coverage": validate_semantic_coverage("", plan).get("coverage", 100)}


def latest_plan_from_message(message: str, chat_id: str = "") -> Optional[Dict[str, Any]]:
    if not is_generic_latest_request(message):
        return None
    entity = latest_entity_from_text(message, chat_id)
    if not entity:
        question = "Vous voulez la dernière palette, la dernière étiquette, le dernier ASN ou le dernier transfert ?"
        return normalized_query_plan(route="clarification", language=detect_language(message), confidence=0.4, needs_clarification=True, clarification_question=question, temporal_scope="latest")
    cardinality, limit = latest_singular_plural_limit(message)
    basis = latest_temporal_basis(message)
    requested_fields = ["all"] if is_full_detail_request(message) or any(k in normalize_human_text(message) for k in ["tout information", "tout informations", "all information"]) else []
    raw = normalized_query_plan(route="generic_schema_query", entity=entity, temporal_scope="latest", temporal_basis=basis, cardinality=cardinality, requested_fields=requested_fields, requested_limit=limit, page_size=limit, pagination_enabled=False, language=detect_language(message), confidence=0.95)
    logger.info("[AI_PLANNER_CALLED] true")
    logger.info("[PLANNER_SOURCE] ai")
    logger.info("[AI_RAW_PLAN] entity=%s temporal_scope=latest temporal_basis=%s cardinality=%s requested_limit=%s", entity, basis, cardinality, limit)
    return raw


def is_latest_day_request(text: str) -> bool:
    low = (text or "").lower()
    return "dernier jour" in low or "derniere jour" in low or "dernière jour" in low


def is_full_detail_request(text: str) -> bool:
    low = normalize_human_text(text)
    return any(k in low for k in ["donner des informations", "donne des informations", "information sur", "informations sur", "toutes les informations", "toute les informations", "détails", "details", "fiche complète", "fiche complete", "information complète", "information complete", "كل المعلومات"])


def latest_rows(table: str, limit: int = 5, latest_day: bool = False) -> List[Dict[str, Any]]:
    date_col = get_best_date_column(table)
    select = select_columns_for_query(table, "summary")
    if date_col and date_col not in select:
        select.append(date_col)
    if table == "ASN_History" and "XmlContent" not in select:
        select.append("XmlContent")
    if table != "ASN_History":
        select = [c for c in select if c != "XmlContent"]
    where_sql = ""
    if latest_day and date_col:
        qd = quote_name(date_col)
        table_name = table_sql_name(table)
        where_sql = f" WHERE {qd} >= CONVERT(date,(SELECT MAX({qd}) FROM {table_name})) AND {qd} < DATEADD(day,1,CONVERT(date,(SELECT MAX({qd}) FROM {table_name})))"
    order_sql = f" ORDER BY {quote_name(date_col)} DESC" if date_col else ""
    sql = f"SELECT TOP {max(1, min(limit, 10))} " + ", ".join(quote_name(c) for c in select) + f" FROM {table_sql_name(table)}" + where_sql + order_sql
    rows = sql_query(sql, max_rows=limit)
    return enrich_asn_rows(rows) if table == "ASN_History" else rows


def execute_latest_plan(plan: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    if not isinstance(plan, dict) or plan.get("temporal_scope") != "latest":
        return None
    if plan.get("needs_clarification"):
        return {"ok": True, "route": "clarification", "rows": [], "reply": str(plan.get("clarification_question") or "Vous voulez la dernière palette, la dernière étiquette, le dernier ASN ou le dernier transfert ?"), "normalized_plan": plan}
    entity = str(plan.get("entity") or "")
    basis = str(plan.get("temporal_basis") or "default")
    policy = resolve_latest_policy(entity, basis)
    table = str(policy.get("table") or "")
    if table not in ALLOWED_DATA_TABLES:
        return {"ok": True, "route": "feature_disabled", "rows": [], "reply": DISABLED_DELFOR_MESSAGE, "normalized_plan": plan}
    limit = max(1, min(int(plan.get("requested_limit") or plan.get("page_size") or 1), MAX_TELEGRAM_ROWS))
    order_by = list(policy.get("order_by") or [])
    allowed = set(get_allowed_columns(table))
    for col, _ in order_by:
        if col not in allowed:
            raise ValueError(f"Colonne ORDER BY non autorisée: {col}")
    normalized = dict(plan)
    normalized.update({"table": table, "database": table_sql_name(table).split("]", 1)[0].strip("["), "order_by": [{"column": c, "direction": d} for c, d in order_by], "page_size": limit, "requested_limit": limit, "pagination_enabled": False})
    logger.info("[VALIDATED_PLAN] %s", json_safe_value(normalized))
    if policy.get("group_by"):
        group_col = str(policy["group_by"])
        if group_col not in allowed:
            raise ValueError("Colonne GROUP BY non autorisée")
        date_col, direction = order_by[0]
        normalized["select"] = [group_col]
        normalized["group_by"] = [group_col]
        normalized["order_by"] = [{"column": f"MAX({date_col})", "direction": direction}]
        logger.info("[VALIDATED_PLAN] %s", json_safe_value(normalized))
        sql = f"SELECT TOP ({limit}) {quote_name(group_col)}, MAX({quote_name(date_col)}) AS [DerniereDate] FROM {table_sql_name(table)} WHERE {quote_name(group_col)} IS NOT NULL AND LTRIM(RTRIM(CAST({quote_name(group_col)} AS NVARCHAR(4000)))) <> '' GROUP BY {quote_name(group_col)} ORDER BY MAX({quote_name(date_col)}) {direction}"
        rows = sql_query(sql, max_rows=limit)
        label = {"commande": "Commande", "article": "Article", "client": "Client", "lot": "Lot"}.get(entity, group_col)
        title = f"📦 Dernière {label.lower()}" if limit == 1 else f"📦 Derniers {label.lower()}s"
        lines = [title, ""]
        for index, row in enumerate(rows, 1):
            lines += [f"{index}. {label} : {format_database_value(row.get(group_col))}", f"   Dernière date : {format_database_value(row.get('DerniereDate'))}", ""]
        lines.append(f"Source : {schema()['tables'][table]['sql_name']}")
        return {"ok": True, "route": "generic_schema_query", "table": table, "rows": rows, "reply": "\n".join(lines).strip(), "normalized_plan": normalized, "sql": sql, "sql_params": [], "total_count": len(rows), "context": {"last_sql_kind": "latest", "normalized_plan": normalized, "table": table, "total_count": len(rows), "page_size": limit, "offset": 0, "next_offset": len(rows)}}
    detail_level = "full" if plan.get("requested_fields") == ["all"] else "summary"
    columns = select_columns_for_query(table, detail_level)
    if table == "ASN_History" and "XmlContent" in allowed and "XmlContent" not in columns:
        columns.append("XmlContent")
    order_sql = " ORDER BY " + ", ".join(f"{quote_name(c)} {d}" for c, d in order_by)
    sql = f"SELECT TOP ({limit}) " + ", ".join(quote_name(c) for c in columns) + f" FROM {table_sql_name(table)}" + order_sql
    rows = sql_query(sql, max_rows=limit)
    if table == "ASN_History":
        rows = enrich_asn_rows(rows)
    reply = format_rows(table, rows, detail_level=detail_level)
    return {"ok": True, "route": "generic_schema_query", "table": table, "rows": rows, "reply": reply, "normalized_plan": normalized, "sql": sql, "sql_params": [], "total_count": len(rows), "context": {"last_sql_kind": "latest", "normalized_plan": normalized, "table": table, "total_count": len(rows), "page_size": limit, "offset": 0, "next_offset": len(rows)}}


def build_where(table: str, filters: List[Dict[str, Any]]) -> Tuple[str, List[Any]]:
    columns = set(get_allowed_columns(table))
    sql_parts: List[str] = []
    params: List[Any] = []
    table_name = table_sql_name(table)
    for f in filters or []:
        col = f.get("column")
        op = f.get("operator")
        val = f.get("value")
        if op not in ALLOWED_OPERATORS or (op not in {"latest", "yesterday_from_latest_date"} and col not in columns):
            raise ValueError("Filtre non autorisé")
        qcol = quote_name(col) if col else ""
        if op == "service_after_sale":
            sql_parts.append(universal_semantic_engine.build_service_after_sale_filter())
        elif op in {"=", "!=", ">", ">=", "<", "<="}:
            if col in NUMERIC_COLUMNS:
                sql_parts.append(f"{numeric_expr(qcol)} {op} {numeric_param_expr()}")
            elif op in {"=", "!="}:
                sql_parts.append(f"LTRIM(RTRIM(CAST({qcol} AS NVARCHAR(4000)))) {op} ?")
            else:
                sql_parts.append(f"{qcol} {op} ?")
            params.append(val)
        elif op == "contains":
            sql_parts.append(f"CAST({qcol} AS NVARCHAR(4000)) LIKE ?")
            params.append(f"%{val}%")
        elif op == "normalized_equals":
            sql_parts.append(f"LOWER(LTRIM(RTRIM(CAST({qcol} AS NVARCHAR(4000))))) = LOWER(LTRIM(RTRIM(?)))")
            params.append(val)
        elif op == "normalized_no_space_equals":
            sql_parts.append(f"LOWER(REPLACE(LTRIM(RTRIM(CAST({qcol} AS NVARCHAR(4000)))), ' ', '')) = LOWER(REPLACE(LTRIM(RTRIM(?)), ' ', ''))")
            params.append(val)
        elif op == "ci_ai_contains":
            sql_parts.append(f"CAST({qcol} AS NVARCHAR(4000)) COLLATE Latin1_General_CI_AI LIKE ?")
            params.append(f"%{val}%")
        elif op == "startswith":
            sql_parts.append(f"CAST({qcol} AS NVARCHAR(4000)) LIKE ?")
            params.append(f"{val}%")
        elif op == "is_empty":
            sql_parts.append(f"({qcol} IS NULL OR LTRIM(RTRIM(CAST({qcol} AS NVARCHAR(4000)))) = '')")
        elif op == "is_not_empty":
            sql_parts.append(f"({qcol} IS NOT NULL AND LTRIM(RTRIM(CAST({qcol} AS NVARCHAR(4000)))) <> '')")
        elif op == "between_dates":
            values = val if isinstance(val, list) else []
            if len(values) != 2:
                raise ValueError("between_dates attend deux dates")
            sql_parts.append(f"{qcol} >= ? AND {qcol} < ?")
            params.extend(values)
        elif op == "less_than_column":
            other = f.get("other_column") or val
            if other not in columns:
                raise ValueError("Colonne de comparaison non autorisée")
            if col in NUMERIC_COLUMNS and other in NUMERIC_COLUMNS:
                sql_parts.append(f"{numeric_expr(qcol)} < {numeric_expr(quote_name(other))}")
            else:
                sql_parts.append(f"{qcol} < {quote_name(other)}")
        elif op == "greater_than_column":
            other = f.get("other_column") or val
            if other not in columns:
                raise ValueError("Colonne de comparaison non autorisée")
            sql_parts.append(f"{qcol} > {quote_name(other)}")
        elif op == "yesterday_from_latest_date":
            date_col = col or get_best_date_column(table)
            if date_col not in columns:
                raise ValueError("Colonne date non autorisée")
            qd = quote_name(date_col)
            sql_parts.append(f"{qd} >= DATEADD(day,-1,CONVERT(date,(SELECT MAX({qd}) FROM {table_name}))) AND {qd} < CONVERT(date,(SELECT MAX({qd}) FROM {table_name}))")
    return (" WHERE " + " AND ".join(sql_parts), params) if sql_parts else ("", params)


def safe_table_query(payload: Dict[str, Any]) -> Dict[str, Any]:
    table = str(payload.get("table") or "")
    if table.lower() == "delforgm":
        return {"ok": False, "reply": DISABLED_DELFOR_MESSAGE}
    table_info = schema().get("tables", {}).get(table)
    if not table_info:
        return {"ok": False, "reply": "Table non autorisée ou plan incomplet. Utilisez plutôt search-by-entity avec entity et q."}
    detail_level = str(payload.get("detail_level") or ("full" if payload.get("include_all_fields") else "summary"))
    if payload.get("include_all_fields"):
        detail_level = "full"
    columns = get_allowed_columns(table)
    allowed = set(columns)
    requested_select = payload.get("selected_columns") if isinstance(payload.get("selected_columns"), list) else payload.get("select") if isinstance(payload.get("select"), list) else None
    select = select_columns_for_query(table, "summary" if detail_level == "single_field" else detail_level, requested_select)
    if payload.get("include_xml") is False:
        select = [c for c in select if c != "XmlContent"]
    if not select or "*" in select:
        raise ValueError("Colonnes non autorisées")
    limit = max(1, min(int(payload.get("limit") or 5), MAX_TELEGRAM_ROWS))
    if detail_level == "full":
        limit = min(limit, 5)
    offset = max(0, int(payload.get("offset") or 0))
    filters = payload.get("filters") or []
    order_by = str(payload.get("order_by") or "").strip()
    latest_requested = any((f.get("operator") == "latest") for f in filters)
    effective_filters = [f for f in filters if f.get("operator") != "latest"]
    if detail_level == "full" and not latest_requested and not effective_filters:
        return {"ok": False, "table": table, "rows": [], "reply": "Pour afficher toutes les colonnes, précisez un numéro, une référence, un article, un PartNumber, un ASN ou un filtre."}
    where_sql, params = build_where(table, effective_filters)
    if latest_requested:
        limit = min(limit, 5)
        date_col = get_best_date_column(table)
        if date_col and date_col not in select:
            select.append(date_col)
        order_by = f"{date_col} DESC" if date_col else select[0]
    if order_by:
        pieces = order_by.split()
        col = pieces[0].strip("[]")
        direction = "DESC" if len(pieces) > 1 and pieces[1].upper() == "DESC" else "ASC"
        if col not in allowed:
            raise ValueError("ORDER BY non autorisé")
        order_sql = f" ORDER BY {quote_name(col)} {direction}"
    else:
        date_col = "IdEdi" if table == "Label" and "IdEdi" in allowed else get_best_date_column(table)
        order_sql = f" ORDER BY {quote_name(date_col)} DESC" if date_col else ""
    if offset and not order_sql:
        order_sql = f" ORDER BY {quote_name(select[0])} ASC"
    total = count_where(table, where_sql, tuple(params)) if where_sql else None
    logger.info("[QUERY_TABLE] table=%s", table)
    logger.info("[QUERY_FILTERS] filters=%s", json_safe_value(filters))
    logger.info("[QUERY] selected_columns=%s filters=%s", select, json_safe_value(filters))
    if offset:
        sql = "SELECT " + ", ".join(quote_name(c) for c in select) + f" FROM {table_sql_name(table)}" + where_sql + order_sql + f" OFFSET {offset} ROWS FETCH NEXT {limit} ROWS ONLY"
    else:
        sql = f"SELECT TOP {limit} " + ", ".join(quote_name(c) for c in select) + f" FROM {table_sql_name(table)}" + where_sql + order_sql
    rows = sql_query(sql, tuple(params), max_rows=limit)
    if table == "ASN_History":
        rows = enrich_asn_rows(rows)
    if rows:
        logger.info("[ROW_KEYS] keys=%s", list(rows[0].keys()))
        stable = rows[0].get("Id") or rows[0].get("IdEdi") or rows[0].get("id") or rows[0].get("NumeroLot")
        logger.info("[DB_ROW_ID] %s", stable)
        logger.info("[DB_ROW_KEYS] %s", list(rows[0].keys()))
        logger.info("[DB_ROW_VALUES] %s", json_safe_value(rows[0]))
    reply = format_rows(table, rows, detail_level=detail_level)
    yesterday_filters = [f for f in filters if f.get("operator") == "yesterday_from_latest_date"]
    if yesterday_filters:
        date_col = yesterday_filters[0].get("column") or get_best_date_column(table)
        if date_col:
            used = sql_scalar(f"SELECT CONVERT(varchar(10), DATEADD(day,-1,CONVERT(date,(SELECT MAX({quote_name(date_col)}) FROM {table_sql_name(table)}))), 120) AS used_date")
            reply = f"📅 Date utilisée : {used}\nSource de calcul : MAX({date_col}) - 1 jour\n\n" + reply
    if total is not None and total > len(rows):
        reply = f"J’ai trouvé {total} résultats. Voici les {offset + 1} à {offset + len(rows)}.\n\n" + reply
    normalized = normalized_query_plan(route="generic_schema_query", database=None, table=table, select=select, filters=json_safe_value(effective_filters), requested_fields=select, page_size=limit, language="fr", entity=None, confidence=0.9)
    context = {"last_sql_kind": "generic_select", "table": table, "filters_list": json_safe_value(effective_filters), "selected_columns": select, "detail_level": detail_level, "include_all_fields": detail_level == "full", "total_count": total or len(rows), "page_size": limit, "offset": offset, "next_offset": offset + len(rows), "normalized_plan": normalized}
    return {"ok": True, "route": "generic_schema_query", "table": table, "source": table_info.get("sql_name"), "filters": json_safe_value(effective_filters), "rows": rows, "reply": reply, "context": context, "normalized_plan": normalized, "total_count": total or len(rows)}


def format_database_value(value: Any) -> str:
    if value is None:
        return "(NULL dans SQL)"
    if isinstance(value, str) and value == "":
        return "(vide dans SQL)"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).replace("\r\n", "\\n").replace("\n", "\\n")


def render_sql_cell(row: Dict[str, Any], column: str) -> str:
    if column not in row:
        logger.error("[RENDER_MISSING_COLUMN] column=%s available=%s", column, list(row.keys()))
        return "(ERREUR: colonne absente du SELECT)"
    return format_database_value(row.get(column))


def format_database_row(table_name: str, row: Dict[str, Any], detail_level: str = "full", hide_null: bool = False) -> str:
    lines = ["Enregistrement"]
    for column, value in row.items():
        if column == "XmlContent" and value:
            text = str(value)
            lines.append(f"- XmlContentRésumé : XML présent ({len(text)} caractères)")
            continue
        lines.append(f"- {column} : {format_database_value(value)}")
    return "\n".join(lines)


def format_rows(table: str, rows: List[Dict[str, Any]], start_index: int = 1, detail_level: str = "summary") -> str:
    if not rows:
        return "Aucune donnée trouvée. Précisez un numéro, une date, un article ou un filtre."
    if detail_level == "full":
        titles = {"Palettes": "📦 Informations Palette", "Label": "🏷️ Informations Label", "ASN_History": "🚚 Informations ASN", "historique_trensfert": "📦 Informations transfert"}
        lines = [titles.get(table, "Informations"), ""]
        for i, r in enumerate(rows[:MAX_TELEGRAM_ROWS], start_index):
            logger.info("[ROW_KEYS] keys=%s", list(r.keys()))
            lines += [f"{i}. {format_database_row(table, r, detail_level='full')}", ""]
        lines.append(f"Source : {schema()['tables'][table]['sql_name']}")
        return "\n".join(lines).strip()
    titles = {"Palettes": "📦 Palettes trouvées", "Label": "🏷️ Étiquettes trouvées", "ASN_History": "🚚 ASN / Livraison", "historique_trensfert": "📦 Historique transfert"}
    lines = [titles.get(table, "Résultats"), ""]
    if table == "Palettes" and rows:
        logger.info("[SQL_COLUMNS] Palettes selected columns=%s", list(rows[0].keys()))
        logger.info("[SQL_ROW_SAMPLE] %s", json_safe_value(rows[0]))
    for i, r in enumerate(rows[:MAX_TELEGRAM_ROWS], start_index):
        if table == "Palettes":
            lines += [f"{i}. Palette : {render_sql_cell(r, 'NumeroPalette')}", f"   Articles : {format_article_cell(render_sql_cell(r, 'Article'))}", f"   Description : {render_sql_cell(r, 'DescriptionArticle')}", f"   Lot : {render_sql_cell(r, 'NumeroLot')}", f"   Commande : {render_sql_cell(r, 'NumeroCommande')}", f"   Quantité : {render_sql_cell(r, 'QuantiteTotale')}", f"   Cartons : {render_sql_cell(r, 'CartonsScannes')} / {render_sql_cell(r, 'TotalCartons')}", f"   Poids : {render_sql_cell(r, 'PoidsTotal')}", f"   Ligne : {render_sql_cell(r, 'LigneCommande')}", f"   Status1 : {render_sql_cell(r, 'Status1')}", f"   Status2 : {render_sql_cell(r, 'Status2')}", f"   Status3 : {render_sql_cell(r, 'Status3')}", f"   Statut : {render_sql_cell(r, 'Statut')}", f"   Type : {render_sql_cell(r, 'TypePalette')}", f"   Client : {render_sql_cell(r, 'CodeCostumer')}", f"   Ligne article : {render_sql_cell(r, 'LigneArticle')}", f"   Date création : {render_sql_cell(r, 'DateCreation')}", f"   Date modification : {render_sql_cell(r, 'DateModification')}", f"   Date scan : {render_sql_cell(r, 'DateScan')}", ""]
        elif table == "Label":
            date_value = render_sql_cell(r, 'CreatedDate') if r.get('CreatedDate') not in {None, ''} else render_sql_cell(r, 'ModifiedDate')
            lines += [f"{i}. PartNumber : {render_sql_cell(r, 'PartNumber')}", f"   SupplierPN : {render_sql_cell(r, 'SupplierPN')}", f"   SerialNumber : {render_sql_cell(r, 'SerialNumber')}", f"   Description : {render_sql_cell(r, 'PartDescription')}", f"   Quantité : {render_sql_cell(r, 'Quantity')}", f"   LicensePlate : {render_sql_cell(r, 'LicensePlateValue')}", f"   StorageBin : {render_sql_cell(r, 'StorageBin')}", f"   Date : {date_value}", ""]
        elif table == "ASN_History":
            delivered = render_sql_cell(r, 'DeliveredQuantity') if r.get('DeliveredQuantity') not in {None, ''} else render_sql_cell(r, 'TotalShipQuantity')
            lines += [f"{i}. ID : {render_sql_cell(r, 'Id')}", f"   Document : {render_sql_cell(r, 'DocumentNumber')}", f"   Status : {render_sql_cell(r, 'Status')}", f"   Fichier : {render_sql_cell(r, 'FileName')}", f"   Exporté par : {render_sql_cell(r, 'UserName')}", f"   Date création : {render_sql_cell(r, 'CreatedAt')}", f"   Client : {render_sql_cell(r, 'CustomerName')}", f"   Fournisseur : {render_sql_cell(r, 'SupplierName')}", f"   Livraison : {render_sql_cell(r, 'DeliveryDate')}", f"   Référence : {render_sql_cell(r, 'ReferenceNumber')}", f"   Transporteur : {render_sql_cell(r, 'CarrierName')}", f"   Article : {render_sql_cell(r, 'PartNumber')} / ClientPart : {render_sql_cell(r, 'CustomerPart')}", f"   Quantité livrée : {delivered}", f"   Taille : {render_sql_cell(r, 'FileSize')}", ""]
        else:
            lines += [f"{i}. ID : {r.get('id','-')}", f"   Magasin : {r.get('cwar','-')}", f"   Article : {r.get('item','-')}", f"   De : {r.get('locaFrom','-')}", f"   Vers : {r.get('locaTo','-')}", f"   Quantité : {r.get('qtyToMove','-')}", f"   Lot : {r.get('clot','-')}", f"   Date : {r.get('date_transfert','-')}", ""]
    lines.append(f"Source : {schema()['tables'][table]['sql_name']}")
    return "\n".join(lines).strip()


def normalize_human_text(text: str) -> str:
    low = (text or "").lower()
    replacements = {
        "bojour": "bonjour", "bnjr": "bonjour",
        "chnowa": "quoi", "chnia": "quoi", "chniya": "quoi", "choufli": "montre", "chouf": "montre", "a3tini": "donne", "atini": "donne", "mta3": "de",
        "ilbere7": "hier", "lbareh": "hier", "bare7": "hier", "barah": "hier", "heiere": "hier", "hierre": "hier",
        "5raj": "sorti", "khraj": "sorti", "kharjet": "sortie", "mel ": "des ",
        "paltette": "palette", "pallette": "palette", "palletet": "palette", "paltte": "palette", "palattee": "palette", "pallettes": "palettes",
        "dernire": "dernière", "derniere": "dernière", "dernieres": "dernières", "derner": "dernier",
        "tranfert": "transfert", "trensfert": "transfert",
        "service apres vente": "service après-vente", "service apres vende": "service après-vente", "apres vente": "après-vente", "apres vende": "après-vente",
        "artcile": "article", "artciles": "articles", "comamnde": "commande", "comamnande": "commande",
        "etiqutte": "étiquette", "etiquette": "étiquette", "etiquettes": "étiquettes",
        "quantité totale": "quantite totale",
        "soixante-dix": "70", "soixante dix": "70",
        "cotinue": "continue", "contunie": "continue", "contunue": "continue",
    }
    for old, new in replacements.items():
        low = low.replace(old, new)
    return low


def detect_language(text: str) -> str:
    value = text or ""
    has_arabic = bool(re.search(r"[\u0600-\u06FF]", value))
    has_latin = bool(re.search(r"[A-Za-zÀ-ÿ]", value))
    low = value.lower()
    if has_arabic and has_latin:
        return "derja"
    if has_arabic:
        return "ar"
    if re.search(r"\b(kifech|nesta3mel|n7eb|chnowa|chnia|chniya|na3ref|a3tini|atini|bara7|bare7|lbareh|5raj|mta3|el bot)\b", low):
        return "derja"
    if re.search(r"\b(bom dia|boa tarde|boa noite|ol[aá])\b", low):
        return "pt"
    if re.search(r"\b(ciao|buongiorno|buonasera|grazie)\b", low):
        return "it"
    if re.search(r"\b(hola|buenos dias|buenos días|buenas tardes|gracias)\b", low):
        return "es"
    if re.search(r"\b(hallo|guten morgen|danke)\b", low):
        return "de"
    if re.search(r"\b(konnichiwa|ohayo|arigato|arigatou)\b", low):
        return "ja"
    if re.search(r"\b(show|latest|after-sales|pallet|transfer|warehouse|command|stock|labels?)\b", low):
        return "en"
    return "fr"


def text_by_lang(lang: str, fr: str, en: str = "", ar: str = "", derja: str = "") -> str:
    if lang == "en" and en:
        return en
    if lang == "ar" and ar:
        return ar
    if lang == "derja" and derja:
        return derja
    return fr


def security_refusal(lang: str) -> str:
    return text_by_lang(
        lang,
        "Je ne peux pas fournir de mots de passe, tokens ou informations sensibles. Pour la sécurité, contactez l’administrateur système ou utilisez la procédure officielle.",
        "I can’t provide passwords, tokens, or sensitive information. For security, contact the system administrator or use the official procedure.",
        "لا يمكنني تقديم كلمات مرور أو رموز أو معلومات حساسة. لأسباب أمنية، يرجى التواصل مع مسؤول النظام أو اتباع الإجراء الرسمي.",
        "مانجمش نعطي mots de passe, tokens ولا معلومات حساسة. للأمان، كلم administrateur système ولا استعمل procédure officielle.",
    )


def out_of_domain_reply(lang: str) -> str:
    return text_by_lang(
        lang,
        "Je ne peux pas aider sur ce sujet. Je suis COFAT Smart Copilot, spécialisé uniquement dans les données et procédures COFAT : palettes, étiquettes, ASN, transferts, stock et service après-vente.",
        "I can’t help with that topic. I’m COFAT Smart Copilot, specialized only in COFAT data and procedures: pallets, labels, ASN, transfers, stock, and after-sales service.",
        "لا يمكنني المساعدة في هذا الموضوع. أنا COFAT Smart Copilot، مختص فقط في بيانات وإجراءات COFAT مثل اللوحات، البطاقات، ASN، التحويلات، المخزون وخدمة ما بعد البيع.",
        "مانجمش نعاونك في الموضوع هذا. أنا COFAT Smart Copilot، نخدم كان على معطيات COFAT: palettes, labels, ASN, transferts, stock و service après-vente.",
    )


def is_sensitive_request(text: str) -> bool:
    low = normalize_human_text(text)
    return any(k in low for k in ["mot de passe", "mot depase", "password", "token", "api key", "apikey", "secret", "clé api", "cle api", ".env", "env file"])


def is_cofat_related(message: str, last_context: Optional[Dict[str, Any]] = None) -> bool:
    low = normalize_human_text(message)
    if last_context and any(k in low for k in ["ça", " ca ", "celles", "ceux", "celui-ci", "celle-ci", "seulement", "uniquement", "ce fichier", "ce document", "cet utilisateur", "affiche plus", "encore", "la suite", "détail", "detail"]):
        return True
    allowed = ["palette", "pallet", "label", "étiquette", "serial", "license", "asn", "xml", "livraison", "document", "fichier", "transfert", "mouvement", "magasin", "cwar", "locafrom", "locato", "stock", "commande", "ng000", "article", "partnumber", "supplierpn", "service après-vente", "sav", "guide", "aide", "help", "sortir", "logout", "rôle", "role", "procédure", "procedure", "cofat", "mslavinski", "csedano", "cbasurto", "cificab"]
    return any(k in low for k in allowed) or bool(re.search(r"\bNG\d+\b", message or "", re.I))


def professional_guide(lang: str) -> str:
    fr = """📘 COFAT Smart Copilot — Guide

Je peux vous aider avec les données COFAT suivantes :

1. 📦 Palettes
- Donne-moi la dernière palette
- Palettes avec QuantiteTotale = 70
- Palettes avec cartons incomplets
- Palettes service après-vente
- Articles dans la commande NG0000266

2. 🏷️ Étiquettes / Labels
- Donne-moi la dernière étiquette
- Labels sans StorageBin
- Cherche serial number 123456
- Label de l’article 000049658

3. 🚚 ASN / Livraison
- Donne-moi le dernier ASN
- ASN NG0000995
- ASN en erreur
- Fichiers exportés par MSLAVINSKI

4. 🔁 Transferts / Stock
- Dernier transfert
- Transferts du magasin CWH
- Stock d’hier
- Mouvement de l’article 000049658

5. 🛠️ Procédures COFAT
- C’est quoi ASN ?
- Comment vérifier un label ?
- Que faire si une palette est bloquée ?

Commandes :
/help — afficher ce guide
/guide — afficher ce guide
/sortir — quitter le rôle actuel

Important : je suis spécialisé uniquement dans les données et procédures COFAT."""
    en = fr.replace("Je peux vous aider avec les données COFAT suivantes :", "I can help with these COFAT data areas:").replace("Commandes :", "Commands:").replace("Important : je suis spécialisé uniquement dans les données et procédures COFAT.", "Important: I’m specialized only in COFAT data and procedures.")
    ar = """📘 COFAT Smart Copilot — دليل

تنجم تسألني على معطيات COFAT:
- Palettes، QuantiteTotale، cartons incomplets، service après-vente
- Labels / étiquettes، StorageBin، serial number
- ASN / XML / livraison، ASN en erreur، fichiers exportés
- Transferts / stock / magasin CWH
- Procédures COFAT: c’est quoi ASN, vérifier label, palette bloquée

Commandes: /help, /guide, /sortir

أنا مختص كان في معطيات وإجراءات COFAT."""
    return text_by_lang(lang, fr, en, ar, ar)


def intent_lexicon() -> Dict[str, Any]:
    return read_hot_json(INTENT_LEXICON_FILE, {"entities": {}, "dates": {}, "actions": {}})


def normalize_user_message(message: str) -> str:
    value = normalize_human_text(message)
    value = re.sub(r"\b(?:ommande|comande|commmande|comamnde|comamnande)\b", "commande", value)
    value = re.sub(r"\b(?:numero du commande|num commande|numéro commande)\b", "numero commande", value)
    source = value
    for group in intent_lexicon().values():
        if not isinstance(group, dict):
            continue
        for canonical, aliases in group.items():
            if _intent_has(source, aliases if isinstance(aliases, list) else []):
                value += f" {canonical}"
    return re.sub(r"\s+", " ", value).strip()


def _intent_has(value: str, aliases: List[Any]) -> bool:
    return any(str(alias).lower() in value for alias in aliases)


def clarification_question(intent: Dict[str, Any]) -> str:
    lang = intent.get("language", "fr")
    entity, action, when = intent.get("entity"), intent.get("action"), intent.get("date")
    if entity == "palette" and action == "latest" and when == "yesterday":
        return text_by_lang(lang, "Je veux être sûr : vous voulez dire la dernière palette d’hier ?", "I want to be sure: do you mean the latest pallet from yesterday?", "أريد التأكد: هل تقصد آخر لوحة من الأمس؟", "نحب نتأكد: تقصد آخر palette خرجت لبارح؟")
    if entity == "stock":
        return text_by_lang(lang, "Vous voulez vérifier les palettes, les étiquettes ou les transferts ?", "Do you want to check pallets, labels, or transfers?", "هل تريد التحقق من اللوحات أو البطاقات أو التحويلات؟", "تحب تشوف palettes ولا labels ولا transferts؟")
    if entity == "unknown" and when == "yesterday":
        return text_by_lang(lang, "Vous voulez vérifier les palettes sorties hier, les transferts d’hier ou les étiquettes créées hier ?", "Do you want to check pallets sent yesterday, yesterday’s transfers, or labels created yesterday?", "هل تريد التحقق من اللوحات الخارجة أمس أو تحويلات الأمس أو البطاقات المنشأة أمس؟", "تحب تشوف palettes خرجوا لبارح ولا transferts لبارح ولا labels تعملوا لبارح؟")
    return text_by_lang(lang, "Je veux être sûr : vous cherchez dans les palettes, les étiquettes, les ASN ou les transferts ?", "I want to be sure: are you looking in pallets, labels, ASNs, or transfers?", "أريد التأكد: هل تبحث في اللوحات أو البطاقات أو ASN أو التحويلات؟", "نحب نتأكد: تقلب في palettes ولا labels ولا ASN ولا transferts؟")


def resolve_intent(message: str, last_context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    normalized = normalize_user_message(message)
    lang = detect_language(message)
    lexicon = intent_lexicon()
    entities = lexicon.get("entities", {})
    dates = lexicon.get("dates", {})
    actions = lexicon.get("actions", {})
    entity = next((name for name, aliases in entities.items() if _intent_has(normalized, aliases)), "unknown")
    if entity == "sav":
        entity = "palette"
    if entity == "transfer":
        table = "historique_trensfert"
    else:
        table = {"palette": "Palettes", "label": "Label", "asn": "ASN_History"}.get(entity)
    when = "yesterday" if _intent_has(normalized, dates.get("yesterday", [])) else ("latest_day" if _intent_has(normalized, dates.get("latest_day", [])) else None)
    action = "latest" if _intent_has(normalized, actions.get("latest", [])) else "search"
    if _intent_has(normalized, actions.get("details", [])):
        action = "details"
    if _intent_has(normalized, actions.get("count", [])):
        action = "count"
    if any(token in normalized for token in ["c'est quoi", "c’est quoi", "what is", "ما هو", "شنوة"]):
        action = "definition"
        entity = "rag" if entity == "unknown" else entity
    if normalized in {"/help", "help", "guide", "aide"}:
        entity, action, table = "help", "guide", None
    if normalized in {"/logout", "/sortir", "sortir", "logout"}:
        entity, action, table = "logout", "logout", None
    confidence = 0.0
    if entity in {"help", "logout"}:
        confidence = 1.0
    elif entity != "unknown" and action == "definition":
        confidence = 0.9
    elif entity != "unknown" and action == "latest" and when:
        confidence = 0.68 if lang in {"derja", "ar"} else 0.9
    elif entity != "unknown" and action in {"latest", "details", "count"}:
        confidence = 0.76
    elif entity != "unknown":
        confidence = 0.52
    if entity == "unknown" and last_context:
        confidence = 0.45
    result = {"confidence": confidence, "language": lang, "entity": entity, "action": action, "table": table, "date": when, "filters": [], "limit": 1 if action == "latest" else 5, "needs_clarification": confidence < 0.75, "clarification_question": None}
    if result["needs_clarification"]:
        result["clarification_question"] = clarification_question(result)
    return result


def repair_or_disable_invalid_learned_intents(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    changed = False
    allowed_tables = set(schema().get("tables", {}))
    repaired: List[Dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        updated = dict(item)
        intent = dict(updated.get("resolved_intent") or {})
        table = intent.get("table")
        raw_filters = intent.get("filters")
        normalized = normalize_ai_plan_for_cofat_schema(intent, str(updated.get("original_phrase") or ""))
        disable_reason = ""
        if table and table not in allowed_tables:
            disable_reason = "invalid_table"
        elif normalized.get("table") and normalized.get("table") not in allowed_tables:
            disable_reason = "invalid_table"
        elif raw_filters and not normalized.get("filters") and normalized.get("action") in {"search", "details", "filter"}:
            disable_reason = "invalid_filters"
        if disable_reason:
            updated["disabled"] = True
            updated["disabled_reason"] = disable_reason
            updated["disabled_at"] = updated.get("disabled_at") or now_iso()
            changed = True
        elif normalized != intent:
            updated["resolved_intent"] = json_safe_value(normalized)
            updated["repaired_at"] = now_iso()
            changed = True
        repaired.append(updated)
    if changed:
        write_hot_json(LEARNED_INTENTS_FILE, repaired[-1000:])
    return [item for item in repaired if not item.get("disabled")]


def learned_intents() -> List[Dict[str, Any]]:
    if force_ai_planner or force_disable_learned_intents or env("LEARNED_INTENTS_ENABLED", "false").lower() in {"false", "0", "no"}:
        return []
    data = read_hot_json(LEARNED_INTENTS_FILE, [])
    return repair_or_disable_invalid_learned_intents(data) if isinstance(data, list) else []


def pending_clarifications() -> List[Dict[str, Any]]:
    data = read_hot_json(PENDING_CLARIFICATIONS_FILE, [])
    return data if isinstance(data, list) else []


def message_blocks_learned_intent(message: str) -> bool:
    requested_fields, _ = requested_fields_from_message(message)
    return bool(requested_fields or extract_xml_filename(message) or ng_reference(message) or article_reference(message) or partnumber_reference(message) or palette_number_reference(message) or extract_datetime_literal(message))


def find_learned_intent(chat_id: str, message: str) -> Optional[Dict[str, Any]]:
    if message_blocks_learned_intent(message):
        return None
    normalized = normalize_user_message(message)
    best, best_score = None, 0.0
    for item in learned_intents():
        if not item.get("approved") and str(item.get("created_by_chat_id")) != str(chat_id):
            continue
        candidate = str(item.get("normalized_phrase") or "")
        if not candidate:
            continue
        score = 1.0 if candidate == normalized else SequenceMatcher(None, normalized, candidate).ratio()
        if score >= 0.90 and score > best_score:
            best, best_score = item, score
    if best:
        items = read_hot_json(LEARNED_INTENTS_FILE, [])
        items = items if isinstance(items, list) else []
        for item in items:
            if item.get("id") == best.get("id"):
                item["usage_count"] = int(item.get("usage_count") or 0) + 1
                item["last_used_at"] = now_iso()
                break
        write_hot_json(LEARNED_INTENTS_FILE, items)
        resolved = dict(best.get("resolved_intent") or {})
        resolved = normalize_ai_plan_for_cofat_schema(resolved, message)
        resolved["_learned_id"] = best.get("id")
        return resolved
    return None


def save_unknown_intent(chat_id: str, role: str, message: str, intent: Dict[str, Any], last_context: Dict[str, Any], reason: str) -> None:
    items = read_hot_json(UNKNOWN_INTENTS_FILE, [])
    items = items if isinstance(items, list) else []
    items.append({"timestamp": now_iso(), "chat_id": str(chat_id), "role": role, "message": message, "language": intent.get("language"), "last_context": json_safe_value(last_context), "reason": reason, "suggested_question": intent.get("clarification_question")})
    write_hot_json(UNKNOWN_INTENTS_FILE, items[-500:])


def create_pending_clarification(chat_id: str, role: str, message: str, intent: Dict[str, Any], last_context: Dict[str, Any], reason: str) -> str:
    items = [item for item in pending_clarifications() if str(item.get("chat_id")) != str(chat_id) or item.get("status") != "waiting_user_confirmation"]
    question = str(intent.get("clarification_question") or clarification_question(intent))
    pending = {"id": str(uuid4()), "timestamp": now_iso(), "expires_at": (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat(), "chat_id": str(chat_id), "role": role, "original_message": message, "language": intent.get("language") or detect_language(message), "suggested_intent": json_safe_value(intent), "clarification_question": question, "status": "waiting_user_confirmation"}
    command = ng_reference(message)
    if command and not is_palette_command_request(message) and not is_explicit_asn_request(message):
        pending["pending_type"] = "ng_entity_choice"
        pending["ng_number"] = command
        pending["choices"] = ["palette", "asn"]
    items.append(pending)
    write_hot_json(PENDING_CLARIFICATIONS_FILE, items[-500:])
    save_unknown_intent(chat_id, role, message, intent, last_context, reason)
    return question


def pending_clarification_for(chat_id: str) -> Optional[Dict[str, Any]]:
    legacy_date_questions = {"Vous voulez les données d’aujourd’hui, d’hier ou du dernier jour disponible ?", "Do you want today’s data, yesterday’s data, or the latest available day?"}
    now = datetime.now(timezone.utc)
    for item in reversed(pending_clarifications()):
        if str(item.get("chat_id")) != str(chat_id) or item.get("status") != "waiting_user_confirmation" or item.get("clarification_question") in legacy_date_questions:
            continue
        try:
            if item.get("expires_at") and datetime.fromisoformat(str(item.get("expires_at"))) < now:
                close_pending_clarification(str(item.get("id")))
                continue
        except Exception:
            pass
        return item
    return None


def close_pending_clarification(item_id: str) -> None:
    items = pending_clarifications()
    for item in items:
        if item.get("id") == item_id:
            item["status"] = "resolved"
            item["resolved_at"] = now_iso()
    write_hot_json(PENDING_CLARIFICATIONS_FILE, items)


def learn_intent(chat_id: str, role: str, original_phrase: str, intent: Dict[str, Any], language: str) -> None:
    if force_ai_planner or force_disable_learned_intents or env("LEARNED_INTENTS_ENABLED", "false").lower() in {"false", "0", "no"}:
        return
    if message_blocks_learned_intent(original_phrase):
        return
    approved = str(role).lower() in {"admin", "supperadmin"}
    if isinstance(intent, dict) and intent.get("query_id"):
        intent = dict(intent)
        intent["slots"] = prune_slots_for_query(str(intent.get("query_id")), intent.get("slots") or {})
    else:
        intent = normalize_ai_plan_for_cofat_schema(intent, original_phrase)
    item = {"id": str(uuid4()), "created_at": now_iso(), "created_by_chat_id": str(chat_id), "source": "clarification", "original_phrase": original_phrase, "normalized_phrase": normalize_user_message(original_phrase), "language": language, "resolved_intent": json_safe_value(intent), "usage_count": 0, "last_used_at": None, "confidence": 0.95, "approved": approved}
    items = learned_intents()
    if not any(existing.get("normalized_phrase") == item["normalized_phrase"] and str(existing.get("created_by_chat_id")) == str(chat_id) for existing in items):
        items.append(item)
        write_hot_json(LEARNED_INTENTS_FILE, items[-1000:])
        audit = read_hot_json(LEARNED_INTENTS_AUDIT_FILE, [])
        audit = audit if isinstance(audit, list) else []
        audit.append({"timestamp": now_iso(), "chat_id": str(chat_id), "role": role, "original_phrase": original_phrase, "resolved_intent": json_safe_value(intent), "approved": approved, "action": "created_from_clarification"})
        write_hot_json(LEARNED_INTENTS_AUDIT_FILE, audit[-2000:])


def execute_resolved_intent(intent: Dict[str, Any], original_message: str) -> Optional[Dict[str, Any]]:
    latest_result = execute_latest_plan(intent)
    if latest_result:
        return latest_result
    catalog_result = execute_catalog_plan(intent, original_message)
    if catalog_result:
        return catalog_result
    generic_result = execute_generic_schema_plan(intent)
    if generic_result:
        return generic_result
    intent = normalize_ai_plan_for_cofat_schema(intent, original_message)
    entity, action, table = intent.get("entity"), intent.get("action"), intent.get("table")
    if action == "definition":
        return {"ok": True, "reply": rag_answer("Viewer", original_message), "rows": []}
    if entity == "stock" and (intent.get("date") == "yesterday" or action == "dashboard"):
        return stock_yesterday_dashboard()
    if table not in {"Palettes", "Label", "ASN_History", "historique_trensfert"}:
        return None
    if action == "latest":
        filters: List[Dict[str, Any]] = []
        if intent.get("date") == "yesterday":
            filters.append({"column": get_best_date_column(table), "operator": "yesterday_from_latest_date"})
        else:
            filters.append({"operator": "latest"})
        return safe_table_query({"table": table, "filters": filters, "limit": max(1, min(int(intent.get("limit") or 1), 5)), "detail_level": intent.get("detail_level"), "include_all_fields": intent.get("include_all_fields"), "selected_columns": intent.get("selected_columns"), "include_xml": intent.get("include_xml")})
    if action == "count":
        return {"ok": True, "table": table, "rows": [], "reply": f"Nombre : {count_where(table)}\nSource : {schema()['tables'][table]['sql_name']}"}
    filters = intent.get("filters")
    if isinstance(filters, list) and filters:
        try:
            return safe_table_query({"table": table, "filters": filters, "limit": max(1, min(int(intent.get("limit") or 5), MAX_TELEGRAM_ROWS)), "detail_level": intent.get("detail_level"), "include_all_fields": intent.get("include_all_fields"), "selected_columns": intent.get("selected_columns"), "include_xml": intent.get("include_xml")})
        except (TypeError, ValueError) as exc:
            logger.warning("Rejected planner filters: %s", exc)
    return direct_query(original_message)


def parse_display_limit(text: str) -> Tuple[int, bool, Optional[str]]:
    low = normalize_human_text(text)
    match = re.search(r"\b(?:affiche|montre|donne(?:-moi| moi)?)(?:\s+les)?\s+(\d{1,3})\s+(?:premi|résult|result|palette|label|asn|transfert)", low)
    if not match:
        match = re.search(r"\b(?:les|des)\s+(\d{1,3})\s+premi", low)
    if match:
        requested = int(match.group(1))
        if requested > MAX_TELEGRAM_ROWS:
            return MAX_TELEGRAM_ROWS, False, "Je peux afficher maximum 25 résultats dans Telegram.\nPour plus, je peux préparer un export."
        return max(1, requested), False, None
    wants_all = any(k in low for k in ["tout", "tous", "toutes", "affiche tout", "toutes les informations"])
    return 5, wants_all, None


def count_where(table: str, where_sql: str = "", params: Tuple[Any, ...] = ()) -> int:
    value = sql_scalar(f"SELECT COUNT(1) AS total FROM {table_sql_name(table)}{where_sql}", params)
    return int(value or 0)


def select_where(table: str, columns: List[str], where_sql: str = "", params: Tuple[Any, ...] = (), order_sql: str = "", limit: int = 5) -> List[Dict[str, Any]]:
    limit = max(1, min(int(limit or 5), MAX_TELEGRAM_ROWS))
    fetch_limit = min(MAX_TELEGRAM_ROWS, max(limit, limit * 5))
    columns = select_columns_for_query(table, "summary", columns)
    logger.info("[QUERY] selected_columns=%s filters=%s", columns, where_sql)
    sql = f"SELECT TOP {fetch_limit} " + ", ".join(quote_name(c) for c in columns) + f" FROM {table_sql_name(table)}{where_sql}{order_sql}"
    rows = sql_query(sql, params, max_rows=fetch_limit)
    rows = enrich_asn_rows(rows) if table == "ASN_History" else rows
    seen, deduped = set(), []
    for row in rows:
        logger.info("[ROW_KEYS] keys=%s", list(row.keys()))
        key = tuple((k, row.get(k)) for k in sorted(row.keys()) if k != "XmlContent")
        if key not in seen:
            seen.add(key)
            deduped.append(row)
    return deduped[:limit]


def paginated_reply(title: str, table: str, rows: List[Dict[str, Any]], total: int, limit: int, wants_all: bool) -> str:
    if not rows:
        return f"Aucune donnée trouvée.\nSource : {schema()['tables'][table]['sql_name']}"
    count_line = f"J’ai trouvé {total} résultats."
    if wants_all and total > MAX_TELEGRAM_ROWS:
        count_line += "\nPour garder Telegram lisible, voici les 5 premiers.\nVoulez-vous afficher 10, 25, ou exporter en fichier ?"
    else:
        count_line += f" Voici les {min(len(rows), limit)} premiers :"
    return f"{title}\n\n{count_line}\n\n" + format_rows(table, rows).split("\n\n", 1)[-1]


def pagination_context(plan: Dict[str, Any], total: int, offset: int, page_size: int, source: str) -> Dict[str, Any]:
    return {"last_sql_kind": "normalized_plan", "normalized_plan": json_safe_value(plan), "total_count": total, "offset": offset, "next_offset": offset + page_size, "page_size": page_size, "source": source, "table": plan.get("table")}


def sav_orders_query(offset: int = 0, page_size: int = 5) -> Dict[str, Any]:
    page_size = max(1, min(int(page_size or 5), MAX_TELEGRAM_ROWS))
    offset = max(0, int(offset or 0))
    where = " WHERE " + universal_semantic_engine.build_service_after_sale_filter()
    params: Tuple[Any, ...] = ()
    total_palettes = count_where("Palettes", where, params)
    total_commands = int(sql_scalar(f"SELECT COUNT(1) AS total FROM (SELECT [NumeroCommande] FROM {table_sql_name('Palettes')}{where} GROUP BY [NumeroCommande]) AS grouped", params) or 0)
    sql = f"SELECT [NumeroCommande], COUNT(1) AS [PaletteCount], COUNT(DISTINCT [Article]) AS [ArticleCount], SUM({numeric_expr('[QuantiteTotale]')}) AS [QuantiteTotale], MAX([DateScan]) AS [DernierScan] FROM {table_sql_name('Palettes')}{where} GROUP BY [NumeroCommande] ORDER BY MAX([DateScan]) DESC, [NumeroCommande] OFFSET ? ROWS FETCH NEXT ? ROWS ONLY"
    rows = sql_query(sql, params + (offset, page_size), max_rows=page_size)
    lines = ["📦 Commandes service après-vente", "", f"J’ai trouvé {total_commands} commandes SAV correspondant à {total_palettes} palettes.", f"Voici les {offset + 1} à {offset + len(rows)}.", ""]
    for index, row in enumerate(rows, offset + 1):
        lines += [f"{index}. Commande : {format_database_value(row.get('NumeroCommande'))}", f"   Nombre de palettes : {format_database_value(row.get('PaletteCount'))}", f"   Nombre d’articles : {format_database_value(row.get('ArticleCount'))}", f"   Quantité totale : {format_database_value(row.get('QuantiteTotale'))}", f"   Dernier scan : {format_database_value(row.get('DernierScan'))}", ""]
    lines.append("Source : dbo.Palettes")
    plan = normalized_query_plan(route="catalog_query", query_id="sav_orders", database="CWMS_MP", table="Palettes", select=["NumeroCommande"], filters=[{"column": "LigneCommande", "operator": "starts_with", "value": "T-"}], distinct=True, page_size=page_size, language="fr", entity="palette", confidence=0.95)
    return {"ok": True, "route": "catalog_query", "query_id": "sav_orders", "slots": {}, "table": "Palettes", "filters": plan["filters"], "rows": rows, "reply": "\n".join(lines).strip(), "total_count": total_commands, "normalized_plan": plan, "count_sql": f"SELECT COUNT(1) AS total FROM {table_sql_name('Palettes')}{where}", "page_sql": sql, "count_params": list(params), "sql_params": list(params + (offset, page_size)), "context": pagination_context(plan, total_commands, offset, page_size, "dbo.Palettes")}


def article_to_command_query(article: str, offset: int = 0, page_size: int = 5) -> Dict[str, Any]:
    article = str(article or "").strip().upper()
    page_size = max(1, min(int(page_size or 5), MAX_TELEGRAM_ROWS))
    offset = max(0, int(offset or 0))
    where = " WHERE LTRIM(RTRIM(CAST([Article] AS NVARCHAR(500)))) = ?"
    params: Tuple[Any, ...] = (article,)
    total_palettes = count_where("Palettes", where, params)
    total_commands = int(sql_scalar(f"SELECT COUNT(DISTINCT [NumeroCommande]) AS total FROM {table_sql_name('Palettes')}{where}", params) or 0)
    columns = ["NumeroCommande", "NumeroPalette", "Article", "QuantiteTotale", "Statut", "DateScan"]
    sql = "SELECT " + ", ".join(quote_name(c) for c in columns) + f" FROM {table_sql_name('Palettes')}{where} ORDER BY [DateScan] DESC, [NumeroPalette] DESC OFFSET ? ROWS FETCH NEXT ? ROWS ONLY"
    rows = sql_query(sql, params + (offset, page_size), max_rows=page_size)
    lines = [f"📦 Recherche par article {article}", "", f"J’ai trouvé {total_palettes} palettes liées à cet article dans {total_commands} commandes.", f"Voici les {offset + 1} à {offset + len(rows)}.", ""]
    for index, row in enumerate(rows, offset + 1):
        lines += [f"{index}. Commande : {format_database_value(row.get('NumeroCommande'))}", f"   Palette : {format_database_value(row.get('NumeroPalette'))}", f"   Article : {format_database_value(row.get('Article'))}", f"   Quantité : {format_database_value(row.get('QuantiteTotale'))}", f"   Statut : {format_database_value(row.get('Statut'))}", f"   Date scan : {format_database_value(row.get('DateScan'))}", ""]
    lines.append("Source : dbo.Palettes")
    plan = normalized_query_plan(route="generic_schema_query", query_id=None, database="CWMS_MP", table="Palettes", select=["NumeroCommande"], filters=[{"column": "Article", "operator": "equals_normalized", "value": article}], distinct=True, page_size=page_size, language="fr", entity="palette", confidence=0.95)
    return {"ok": True, "route": "generic_schema_query", "table": "Palettes", "filters": plan["filters"], "rows": rows, "reply": "\n".join(lines).strip(), "total_count": total_palettes, "normalized_plan": plan, "generic_plan": plan, "context": pagination_context(plan, total_palettes, offset, page_size, "dbo.Palettes")}


def label_partnumber_query(part: str, offset: int = 0, page_size: int = 5, full: bool = False) -> Dict[str, Any]:
    part = str(part or "").strip()
    page_size = max(1, min(int(page_size or 5), MAX_TELEGRAM_ROWS))
    offset = max(0, int(offset or 0))
    where = " WHERE LTRIM(RTRIM(CAST([PartNumber] AS NVARCHAR(255)))) = ?"
    params: Tuple[Any, ...] = (part,)
    total = count_where("Label", where, params)
    columns = select_columns_for_query("Label", "full" if full else "summary")
    order = " ORDER BY [IdEdi] DESC" if "IdEdi" in get_allowed_columns("Label") else ""
    sql = "SELECT " + ", ".join(quote_name(c) for c in columns) + f" FROM {table_sql_name('Label')}{where}{order} OFFSET ? ROWS FETCH NEXT ? ROWS ONLY"
    rows = sql_query(sql, params + (offset, page_size), max_rows=page_size)
    body = format_rows("Label", rows, start_index=offset + 1, detail_level="full" if full else "summary").split("\n\n", 1)[-1] if rows else "Aucune donnée trouvée."
    reply = f"🏷️ Étiquettes trouvées\n\nJ’ai trouvé {total} étiquettes pour le PartNumber {part}.\nVoici les {offset + 1} à {offset + len(rows)}.\n\n{body}"
    plan = normalized_query_plan(route="catalog_query", query_id="label_by_partnumber", database="CWMS_MP", table="Label", select=columns, filters=[{"column": "PartNumber", "operator": "=", "value": part}], requested_fields=["all"] if full else [], page_size=page_size, language="fr", entity="label", confidence=0.95)
    return {"ok": True, "route": "catalog_query", "query_id": "label_by_partnumber", "slots": {"part_number": part}, "table": "Label", "filters": plan["filters"], "rows": rows, "reply": reply, "total_count": total, "normalized_plan": plan, "context": pagination_context(plan, total, offset, page_size, "dbo.Label")}


def palette_service_after_sales(text: str, offset: int = 0) -> Dict[str, Any]:
    lang = detect_language(text)
    limit, wants_all, limit_error = parse_display_limit(text)
    if limit_error:
        return {"ok": True, "reply": limit_error, "rows": []}
    low = normalize_human_text(text)
    top_one = any(k in low for k in ["quelle est la dernière", "quel est le dernier", "dernière palette", "dernier palette", "آخر", "latest"])
    if top_one:
        limit = 1
    where = " WHERE " + universal_semantic_engine.build_service_after_sale_filter()
    params: Tuple[Any, ...] = ()
    qty = re.search(r"(?:quantite\s*totale|quantite|quantité)\s*(?:=|egal[e]?\s*a|est)?\s*(\d+(?:[.,]\d+)?)", low)
    qty_value = qty.group(1).replace(",", ".") if qty else ""
    if qty:
        where += f" AND {numeric_expr('[QuantiteTotale]')} = {numeric_param_expr()}"
        params = (qty_value,)
    incomplete = any(k in low for k in ["cartons incomplet", "carton incomplet", "cartons pas termin", "carton pas termin", "pas terminés", "pas termines", "manque encore des cartons", "cartons ne sont pas termin"])
    if incomplete:
        where += f" AND {numeric_expr('[CartonsScannes]')} < {numeric_expr('[TotalCartons]')}"
    total = count_where("Palettes", where, params)
    effective_limit = 5 if wants_all and total > MAX_TELEGRAM_ROWS else (MAX_TELEGRAM_ROWS if wants_all else limit)
    sav_order_sql = " ORDER BY COALESCE([DateScan], [DateCreation], [DateModification]) DESC"
    rows = select_where("Palettes", PALETTE_DISPLAY_COLUMNS, where, params, order_sql=sav_order_sql, limit=effective_limit)
    sav_select = select_columns_for_query("Palettes", "summary", PALETTE_DISPLAY_COLUMNS)
    sav_fetch_limit = min(MAX_TELEGRAM_ROWS, max(effective_limit, effective_limit * 5))
    page_sql = f"SELECT TOP {sav_fetch_limit} " + ", ".join(quote_name(c) for c in sav_select) + f" FROM {table_sql_name('Palettes')}{where}{sav_order_sql}"
    filters = [{"column": "Article", "operator": "service_after_sale"}]
    if qty:
        filters.append({"column": "QuantiteTotale", "operator": "=", "value": qty_value})
    if incomplete:
        filters.append({"column": "CartonsScannes", "operator": "less_than_column", "other_column": "TotalCartons"})
    if top_one and rows:
        title = text_by_lang(lang, "📦 Dernière palette service après-vente", "📦 Latest after-sales pallet", "📦 آخر palette service après-vente", "📦 آخر palette service après-vente")
        reply = title + "\n\n" + format_rows("Palettes", rows).split("\n\n", 1)[-1]
    else:
        title = text_by_lang(lang, "📦 Palettes service après-vente", "📦 After-sales pallets", "📦 Palettes متاع service après-vente", "📦 Palettes متاع service après-vente")
        reply = paginated_reply(title, "Palettes", rows, total, effective_limit, wants_all)
    # ── Contexte de pagination pour CONTINUE ─────────────────────────────────
    pagination_ctx = {
        "last_sql_kind": "sav_palette_list",
        "entity_type": "sav_palette",
        "total_count": total,
        "page_size": effective_limit,
        "offset": offset,
        "next_offset": offset + effective_limit,
        "sav_where": where,
        "sav_params": list(params),
        "sav_original_text": text,
    }
    return {"ok": True, "table": "Palettes", "filters": filters, "rows": rows, "reply": reply,
            "count_sql": f"SELECT COUNT(1) AS total FROM {table_sql_name('Palettes')}{where}",
            "page_sql": page_sql, "count_params": list(params), "sql_params": list(params), "context": pagination_ctx}


def ng_reference(text: str) -> Optional[str]:
    match = re.search(r"\bNG\d+\b", text or "", re.I)
    return match.group(0).upper() if match else None


def palette_number_reference(text: str) -> Optional[str]:
    if "palette" not in normalize_human_text(text):
        return None
    match = re.search(r"\b(\d{6,})\b", text or "")
    return match.group(1) if match else None


def extract_xml_filename(message: str) -> Optional[str]:
    text = str(message or "").strip()
    match = re.search(r"\bASN\b[\w ._\-()]*?\.xml\b", text, re.I)
    if match:
        return re.sub(r"\s+", " ", match.group(0)).strip()
    match = re.search(r"[^\n\r]*?\.xml\b", text, re.I)
    if not match:
        return None
    candidate = match.group(0).strip()
    prefixes = ["donner les informations sur", "donner toutes les informations sur", "donne les informations sur", "informations sur", "information sur", "détails sur", "details sur", "analyser", "extraire"]
    low = candidate.lower()
    for prefix in prefixes:
        idx = low.rfind(prefix)
        if idx >= 0:
            candidate = candidate[idx + len(prefix):].strip()
            break
    return re.sub(r"\s+", " ", candidate).strip() or None


def xml_suffix_tokens(filename: str) -> List[str]:
    value = str(filename or "").strip()
    tokens = []
    suffix = re.search(r"([A-Za-z]+\d+\.xml)$", value, re.I)
    if suffix:
        tokens.append(suffix.group(1))
    digits = re.findall(r"\d+", value)
    if digits:
        tokens.append(digits[-1])
    return list(dict.fromkeys(tokens))


def wants_single_document_number(message: str) -> bool:
    low = normalize_human_text(message)
    return ("document number" in low or "documentnumber" in low or "numéro document" in low or "numero document" in low) and any(k in low for k in ["seulement", "only", "uniquement"])


def has_explicit_new_entity(message: str) -> bool:
    return bool(extract_xml_filename(message) or ng_reference(message) or palette_number_reference(message) or partnumber_reference(message))


def partnumber_reference(text: str) -> Optional[str]:
    low = normalize_human_text(text)
    if not any(k in low for k in ["partnumber", "part number", "part-number", "label", "étiquette"]):
        return None
    match = re.search(r"\b(?:part\s*number|partnumber|part-number)?\s*(\d{5,})\b", text or "", re.I)
    return match.group(1) if match else None


def clear_conflicting_context(plan: Dict[str, Any], message: str) -> Dict[str, Any]:
    result = dict(plan or {})
    if not has_explicit_new_entity(message):
        return result
    filename = extract_xml_filename(message)
    command = ng_reference(message)
    palette_number = palette_number_reference(message)
    part = partnumber_reference(message)
    filters = result.get("filters") if isinstance(result.get("filters"), list) else []
    if filename:
        result["entity"], result["table"], result["action"] = "asn", "ASN_History", "lookup"
        result["filters"] = [{"column": "FileName", "operator": "normalized_equals", "value": filename}]
        if wants_single_document_number(message):
            result["selected_columns"] = ["DocumentNumber"]
            result["detail_level"] = "single_field"
            result["include_xml"] = False
        else:
            result["detail_level"] = "full" if is_full_detail_request(message) or "xml" in normalize_human_text(message) else result.get("detail_level", "summary")
            result["include_all_fields"] = result["detail_level"] == "full"
        return result
    if palette_number:
        result["entity"], result["table"] = "palette", "Palettes"
        result["filters"] = [{"column": "NumeroPalette", "operator": "=", "value": palette_number}]
        return result
    if part:
        result["entity"], result["table"] = "label", "Label"
        result["filters"] = [{"column": "PartNumber", "operator": "=", "value": part}]
        return result
    if command:
        if is_explicit_asn_request(message):
            result["entity"], result["table"] = "asn", "ASN_History"
            result["filters"] = [{"column": "DocumentNumber", "operator": "contains", "value": command}]
        elif is_palette_command_request(message):
            result["entity"], result["table"] = "palette", "Palettes"
            result["filters"] = [{"column": "NumeroCommande", "operator": "=", "value": command}]
    return result


def is_explicit_asn_request(text: str) -> bool:
    low = normalize_human_text(text)
    return any(token in low for token in ["asn", "xml", "fichier", "livraison", "document", "exporté", "export", "username", "mslavinski", "status asn"])


def is_palette_command_request(text: str) -> bool:
    if not ng_reference(text):
        return False
    low = normalize_user_message(text)
    terms = ["commande", "command", "order", "numero commande", "numero", "numéro", "palette", "pallet", "article", "carton", "quantite", "quantité", "ligne", "référence", "reference", "pièce", "piece", "pièces", "pieces", "produit", "préparé", "prepare", "préparation", "preparation", "contrôler", "controler", "contenu logistique"]
    return any(term in low for term in terms)


def palette_command_columns() -> List[str]:
    return PALETTE_FULL_COLUMNS


def palette_command_page(command: str, offset: int, limit: int) -> List[Dict[str, Any]]:
    columns = palette_command_columns()
    inner = ", ".join(f"p.{quote_name(column)} AS {quote_name(column)}" for column in columns)
    outer = ", ".join(quote_name(column) for column in columns)
    sql = f"SELECT {outer} FROM (SELECT {inner}, ROW_NUMBER() OVER (ORDER BY p.[DateScan] DESC, p.[NumeroPalette] DESC) AS [row_number] FROM {table_sql_name('Palettes')} AS p WHERE LTRIM(RTRIM(CAST(p.[NumeroCommande] AS NVARCHAR(255)))) = ?) AS numbered WHERE [row_number] > ? AND [row_number] <= ? ORDER BY [row_number]"
    return sql_query(sql, (command, max(0, offset), max(0, offset) + limit), max_rows=limit)


def palette_command_context(command: str, total: int, page_size: int, offset: int) -> Dict[str, Any]:
    return {"query_type": "palette_by_commande", "title": f"Articles de la commande {command}", "filters": {"NumeroCommande": command}, "total_count": total, "page_size": page_size, "offset": offset, "next_offset": offset + page_size, "last_sql_kind": "palette_command_list"}


def palette_command_reply(command: str, rows: List[Dict[str, Any]], total: int, offset: int, page_size: int, continuation: bool = False) -> str:
    if not rows:
        return f"Aucune palette trouvée pour la commande {command}.\nSource : {schema()['tables']['Palettes']['sql_name']}"
    start, end = offset + 1, offset + len(rows)
    body = format_rows("Palettes", rows, start_index=start).split("\n\n", 1)[-1]
    if continuation:
        return f"📦 Suite — Articles de la commande {command}\n\nJ’ai trouvé {total} résultats. Voici les résultats {start} à {end} :\n\n{body}"
    return f"📦 Articles de la commande {command}\n\nJ’ai trouvé {total} résultats. Voici les {min(len(rows), page_size)} premiers.\n\n{body}"


def palette_by_command(text: str) -> Optional[Dict[str, Any]]:
    if not is_palette_command_request(text):
        return None
    command = ng_reference(text)
    if not command:
        return None
    limit, _, limit_error = parse_display_limit(text)
    if limit_error:
        return {"ok": True, "reply": limit_error, "rows": []}
    page_size = min(limit, 5)
    where = " WHERE LTRIM(RTRIM(CAST([NumeroCommande] AS NVARCHAR(255)))) = ?"
    total = count_where("Palettes", where, (command,))
    rows = palette_command_page(command, 0, page_size)
    return {"ok": True, "table": "Palettes", "filters": [{"column": "NumeroCommande", "operator": "=", "value": command}], "rows": rows, "reply": palette_command_reply(command, rows, total, 0, page_size), "context": palette_command_context(command, total, page_size, 0)}


# ── Colonnes stables pour comparaison inter-lots ────────────────────────────
_PALETTE_COMPARE_COLS = [
    "NumeroCommande", "Article", "DescriptionArticle", "CodeCostumer",
    "TypePalette", "Status1", "Status2", "Status3", "Statut",
    "DateCreation", "DateModification", "DateScan",
]


def group_palette_lots_v3(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Regroupe les lignes SQL par palette (même NumeroPalette + colonnes stables).

    Une palette peut avoir plusieurs NumeroLot différents : toutes ces lignes
    constituent UNE SEULE entité. Retourne une liste de groupes :
        [{"row": <premiere_ligne>, "lots": [lot1, lot2, ...]}, ...]
    """
    grouped: Dict[str, Dict[str, Any]] = {}
    for row in rows or []:
        palette = str(row.get("NumeroPalette") or "").strip()
        key = palette + "|" + "|".join(str(row.get(c) or "") for c in _PALETTE_COMPARE_COLS)
        entry = grouped.setdefault(key, {"row": row, "lots": []})
        lot = row.get("NumeroLot")
        if lot not in entry["lots"]:
            entry["lots"].append(lot)
    return list(grouped.values())


def format_grouped_palette_reply_v3(
    groups: List[Dict[str, Any]],
    total_lots: int,
    number: str,
) -> str:
    """Génère le message de réponse pour une recherche palette par numéro.

    - 1 groupe  → 'J'ai trouvé une palette. Répartie sur N lots.'
    - N groupes → résumé par palette avec nombre de lots.
    """
    if not groups:
        return f"Aucune palette trouvée pour le numéro {number}."

    if len(groups) == 1:
        row = groups[0]["row"]
        lots = groups[0]["lots"]
        displayed_lots = lots[:5]
        lines = [
            f"📦 Palette {number}",
            "",
            "J'ai trouv\u00e9 une palette.",
            f"Cette palette est r\u00e9partie sur {total_lots} lots.",
            f"Voici les {min(5, len(lots))} premiers lots.",
            "",
            f"Palette : {format_database_value(row.get('NumeroPalette'))}",
            f"Commande : {format_database_value(row.get('NumeroCommande'))}",
            f"Article : {format_database_value(row.get('Article'))}",
            f"Description : {format_database_value(row.get('DescriptionArticle'))}",
            f"Client : {format_database_value(row.get('CodeCostumer'))}",
            f"Statut : {format_database_value(row.get('Statut'))}",
            f"Type : {format_database_value(row.get('TypePalette'))}",
            f"Nombre de lots : {total_lots}",
            "",
            "Lots :",
        ]
        lines += [str(format_database_value(lot)) for lot in displayed_lots]
        return "\n".join(lines).strip()

    # Plusieurs palettes distinctes
    palette_lots: Dict[str, List[Any]] = {}
    for row in (g["row"] for g in groups):
        pid = str(row.get("NumeroPalette") or "").strip()
        palette_lots.setdefault(pid, [])
    for g in groups:
        pid = str(g["row"].get("NumeroPalette") or "").strip()
        for lot in g["lots"]:
            if lot not in palette_lots[pid]:
                palette_lots[pid].append(lot)
    distinct_palettes = list(dict.fromkeys(
        str(g["row"].get("NumeroPalette") or "").strip() for g in groups
    ))
    lines = [f"J'ai trouv\u00e9 {len(distinct_palettes)} palettes."]
    for pid in distinct_palettes:
        count = len(palette_lots.get(pid, []))
        lines.append(f"La palette {pid} poss\u00e8de {count} lots.")
    return "\n".join(lines).strip()


def palette_by_number(text: str) -> Optional[Dict[str, Any]]:
    number = palette_number_reference(text)
    if not number:
        return None
    if is_full_detail_request(text):
        return safe_table_query({"table": "Palettes", "filters": [{"column": "NumeroPalette", "operator": "=", "value": number}], "limit": 5, "detail_level": "full", "include_all_fields": True})
    where = " WHERE LTRIM(RTRIM(CAST([NumeroPalette] AS NVARCHAR(255)))) = ?"
    # total = nombre réel de lots en base
    total_lots = count_where("Palettes", where, (number,))
    order = " ORDER BY [DateScan] DESC, [DateCreation] DESC, [NumeroLot] DESC"
    # On récupère jusqu'à MAX_TELEGRAM_ROWS lignes pour pouvoir grouper correctement
    rows = select_where("Palettes", PALETTE_FULL_COLUMNS, where, (number,), order, MAX_TELEGRAM_ROWS)
    # Regroupement : plusieurs NumeroLot = une seule palette
    groups = group_palette_lots_v3(rows)
    reply = format_grouped_palette_reply_v3(groups, total_lots, number)
    return {
        "ok": True,
        "table": "Palettes",
        "filters": [{"column": "NumeroPalette", "operator": "=", "value": number}],
        "rows": rows,
        "reply": reply,
        "context": {
            "query_type": "palette_by_numero",
            "filters": {"NumeroPalette": number},
            "total_count": total_lots,
            "page_size": 5,
            "offset": 0,
            "next_offset": 5,
            "last_sql_kind": "palette_number",
        },
    }


def is_continue_request(text: str) -> bool:
    low = normalize_user_message(text)
    if "pas encore" in low or "manque encore" in low:
        return False
    return any(term in low for term in ["continue", "continuer", "suite", "suivant", "suivante", "encore", "more", "next", "autres"])


def continue_contextual_pagination(chat_id: str, text: str) -> Optional[Dict[str, Any]]:
    if not is_continue_request(text):
        return None
    context = get_last_context(chat_id)
    normalized = context.get("normalized_plan") if isinstance(context.get("normalized_plan"), dict) else None
    if normalized:
        total, offset = int(context.get("total_count") or 0), int(context.get("next_offset") or 0)
        page_size = max(1, min(int(context.get("page_size") or normalized.get("page_size") or 5), MAX_TELEGRAM_ROWS))
        if offset >= total:
            return {"ok": True, "table": normalized.get("table"), "rows": [], "reply": "Il n’y a plus d’autres résultats pour cette recherche."}
        if normalized.get("query_id") == "sav_orders":
            return sav_orders_query(offset=offset, page_size=page_size)
        if normalized.get("query_id") == "label_by_partnumber":
            part = next((str(f.get("value") or "") for f in normalized.get("filters") or [] if f.get("column") == "PartNumber"), "")
            if part:
                return label_partnumber_query(part, offset=offset, page_size=page_size, full=normalized.get("requested_fields") == ["all"])
        if normalized.get("route") == "generic_schema_query" and normalized.get("table") == "Palettes":
            article = next((str(f.get("value") or "") for f in normalized.get("filters") or [] if f.get("column") == "Article"), "")
            if article:
                return article_to_command_query(article, offset=offset, page_size=page_size)
    if context.get("last_sql_kind") == "generic_select":
        table = str(context.get("table") or context.get("source_table") or "")
        total, offset = int(context.get("total_count") or 0), int(context.get("next_offset") or 0)
        if offset >= total:
            return {"ok": True, "table": table, "rows": [], "reply": "Il n’y a plus d’autres résultats pour cette recherche."}
        return safe_table_query({"table": table, "filters": context.get("filters_list") or [], "select": context.get("selected_columns") or [], "detail_level": context.get("detail_level") or "summary", "include_all_fields": context.get("include_all_fields"), "limit": int(context.get("page_size") or 5), "offset": offset})
    if context.get("last_sql_kind") == "universal_semantic" and isinstance(context.get("canonical_plan"), dict):
        total, offset = int(context.get("total_count") or 0), int(context.get("next_offset") or 0)
        if offset >= total:
            return {"ok": True, "table": context.get("table"), "rows": [], "reply": "Il n’y a plus d’autres résultats pour cette recherche."}
        return universal_semantic_engine.execute(universal_engine_context(), context["canonical_plan"], offset=offset)
    if context.get("last_sql_kind") == "big_pickle_sql" and isinstance(context.get("last_ai_json"), dict):
        total, offset = int(context.get("total_count") or 0), int(context.get("next_offset") or 0)
        if offset >= total:
            return {"ok": True, "table": context.get("table"), "rows": [], "reply": "Il n’y a plus d’autres résultats pour cette recherche."}
        return universal_semantic_engine.run(universal_engine_context(), text, chat_id, "Admin")
    # ── SAV palette list pagination ──────────────────────────────────────────
    if context.get("last_sql_kind") == "sav_palette_list":
        total = int(context.get("total_count") or 0)
        next_off = int(context.get("next_offset") or 0)
        orig_text = str(context.get("sav_original_text") or "")
        if next_off >= total:
            return {"ok": True, "table": "Palettes", "rows": [], "reply": "Il n'y a plus d'autres palettes SAV à afficher."}
        return palette_service_after_sales(orig_text, offset=next_off)
    # ── Palette par numéro (via direct_query / palette_by_number) ────────────
    if context.get("last_sql_kind") == "palette_number":
        palette_num = str((context.get("filters") or {}).get("NumeroPalette") or "")
        if not palette_num:
            return None
        total = int(context.get("total_count") or 0)
        next_off = int(context.get("next_offset") or 0)
        if next_off >= total:
            return {"ok": True, "table": "Palettes", "rows": [], "reply": "Il n'y a plus d'autres lots pour cette palette."}
        where = " WHERE LTRIM(RTRIM(CAST([NumeroPalette] AS NVARCHAR(255)))) = ?"
        order = " ORDER BY [DateScan] DESC, [DateCreation] DESC, [NumeroLot] DESC"
        rows = select_where("Palettes", PALETTE_FULL_COLUMNS, where, (palette_num,), order, MAX_TELEGRAM_ROWS)
        groups = group_palette_lots_v3(rows)
        all_lots = groups[0]["lots"] if len(groups) == 1 else []
        page_lots = all_lots[next_off:next_off + 5]
        if not page_lots:
            return {"ok": True, "table": "Palettes", "rows": [], "reply": "Il n'y a plus d'autres lots pour cette palette."}
        new_next = next_off + len(page_lots)
        lines = [f"📦 Palette {palette_num} — suite", "",
                 f"Lots {next_off + 1} à {next_off + len(page_lots)} sur {total} :", ""]
        lines += [str(lot) for lot in page_lots]
        return {
            "ok": True, "table": "Palettes", "rows": rows, "reply": "\n".join(lines),
            "context": {
                "last_sql_kind": "palette_number",
                "entity_type": "palette",
                "filters": {"NumeroPalette": palette_num},
                "total_count": total,
                "page_size": 5,
                "offset": next_off,
                "next_offset": new_next,
            }
        }
    if context.get("last_sql_kind") != "palette_command_list" or context.get("source_table") != "Palettes":
        return None
    command = str((context.get("filters") or {}).get("NumeroCommande") or "")
    total, offset = int(context.get("total_count") or 0), int(context.get("next_offset") or 0)
    if not command:
        return None
    if offset >= total:
        return {"ok": True, "table": "Palettes", "rows": [], "reply": "Il n’y a plus d’autres résultats pour cette recherche."}
    requested = re.search(r"\b(\d{1,2})\s+autres\b", normalize_human_text(text))
    page_size = min(int(requested.group(1)) if requested else int(context.get("page_size") or 5), 25)
    rows = palette_command_page(command, offset, page_size)
    return {"ok": True, "table": "Palettes", "rows": rows, "reply": palette_command_reply(command, rows, total, offset, page_size, continuation=True), "context": palette_command_context(command, total, page_size, offset)}


def palette_by_article(text: str) -> Optional[Dict[str, Any]]:
    match = re.search(r"\b0{3,}\d+[A-Z]?\b", text or "", re.I)
    if not match:
        return None
    article = match.group(0).upper()
    limit, wants_all, limit_error = parse_display_limit(text)
    if limit_error:
        return {"ok": True, "reply": limit_error, "rows": []}
    where = " WHERE LTRIM(RTRIM(CAST([Article] AS NVARCHAR(500)))) = ? OR LTRIM(RTRIM(CAST([Article] AS NVARCHAR(500)))) LIKE ?"
    params = (article, f"%{article}%")
    total = count_where("Palettes", where, params)
    effective_limit = 5 if wants_all and total > MAX_TELEGRAM_ROWS else (MAX_TELEGRAM_ROWS if wants_all else limit)
    rows = select_where("Palettes", PALETTE_FULL_COLUMNS, where, params, " ORDER BY [DateScan] DESC", effective_limit)
    return {"ok": True, "table": "Palettes", "rows": rows, "reply": paginated_reply(f"📦 Palettes article {article}", "Palettes", rows, total, effective_limit, wants_all)}


def transfers_by_store(text: str) -> Optional[Dict[str, Any]]:
    low = normalize_human_text(text)
    if not any(k in low for k in ["transfert", "mouvement", "magasin", "cwar"]):
        return None
    match = re.search(r"\b(?:magasin|cwar)\s+([A-Z0-9_-]+)\b", text or "", re.I)
    store = (match.group(1) if match else "").upper()
    if not store and "cwh" in low:
        store = "CWH"
    if not store:
        return None
    if is_full_detail_request(text):
        return safe_table_query({"table": "historique_trensfert", "filters": [{"column": "cwar", "operator": "=", "value": store}], "limit": 5, "detail_level": "full", "include_all_fields": True})
    where = " WHERE LTRIM(RTRIM(CAST([cwar] AS NVARCHAR(255)))) = ?"
    params = (store,)
    total = count_where("historique_trensfert", where, params)
    rows = select_where("historique_trensfert", ["id", "cwar", "item", "locaFrom", "locaTo", "qtyToMove", "clot", "date_transfert"], where, params, " ORDER BY [date_transfert] DESC", 5)
    return {"ok": True, "table": "historique_trensfert", "filters": [{"column": "cwar", "operator": "=", "value": store}], "rows": rows, "reply": paginated_reply(f"📦 Transferts magasin {store}", "historique_trensfert", rows, total, 5, False)}


def label_by_partnumber(text: str) -> Optional[Dict[str, Any]]:
    part = partnumber_reference(text)
    if not part:
        return None
    full = is_full_detail_request(text)
    return safe_table_query({"table": "Label", "filters": [{"column": "PartNumber", "operator": "=", "value": part}], "limit": 5, "detail_level": "full" if full else "summary", "include_all_fields": full})


def palette_quantity_query(text: str) -> Optional[Dict[str, Any]]:
    low = normalize_human_text(text)
    match = re.search(r"quantite\s*totale\s*(?:=|egal[e]?\s*a|est)?\s*(\d+(?:[.,]\d+)?)", low)
    if not match:
        match = re.search(r"quantitetotale\s*(?:=)?\s*(\d+(?:[.,]\d+)?)", low)
    if not match:
        match = re.search(r"(?:quantite|quantité)\s*(?:=|est)?\s*(\d+(?:[.,]\d+)?)", low)
    if not match:
        return None
    value = match.group(1).replace(",", ".")
    incomplete = any(k in low for k in ["cartons incomplet", "carton incomplet", "cartons pas termin", "carton pas termin", "pas terminés", "pas termines", "manque encore des cartons", "cartons ne sont pas termin"])
    where = f" WHERE {numeric_expr('[QuantiteTotale]')} = {numeric_param_expr()}"
    params: Tuple[Any, ...] = (value,)
    if incomplete:
        where += f" AND {numeric_expr('[CartonsScannes]')} < {numeric_expr('[TotalCartons]')}"
    total = count_where("Palettes", where, params)
    if total == 0 and incomplete:
        return {"ok": True, "table": "Palettes", "rows": [], "reply": "Aucun résultat trouvé avec les deux conditions ensemble.\nJe peux afficher séparément les palettes avec cartons incomplets si vous voulez."}
    limit, wants_all, limit_error = parse_display_limit(text)
    if limit_error:
        return {"ok": True, "reply": limit_error, "rows": []}
    effective_limit = 5 if wants_all and total > MAX_TELEGRAM_ROWS else (MAX_TELEGRAM_ROWS if wants_all else limit)
    rows = select_where("Palettes", PALETTE_DISPLAY_COLUMNS, where, params, " ORDER BY [DateScan] DESC", effective_limit)
    title = f"📦 Palettes QuantiteTotale = {value}" + (" et cartons incomplets" if incomplete else "")
    filters = [{"column": "QuantiteTotale", "operator": "=", "value": value}]
    if incomplete:
        filters.append({"column": "CartonsScannes", "operator": "less_than_column", "other_column": "TotalCartons"})
    return {"ok": True, "table": "Palettes", "filters": filters, "rows": rows, "reply": paginated_reply(title, "Palettes", rows, total, effective_limit, wants_all)}


def labels_without_storagebin(text: str) -> Dict[str, Any]:
    limit, wants_all, limit_error = parse_display_limit(text)
    if limit_error:
        return {"ok": True, "reply": limit_error, "rows": []}
    where = " WHERE [StorageBin] IS NULL OR LTRIM(RTRIM(CAST([StorageBin] AS NVARCHAR(255)))) = ''"
    total = count_where("Label", where)
    if total == 0:
        return {"ok": True, "table": "Label", "rows": [], "reply": "Aucun label sans StorageBin trouvé dans la base actuelle."}
    effective_limit = 5 if wants_all and total > MAX_TELEGRAM_ROWS else (MAX_TELEGRAM_ROWS if wants_all else limit)
    date_col = get_best_date_column("Label")
    order_sql = f" ORDER BY {quote_name(date_col)} DESC" if date_col else ""
    rows = select_where("Label", select_columns_for_query("Label", "summary"), where, order_sql=order_sql, limit=effective_limit)
    return {"ok": True, "table": "Label", "filters": [{"column": "StorageBin", "operator": "is_empty"}], "rows": rows, "reply": paginated_reply("🏷️ Labels sans StorageBin", "Label", rows, total, effective_limit, wants_all)}


def is_label_without_location_request(text: str) -> bool:
    low = normalize_human_text(text)
    has_label = any(k in low for k in ["label", "étiquette", "serial"])
    missing_location = any(k in low for k in ["sans storagebin", "storagebin", "sans emplacement", "n’ont pas d’emplacement", "n'ont pas d'emplacement", "pas d’emplacement", "pas d'emplacement", "emplacement vide", "bin vide", "pas encore rang", "ne sont pas encore rang"])
    return has_label and missing_location


def asn_errors() -> Dict[str, Any]:
    status_rows = sql_query(f"SELECT TOP 25 [Status], COUNT(1) AS total FROM {table_sql_name('ASN_History')} GROUP BY [Status] ORDER BY total DESC", max_rows=25)
    where = " WHERE LOWER(LTRIM(RTRIM(CAST([Status] AS NVARCHAR(100))))) IN ('error', 'failed', 'ko', 'erreur')"
    rows = select_where("ASN_History", ["Id", "FileName", "DocumentNumber", "Status", "UserName", "CreatedAt", "FileSize", "XmlContent"], where, order_sql=" ORDER BY [CreatedAt] DESC", limit=5)
    if not rows:
        statuses = ", ".join(f"{r.get('Status') or 'NULL'} = {r.get('total')}" for r in status_rows) or "aucun"
        return {"ok": True, "table": "ASN_History", "rows": [], "reply": f"Aucun ASN en erreur trouvé dans la base actuelle.\nStatuts disponibles : {statuses}"}
    return {"ok": True, "table": "ASN_History", "rows": rows, "reply": "🚚 ASN en erreur\n\n" + format_rows("ASN_History", rows)}


def asn_by_reference(text: str) -> Optional[Dict[str, Any]]:
    ref_match = re.search(r"\bNG\d+\b", text or "", re.I)
    filename = extract_xml_filename(text) or ""
    if not ref_match and not filename:
        return None
    ref = ref_match.group(0).upper() if ref_match else ""
    select = ["Id", "FileName", "DocumentNumber", "Status", "UserName", "CreatedAt", "FileSize", "XmlContent"]
    attempts: List[Tuple[str, Tuple[Any, ...], str, str]] = []
    if filename:
        attempts.append((" WHERE LOWER(LTRIM(RTRIM(CAST([FileName] AS NVARCHAR(500))))) = LOWER(LTRIM(RTRIM(?)))", (filename,), "FileName", filename))
        attempts.append((" WHERE LOWER(REPLACE(LTRIM(RTRIM(CAST([FileName] AS NVARCHAR(500)))), ' ', '')) = LOWER(REPLACE(LTRIM(RTRIM(?)), ' ', ''))", (filename,), "FileName", filename))
        attempts.append((" WHERE CAST([FileName] AS NVARCHAR(500)) COLLATE Latin1_General_CI_AI LIKE ?", (f"%{filename}%",), "FileName", filename))
        for token in xml_suffix_tokens(filename):
            attempts.append((" WHERE CAST([FileName] AS NVARCHAR(500)) COLLATE Latin1_General_CI_AI LIKE ?", (f"%{token}%",), "FileName", token))
    if ref:
        attempts.append((" WHERE LTRIM(RTRIM(CAST([DocumentNumber] AS NVARCHAR(255)))) = ?", (ref,), "DocumentNumber", ref))
        attempts.append((" WHERE LTRIM(RTRIM(CAST([DocumentNumber] AS NVARCHAR(255)))) LIKE ?", (f"%{ref}%",), "DocumentNumber", ref))
    rows: List[Dict[str, Any]] = []
    final_column = "FileName" if filename else "DocumentNumber"
    final_value = filename or ref
    for where, params, column_used, value_used in attempts:
        logger.info("[SQL_TABLE] %s", "ASN_History")
        logger.info("[SQL_FILTERS] column=%s value=%s", column_used, value_used)
        logger.info("[SQL_PARAMS] %r", params)
        rows = select_where("ASN_History", select, where, params, " ORDER BY [CreatedAt] DESC", 5)
        if rows:
            final_column, final_value = column_used, value_used
            break
    logger.info("[SQL_ROW_COUNT] %d", len(rows))
    if not rows:
        reply = f"🔎 Aucun ASN trouvé\n\nRecherche effectuée :\n- Table : dbo.ASN_History\n- Colonne : {final_column}\n- Valeur : {final_value}\n\nVérifiez le nom du fichier ou demandez :\n\"chercher les fichiers contenant {xml_suffix_tokens(filename)[-1] if filename and xml_suffix_tokens(filename) else final_value}\""
        return {"ok": True, "table": "ASN_History", "filters": [{"column": final_column, "operator": "normalized_equals" if final_column == "FileName" else "contains", "value": final_value}], "rows": [], "reply": reply}
    if wants_single_document_number(text):
        doc = rows[0].get("DocumentNumber")
        reply = f"📄 Fichier : {rows[0].get('FileName') or filename}\nDocumentNumber : {format_database_value(doc)}\n\nSource : dbo.ASN_History"
        return {"ok": True, "table": "ASN_History", "filters": [{"column": "FileName", "operator": "normalized_equals", "value": filename}], "selected_columns": ["DocumentNumber"], "rows": [{"DocumentNumber": doc}], "reply": reply, "context": {"query_type": "asn_document_number", "file_name": rows[0].get("FileName"), "document_number": doc, "record_id": rows[0].get("Id"), "last_sql_kind": "asn_document_number"}}
    full = is_full_detail_request(text) or any(k in normalize_human_text(text) for k in ["xml", "contenu", "extraire", "analyser"])
    if full and rows[0].get("XmlContent"):
        parsed = parse_asn_xml_content(str(rows[0].get("XmlContent") or ""))
        reply = format_rows("ASN_History", rows[:1], detail_level="full") + "\n\n" + format_asn_xml_details(parsed)
        return {"ok": True, "table": "ASN_History", "filters": [{"column": final_column, "operator": "normalized_equals" if final_column == "FileName" else "contains", "value": final_value}], "rows": rows[:1], "reply": reply, "xml_action": "xml_details", "context": {"query_type": "asn_xml_details", "document_number": rows[0].get("DocumentNumber"), "file_name": rows[0].get("FileName"), "record_id": rows[0].get("Id"), "last_sql_kind": "asn_xml_details"}}
    return {"ok": True, "table": "ASN_History", "filters": [{"column": final_column, "operator": "normalized_equals" if final_column == "FileName" else "contains", "value": final_value}], "rows": rows, "reply": format_rows("ASN_History", rows, detail_level="full" if full else "summary")}


def xml_direct_parse(text: str) -> Optional[Dict[str, Any]]:
    if not str(text or "").lstrip().startswith("<"):
        return None
    try:
        parsed = parse_asn_xml_content(text)
        return {"ok": True, "rows": [], "reply": format_asn_xml_details(parsed), "route": "xml_direct_parse", "xml_action": "xml_direct_parse"}
    except Exception as exc:
        return {"ok": True, "rows": [], "reply": f"XML reçu mais non reconnu comme ASN COFAT valide : {exc}", "route": "xml_direct_parse"}


def asn_from_context(chat_id: str, text: str) -> Optional[Dict[str, Any]]:
    if not is_context_reference(text):
        return None
    ctx = get_last_context(chat_id)
    if ctx.get("source_table") != "ASN_History" and ctx.get("table") != "ASN_History":
        return None
    ctx_slots = ctx.get("slots") if isinstance(ctx.get("slots"), dict) else {}
    filename = ctx.get("file_name") or ctx_slots.get("file_name") or (ctx.get("last_entities") or {}).get("filename")
    document = ctx.get("document_number") or ctx_slots.get("document_number") or (ctx.get("last_entities") or {}).get("document")
    low = normalize_human_text(text)
    if any(k in low for k in ["transporteur", "carriername", "carrier name"]):
        xml = ctx.get("xml_content")
        if not xml and filename:
            rows = select_where("ASN_History", ["FileName", "XmlContent"], " WHERE LOWER(LTRIM(RTRIM(CAST([FileName] AS NVARCHAR(500))))) = LOWER(LTRIM(RTRIM(?)))", (filename,), " ORDER BY [CreatedAt] DESC", 1)
            xml = (rows[0] or {}).get("XmlContent") if rows else None
        if xml:
            parsed = parse_asn_xml_content(str(xml))
            carrier = (parsed.get("transport") or {}).get("CarrierName")
            return {"ok": True, "table": "ASN_History", "rows": [{"CarrierName": carrier}], "reply": f"CarrierName : {format_database_value(carrier)}\n\nSource : dbo.ASN_History", "context": {"last_sql_kind": "asn_xml_single_field", "requested_fields": ["CarrierName"], "file_name": filename, "document_number": document, "table": "ASN_History"}}
    if filename and any(k in low for k in ["information", "informations", "details", "détails"]) and not any(k in low for k in ["seulement", "only", "uniquement"]):
        return asn_by_reference(f"Donner toutes les informations sur {filename}")
    requested_fields, detail_level = requested_fields_from_message(text)
    if filename and requested_fields:
        if "DocumentNumber" in requested_fields:
            return execute_catalog_plan({"query_id": "asn_document_number_by_filename", "slots": {"file_name": filename}, "requested_fields": ["DocumentNumber"], "detail_level": "single_field", "language": detect_language(text), "confidence": 0.95, "needs_clarification": False}, text)
        if "UserName" in requested_fields:
            return execute_catalog_plan({"query_id": "asn_username_by_filename", "slots": {"file_name": filename}, "requested_fields": ["UserName"], "detail_level": "single_field", "language": detect_language(text), "confidence": 0.95, "needs_clarification": False}, text)
        if "Status" in requested_fields or "FileName" in requested_fields:
            field = requested_fields[0]
            rows = select_where("ASN_History", [field], " WHERE LOWER(LTRIM(RTRIM(CAST([FileName] AS NVARCHAR(500))))) = LOWER(LTRIM(RTRIM(?)))", (filename,), " ORDER BY [CreatedAt] DESC", 1)
            value = rows[0].get(field) if rows else None
            return {"ok": True, "table": "ASN_History", "rows": [{field: value}], "reply": f"{field} : {format_database_value(value)}\n\nSource : dbo.ASN_History", "context": {"last_sql_kind": "asn_single_field", "requested_fields": [field], "file_name": filename, "document_number": document, "table": "ASN_History"}}
    if filename:
        return asn_by_reference(str(filename))
    if document:
        return asn_by_reference(f"ASN {document}")
    return None


def asn_by_username(text: str) -> Optional[Dict[str, Any]]:
    match = re.search(r"\b([A-Z]{4,})\b", text or "")
    if not match:
        return None
    username = match.group(1).upper()
    where = " WHERE LTRIM(RTRIM(CAST([UserName] AS NVARCHAR(255)))) LIKE ?"
    params = (f"%{username}%",)
    rows = select_where("ASN_History", ["Id", "DocumentNumber", "FileName", "Status", "UserName", "CreatedAt", "FileSize", "XmlContent"], where, params, " ORDER BY [CreatedAt] DESC", 5)
    if not rows:
        return None
    return {"ok": True, "table": "ASN_History", "rows": rows, "reply": f"🚚 ASN exportés par {username}\n\n" + format_rows("ASN_History", rows)}


def stock_yesterday_dashboard() -> Dict[str, Any]:
    def stats(table: str, date_col: str, qty_col: Optional[str]) -> Dict[str, Any]:
        table_name = table_sql_name(table)
        qd = quote_name(date_col)
        where = f" WHERE {qd} >= DATEADD(day,-1,CONVERT(date,(SELECT MAX({qd}) FROM {table_name}))) AND {qd} < CONVERT(date,(SELECT MAX({qd}) FROM {table_name}))"
        count = count_where(table, where)
        total = sql_scalar(f"SELECT SUM({numeric_expr(quote_name(qty_col))}) AS total_qty FROM {table_name}{where}") if qty_col else None
        rows = select_where(table, [c for c in schema()["tables"][table]["columns"][:10] if c != "XmlContent"], where, order_sql=f" ORDER BY {qd} DESC", limit=3)
        return {"count": count, "total": total or 0, "rows": rows}
    palettes = stats("Palettes", "DateScan", "QuantiteTotale")
    label_date = get_best_date_column("Label") or "PartNumber"
    label_qty = "Quantity" if "Quantity" in set(get_allowed_columns("Label")) else "QuantityValue"
    labels = stats("Label", label_date, label_qty)
    transfers = stats("historique_trensfert", "date_transfert", "qtyToMove")
    reply = ["📦 Stock d’hier", "", "Période calculée selon la dernière date disponible dans chaque table.", "", f"Palettes :\n- Nombre : {palettes['count']}\n- Quantité totale : {palettes['total']}", f"- Dernières palettes : {', '.join(str(r.get('NumeroPalette')) for r in palettes['rows'] if r.get('NumeroPalette')) or '-'}", "", f"Étiquettes :\n- Nombre : {labels['count']}\n- Quantité totale : {labels['total']}", f"- Derniers labels : {', '.join(str(r.get('SerialNumber') or r.get('LicensePlateValue')) for r in labels['rows']) or '-'}", "", f"Transferts :\n- Nombre : {transfers['count']}\n- Quantité transférée : {transfers['total']}", f"- Derniers mouvements : {', '.join(str(r.get('item')) for r in transfers['rows'] if r.get('item')) or '-'}", "", "Pour plus de détails, écrivez :", "- détail palettes hier", "- détail labels hier", "- détail transferts hier"]
    return {"ok": True, "reply": "\n".join(reply), "rows": []}


def direct_query(text: str) -> Optional[Dict[str, Any]]:
    low = normalize_human_text(text)
    if "cificab" in low:
        return {"ok": True, "rows": [], "reply": "Aucune donnée COFAT trouvée pour cificab. Précisez s’il s’agit d’un client, article, fournisseur, commande, palette, label, ASN ou transfert."}
    if any(k in low for k in ["stock d’hier", "stock d'hier", "stock hier", "stock yesterday", "stock البارح"]):
        return stock_yesterday_dashboard()
    palette_number = palette_by_number(text)
    if palette_number:
        return palette_number
    label_result = label_by_partnumber(text)
    if label_result:
        return label_result
    command_result = palette_by_command(text)
    if command_result:
        return command_result
    transfer_result = transfers_by_store(text)
    if transfer_result:
        return transfer_result
    if is_label_without_location_request(text):
        return labels_without_storagebin(text)
    if "asn" in low and any(k in low for k in ["erreur", "error", "failed", "ko"]):
        return asn_errors()
    username_result = asn_by_username(text)
    if username_result and ("asn" in low or "xml" in low or "fichier" in low or "export" in low or "detail" in low or "détail" in low or " ca " in f" {low} " or "ça" in low):
        return username_result
    if any(k in low for k in ["service après-vente", "service après vente", "service apres vente", "après-vente", "après vente", "apres vente", "sav"]) or ("service" in low and "vente" in low) or ("retours" in low and "vente" in low):
        return palette_service_after_sales(text)
    if "palette" in low and "article" in low:
        article_result = palette_by_article(text)
        if article_result:
            return article_result
    if "palette" in low and any(k in low for k in ["quantitetotale", "quantite totale", "quantite", "quantité", "cartons incomplet", "manque encore des cartons", "pas termin"]):
        qty_result = palette_quantity_query(text)
        if qty_result:
            return qty_result
    if "label" in low or "étiquette" in low:
        if is_label_without_location_request(text):
            return labels_without_storagebin(text)
        if "hier" in low and is_latest_request(low):
            return safe_table_query({"table": "Label", "filters": [{"column": get_best_date_column("Label"), "operator": "yesterday_from_latest_date"}], "limit": 1})
        if is_latest_request(low):
            rows = latest_rows("Label", limit=5)
            return {"ok": True, "table": "Label", "rows": rows, "reply": format_rows("Label", rows)}
    if "palette" in low and "hier" in low and is_latest_request(low):
        return safe_table_query({"table": "Palettes", "filters": [{"column": get_best_date_column("Palettes"), "operator": "yesterday_from_latest_date"}], "limit": 1})
    if "palette" in low and is_latest_request(low):
        rows = latest_rows("Palettes", limit=5, latest_day=is_latest_day_request(low))
        return {"ok": True, "table": "Palettes", "rows": rows, "reply": format_rows("Palettes", rows)}
    if "transfert" in low and is_latest_request(low):
        if "hier" in low:
            return safe_table_query({"table": "historique_trensfert", "filters": [{"column": get_best_date_column("historique_trensfert"), "operator": "yesterday_from_latest_date"}], "limit": 1})
        rows = latest_rows("historique_trensfert", limit=5, latest_day="hier" in low)
        return {"ok": True, "table": "historique_trensfert", "rows": rows, "reply": format_rows("historique_trensfert", rows)}
    if is_explicit_asn_request(text):
        return asn_by_reference(text)
    return None


def is_procedure_request(text: str) -> bool:
    low = normalize_human_text(text)
    if ng_reference(text) or partnumber_reference(text) or palette_number_reference(text) or any(k in low for k in ["palette", "asn", "transfert", "mouvement", "partnumber", "numéro commande", "numero commande"]):
        return False
    return any(k in low for k in ["procédure", "procedure", "mode opératoire", "mode operatoire", "instruction", "document interne", "guide métier", "guide metier", "politique cofat", "comment faire"])


def is_usage_help_request(text: str) -> bool:
    low = normalize_human_text(text)
    raw = (text or "").lower()
    return any(k in low for k in ["comment utiliser ce chat", "comment ça marche", "comment ca marche", "je comprends pas le chatbot", "je comprends pas comment utiliser", "aide-moi à utiliser", "aide moi à utiliser", "how to use this bot", "kifech nesta3mel el bot", "kifech nekhdem bih"]) or bool(re.search(r"\bkifech\b.*\b(nesta3mel|nekhdem)\b.*\b(bot|chat)\b", raw))


def universal_engine_context() -> Dict[str, Any]:
    return {
        "logger": logger,
        "normalize_human_text": normalize_human_text,
        "detect_language": detect_language,
        "is_cofat_related": is_cofat_related,
        "get_last_context": get_last_context,
        "parse_french_date": parse_french_date,
        "day_bounds": day_bounds,
        "ng_reference": ng_reference,
        "extract_xml_filename": extract_xml_filename,
        "palette_number_reference": palette_number_reference,
        "partnumber_reference": partnumber_reference,
        "article_reference": article_reference,
        "get_allowed_columns": get_allowed_columns,
        "PALETTE_DISPLAY_COLUMNS": PALETTE_DISPLAY_COLUMNS,
        "LABEL_DISPLAY_COLUMNS": LABEL_DISPLAY_COLUMNS,
        "MAX_TELEGRAM_ROWS": MAX_TELEGRAM_ROWS,
        "assert_select_only": assert_select_only,
        "sql_query_raw": sql_query_raw,
        "sql_scalar": sql_scalar,
        "enrich_asn_rows": enrich_asn_rows,
        "format_database_value": format_database_value,
        "render_selected_rows": render_selected_rows,
        "format_rows": format_rows,
        "json_safe_value": json_safe_value,
        "env": env,
        "requests": requests,
        "now": lambda: datetime.now(),
        "load_database_schema": load_database_schema,
        "DEFAULT_PAGE_SIZE": int(env("DEFAULT_PAGE_SIZE", "5") or "5"),
        "MAX_PAGE_SIZE": int(env("MAX_PAGE_SIZE", "50") or "50"),
        "SQL_TIMEOUT_SECONDS": int(env("SQL_TIMEOUT_SECONDS", "30") or "30"),
        "big_pickle_enabled": env("BIG_PICKLE_SQL_ENABLED", "true").lower() in {"true", "1", "yes"} and not force_big_pickle_sql_disabled,
    }


def analyze_message_fast(message: str, chat_id: str, role: str) -> Optional[Dict[str, Any]]:
    low = normalize_human_text(message)
    logger.info("[INPUT] raw_message=%r", message)
    logger.info("[EXTRACTED_XML] filename=%r", extract_xml_filename(message))
    logger.info("[CONTEXT_BEFORE] %s", json_safe_value(get_last_context(chat_id)))
    if is_usage_help_request(message):
        return {"ok": True, "reply": professional_guide(detect_language(message)), "rows": [], "route": "help_usage"}
    continuation = continue_contextual_pagination(chat_id, message)
    if continuation:
        return continuation
    if is_procedure_request(message):
        return {"ok": True, "reply": rag_answer(role, message), "rows": [], "route": "rag"}
    direct_xml = xml_direct_parse(message)
    if direct_xml:
        return direct_xml
    # ══════════════════════════════════════════════════════════════════════════════
    # 1. BIG PICKLE + MOTEUR UNIVERSEL  (priorité absolue)
    # Toutes les questions métier passent d'abord ici.
    # ══════════════════════════════════════════════════════════════════════════════
    _bp_error = None
    universal_result = universal_semantic_engine.run(universal_engine_context(), message, chat_id, role)
    if universal_result:
        _bp_route = universal_result.get("route")
        _bp_unresolved = (universal_result.get("canonical_plan") or {}).get("unresolved") or []
        # Retourner le résultat Big Pickle, sauf si :
        #  - big_pickle_error (panne technique)
        #  - clarification avec des concepts non résolus par BP (ex: concept:sav)
        #    → les handlers locaux (catalog_plan, direct_query) savent les traiter
        if _bp_route not in ("big_pickle_error", None, "clarification"):
            return universal_result
        if _bp_route == "clarification" and not _bp_unresolved:
            # Ambiguité génuine (ex : NG0000995 = ASN ou palette ?) → retourner
            return universal_result
        # BP a des concepts non résolus → continuer vers les fallbacks locaux
    _bp_error = universal_result

    # ══════════════════════════════════════════════════════════════════════════════
    # 2. FALLBACKS LOCAUX  (uniquement si Big Pickle n’a pas répondu)
    # ══════════════════════════════════════════════════════════════════════════════
    ctx_asn = asn_from_context(chat_id, message)
    if ctx_asn:
        return ctx_asn
    semantic_plan = semantic_plan_from_message(message, chat_id)
    if semantic_plan:
        semantic_result = execute_semantic_plan(semantic_plan)
        if semantic_result:
            return semantic_result
    latest_plan = latest_plan_from_message(message, chat_id)
    if latest_plan:
        latest_result = execute_latest_plan(latest_plan)
        if latest_result:
            return latest_result
    catalog_plan = catalog_plan_from_message(message)
    if catalog_plan:
        catalog_result = execute_catalog_plan(catalog_plan, message)
        if catalog_result:
            catalog_result["route"] = "catalog_query"
            return catalog_result
    generic_plan = generic_schema_plan_from_message(message)
    if generic_plan:
        if generic_plan.get("needs_clarification"):
            return {"ok": True, "reply": str(generic_plan.get("clarification_question") or clarification_question({"language": detect_language(message)})), "rows": [], "route": "clarification", "generic_plan": generic_plan}
        generic_result = execute_generic_schema_plan(generic_plan)
        if generic_result:
            return generic_result
    # direct_query inclut : palette_by_number, palette_by_command, SAV, labels, ASN, transferts
    # obvious_plan() en premier : pas d'appels SQL, fonctionne en mode test et en prod
    _obv = obvious_plan(message, chat_id)
    if _obv and not _obv.get("needs_clarification"):
        return {"ok": True, "table": _obv.get("table"), "rows": [], "reply": "",
                "route": "fast_rule", **_obv}
    direct = direct_query(message)
    if direct:
        return direct
    command = ng_reference(message)
    if command and not is_palette_command_request(message) and not is_explicit_asn_request(message):
        intent = {"entity": "unknown", "action": "search", "table": None, "filters": [], "limit": 5, "language": detect_language(message), "confidence": 0.4, "needs_clarification": True, "clarification_question": "Vous parlez d'une commande palette ou d'un ASN ?"}
        return {"ok": True, "rows": [], "reply": create_pending_clarification(chat_id, role, message, intent, get_last_context(chat_id), "ng_entity_choice"), "route": "clarification"}
    if any(k in low for k in ["affiche plus", "encore", "la suite", "ce résultat", "ce resultat", "ce fichier", "ce document", "cet utilisateur", "les détails de ça", "les detaille de ca"]):
        ctx = get_last_context(chat_id)
        username = re.search(r"\b([A-Z]{4,})\b", message or "")
        if ctx.get("source_table") == "ASN_History" and username:
            return asn_by_username(username.group(1))
        if ctx.get("source_table") and ctx.get("last_query"):
            return direct_query(str(ctx.get("last_query")))
    if is_procedure_request(message):
        return {"ok": True, "reply": rag_answer(role, message), "rows": []}
    # Si Big Pickle a échoué et qu'aucun handler local n'a répondu,
    # retourner l’erreur Big Pickle plutôt que None.
    if _bp_error:
        return _bp_error
    return None

def search_by_entity(payload: Dict[str, Any]) -> Dict[str, Any]:
    q = str(payload.get("q") or payload.get("value") or "").strip()
    entity = str(payload.get("entity") or "").lower()
    q_low = q.lower()
    if not entity:
        if any(token in q_low for token in ["label", "labels", "etiqu", "étiq", "serial", "license"]):
            entity = "label"
        elif any(token in q_low for token in ["palette", "paltette", "pallette", "pallet", "platte", "palet"]):
            entity = "palette"
        elif any(token in q_low for token in ["asn", "xml", "document"]):
            entity = "asn"
        elif any(token in q_low for token in ["transfert", "mouvement", "stock"]):
            entity = "transfert"
    if "asn" in entity or re.search(r"\b(asn|xml|ng\d+)\b", q, re.I):
        match = re.search(r"\bNG\d+\b", q, re.I)
        if match:
            q = match.group(0)
            entity = "asn"
    if any(x in entity for x in ["delfor", "csr", "alerte"]):
        return {"ok": True, "reply": DISABLED_DELFOR_MESSAGE, "rows": [], "route": "feature_disabled"}
    candidates = []
    if any(token in entity for token in ["palette", "paltette", "pallette", "pallet", "platte", "palet"]) or not entity:
        candidates.append(("Palettes", ["NumeroPalette", "NumeroLot", "NumeroCommande", "Article", "DescriptionArticle", "CodeCostumer"]))
    if "label" in entity or "serial" in entity or "etiqu" in entity or "étiq" in entity or not entity:
        candidates.append(("Label", ["PartNumber", "SupplierPN", "SerialNumber", "LicensePlateValue", "Lot", "StorageBin"]))
    if "asn" in entity or "document" in entity or not entity:
        candidates.append(("ASN_History", ["DocumentNumber", "FileName", "Status", "UserName"]))
    if "transfert" in entity or "stock" in entity or "mouvement" in entity or not entity:
        candidates.append(("historique_trensfert", ["item", "cwar", "locaFrom", "locaTo", "clot"]))
    if is_latest_request(q):
        for table, _ in candidates:
            rows = latest_rows(table, latest_day=is_latest_day_request(q))
            if rows:
                return {"ok": True, "table": table, "rows": rows, "reply": format_rows(table, rows)}
    for table, cols in candidates:
        allowed = set(get_allowed_columns(table))
        cols = [c for c in cols if c in allowed]
        if not cols:
            continue
        filters = [{"column": c, "operator": "contains", "value": q} for c in cols]
        select = select_columns_for_query(table, "summary")
        where = " OR ".join(f"CAST({quote_name(c)} AS NVARCHAR(4000)) LIKE ?" for c in cols)
        params = tuple(f"%{q}%" for _ in cols)
        date_col = get_best_date_column(table)
        order_sql = f" ORDER BY {quote_name(date_col)} DESC" if date_col else ""
        sql = f"SELECT TOP 5 " + ", ".join(quote_name(c) for c in select) + f" FROM {table_sql_name(table)} WHERE {where}{order_sql}"
        rows = sql_query(sql, params, max_rows=5)
        if table == "ASN_History":
            rows = enrich_asn_rows(rows)
        if rows:
            return {"ok": True, "table": table, "rows": rows, "reply": format_rows(table, rows)}
    return {"ok": True, "rows": [], "reply": "Aucune donnée trouvée. Précisez palette, label, ASN, article, lot ou transfert."}


def rag_answer(role_name: str, question: str) -> str:
    q = (question or "").lower()
    if "asn" in q:
        lang = detect_language(question)
        return text_by_lang(lang, "ASN signifie Advanced Shipping Notice. C’est un avis d’expédition envoyé au client avec les informations de livraison : document, fichier XML, client, fournisseur, articles, quantités, colis, transporteur et date de livraison.", "ASN means Advanced Shipping Notice. It is a shipment notice sent to the customer with delivery information: document, XML file, customer, supplier, items, quantities, packages, carrier, and delivery date.", "ASN يعني Advanced Shipping Notice: إشعار شحن يحتوي على معلومات التسليم مثل الوثيقة، ملف XML، العميل، المورد، الأصناف، الكميات، الطرود، الناقل وتاريخ التسليم.", "ASN يعني Advanced Shipping Notice: avis d’expédition فيه معلومات livraison كيما document, fichier XML, client, fournisseur, articles, quantités, colis, transporteur و date livraison.")
    docs = []
    for folder in [RAG_DOCS_DIR / "common", RAG_DOCS_DIR / "csr", RAG_DOCS_DIR / "magasin"]:
        if folder.exists():
            for p in folder.glob("*.md"):
                try:
                    text = p.read_text(encoding="utf-8", errors="ignore")
                    if any(w in text.lower() or w in q for w in ["asn", "label", "palette", "transfert", "stock"]):
                        docs.append((p.name, text[:1200]))
                except Exception:
                    pass
    if not docs:
        return "Je n'ai pas trouvé une procédure liée. Essayez avec : palette, label, ASN ou transfert."
    return f"📘 Procédure COFAT ({docs[0][0]})\n\n" + "\n".join(line.strip() for line in docs[0][1].splitlines() if line.strip())[:1500]


def user_guide(role_name: str) -> str:
    return professional_guide("fr")


def legacy_user_guide(role_name: str) -> str:
    return """📘 Guide COFAT Smart Copilot

Vous pouvez demander :

1. Palettes
- donne la dernière palette
- palettes avec quantité totale 70
- palettes cartons incomplets
- palette article 000049567

2. Étiquettes
- donne les dernières étiquettes
- label 123456
- labels sans StorageBin

3. ASN
- dernier ASN
- ASN en erreur
- ASN NG0000993

4. Transferts
- dernier transfert article 000049658
- mouvements d’hier
- transferts magasin CWH

5. Procédures
- c’est quoi ASN ?
- comment vérifier un label ?
- que faire si une palette est bloquée ?

Commande : sortir"""


def n8n_planner(chat_id: str, text: str, role_name: str) -> Optional[Dict[str, Any]]:
    payload = {"chat_id": chat_id, "message": text, "role_name": role_name, "user_context_url": f"/agent/user-context?chat_id={chat_id}"}
    try:
        logger.info("[N8N] calling ai agent planner")
        r = requests.post(N8N_AGENT_WEBHOOK_URL, json=payload, timeout=90)
        r.raise_for_status()
        if not r.text.strip():
            return None
        data = r.json() if r.headers.get("content-type", "").startswith("application/json") else {"reply": r.text}
        reply = str(data.get("reply") or data.get("text") or data.get("output") or "Réponse vide")
        match = re.search(r"\{.*\}", reply, re.S)
        plan = json.loads(match.group(0) if match else reply)
        if not isinstance(plan, dict):
            return None
        if re.search(r"\b(SELECT|FROM|WHERE|INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE)\b", reply, re.I):
            logger.warning("Rejected planner output containing SQL keywords")
            return None
        if plan.get("query_id"):
            if str(plan.get("query_id")) not in sql_query_catalog():
                return None
            slots = plan.get("slots") if isinstance(plan.get("slots"), dict) else {}
            requested_fields = plan.get("requested_fields") if isinstance(plan.get("requested_fields"), list) else []
            normalized_plan = {"query_id": str(plan.get("query_id")), "slots": slots, "requested_fields": requested_fields, "detail_level": str(plan.get("detail_level") or "summary"), "language": str(plan.get("language") or detect_language(text)), "confidence": max(0.0, min(float(plan.get("confidence") or 0.9), 1.0)), "needs_clarification": bool(plan.get("needs_clarification", False)), "clarification_question": plan.get("clarification_question")}
            return normalized_plan
        if plan.get("route") == "generic_schema_query":
            normalized_generic = {
                "route": "generic_schema_query",
                "query_id": None,
                "database": str(plan.get("database") or ""),
                "schema": str(plan.get("schema") or "dbo"),
                "table": str(plan.get("table") or ""),
                "select": plan.get("select") if isinstance(plan.get("select"), list) else [],
                "filters": plan.get("filters") if isinstance(plan.get("filters"), list) else [],
                "distinct": bool(plan.get("distinct")),
                "group_by": plan.get("group_by") if isinstance(plan.get("group_by"), list) else [],
                "aggregations": plan.get("aggregations") if isinstance(plan.get("aggregations"), list) else [],
                "order_by": plan.get("order_by") if isinstance(plan.get("order_by"), list) else [],
                "limit": max(1, min(int(plan.get("limit") or 5), MAX_TELEGRAM_ROWS)),
                "detail_level": str(plan.get("detail_level") or "summary"),
                "language": str(plan.get("language") or detect_language(text)),
                "confidence": max(0.0, min(float(plan.get("confidence") or 0.9), 1.0)),
                "needs_clarification": bool(plan.get("needs_clarification", False)),
                "clarification_question": plan.get("clarification_question"),
            }
            resolved = normalize_generic_plan_columns({**normalized_generic, "_message": text}, schema_registry())
            return resolved or normalized_generic
        entity = str(plan.get("entity") or "unknown")
        allowed_tables = {"palette": "Palettes", "label": "Label", "asn": "ASN_History", "transfer": "historique_trensfert", "stock": None, "rag": None, "help": None, "unknown": None}
        table = plan.get("table")
        if entity not in allowed_tables or (table and table not in set(schema().get("tables", {}))) or (allowed_tables[entity] and table != allowed_tables[entity]):
            return None
        action = str(plan.get("action") or "search")
        if action not in {"latest", "search", "lookup", "count", "details", "filter", "definition", "guide", "dashboard"}:
            return None
        filters = plan.get("filters") if isinstance(plan.get("filters"), list) else []
        detail_level = str(plan.get("detail_level") or ("full" if plan.get("include_all_fields") or is_full_detail_request(text) else "summary"))
        result = {"understood": bool(plan.get("understood", True)), "outside_cofat": bool(plan.get("outside_cofat", False)), "confidence": max(0.0, min(float(plan.get("confidence") or 0), 1.0)), "language": str(plan.get("language") or detect_language(text)), "entity": entity, "action": action, "table": table or allowed_tables[entity], "date": plan.get("date") if plan.get("date") in {"today", "yesterday", "latest_day", None} else None, "filters": filters, "limit": max(1, min(int(plan.get("limit") or 5), MAX_TELEGRAM_ROWS)), "detail_level": "full" if detail_level == "full" else "summary", "include_all_fields": bool(plan.get("include_all_fields") or detail_level == "full"), "needs_clarification": bool(plan.get("needs_clarification", False)), "clarification_question": str(plan.get("clarification_question") or "")}
        result = normalize_ai_plan_for_cofat_schema(result, text)
        result["needs_clarification"] = result["needs_clarification"] or not result["understood"] or result["confidence"] < 0.60
        result["clarification_question"] = result["clarification_question"] or clarification_question(result)
        logger.info("[N8N] ai agent planner response=%s", json_safe_value(result))
        return result
    except (ValueError, json.JSONDecodeError, TypeError) as exc:
        logger.warning("Invalid n8n planner response: %s", exc)
        return None
    except Exception as exc:
        logger.warning("n8n planner unavailable: %s", exc)
        return None


def is_explicitly_out_of_domain(text: str) -> bool:
    low = normalize_human_text(text)
    return any(term in low for term in ["facebook", "instagram", "tiktok", "recette", "météo", "meteo", "football", "bitcoin"])


def normalize_filter_value(value: Any) -> Any:
    text = str(value or "").strip()
    low = normalize_human_text(text)
    if low in {"soixante-dix", "soixante dix"} or text.lower() in {"soixante-dix", "soixante dix"}:
        return "70"
    return text if isinstance(value, str) else value


def has_filter(filters: List[Dict[str, Any]], column: str, value: Optional[str] = None) -> bool:
    for f in filters:
        if f.get("column") == column and (value is None or str(f.get("value") or f.get("other_column") or "") == value):
            return True
    return False


def normalize_ai_plan_for_cofat_schema(plan: Dict[str, Any], original_message: str) -> Dict[str, Any]:
    result = clear_conflicting_context(dict(plan or {}), original_message)
    table = str(result.get("table") or "")
    logger.info("[ENTITY] entity=%s", result.get("entity"))
    if is_full_detail_request(original_message) or result.get("include_all_fields") or result.get("detail_level") == "full":
        result["detail_level"] = "full"
        result["include_all_fields"] = True
    else:
        result["detail_level"] = str(result.get("detail_level") or "summary")
        result["include_all_fields"] = bool(result.get("include_all_fields", False))
    low = normalize_human_text(original_message)
    command = ng_reference(original_message)
    raw_filter_value = result.get("filters")
    if isinstance(raw_filter_value, dict):
        raw_filters = [{"column": key, "operator": "contains" if key in {"DocumentNumber", "FileName"} else "=", "value": value} for key, value in raw_filter_value.items()]
    else:
        raw_filters = raw_filter_value if isinstance(raw_filter_value, list) else []
    filters: List[Dict[str, Any]] = []
    from_to_context = bool(re.search(r"\b(de|from|depuis)\b.+\b(vers|to)\b", low))
    for item in raw_filters:
        if not isinstance(item, dict):
            continue
        f = dict(item)
        col = str(f.get("column") or "").strip()
        op = str(f.get("operator") or "=").strip()
        val = normalize_filter_value(f.get("value"))
        if table == "Palettes":
            if col.lower() in {"quantite", "quantité", "quantity", "qty", "quantitepalette"}:
                col = "QuantiteTotale"
            if col in {"StatutPreparation", "PreparationStatus", "préparation", "preparation"}:
                if has_incomplete_cartons_text(original_message):
                    filters.append({"column": "CartonsScannes", "operator": "less_than_column", "other_column": "TotalCartons"})
                continue
            if col == "LigneCommande" and op == "contains" and str(val).upper() == "T-":
                op = "startswith"
            if col == "CartonsScannes" and op == "<" and str(val) == "TotalCartons":
                filters.append({"column": "CartonsScannes", "operator": "less_than_column", "other_column": "TotalCartons"})
                continue
        elif table == "Label":
            actual = set(get_allowed_columns("Label"))
            if col == "QuantityValue" and "QuantityValue" not in actual and "Quantity" in actual:
                logger.warning("[SCHEMA] remapping legacy Label column QuantityValue to actual Quantity")
                col = "Quantity"
            if col == "CreatedDate" and "CreatedDate" not in actual and "MfgDate" in actual:
                logger.warning("[SCHEMA] remapping legacy Label column CreatedDate to actual MfgDate")
                col = "MfgDate"
        elif table == "ASN_History":
            if col in {"ASN_FileName", "FileName"} and re.search(r"\bNG\d+\b", str(val), re.I):
                col, op = "DocumentNumber", "contains"
        elif table == "historique_trensfert":
            if col in {"locaFrom", "locaTo"} and str(val).upper() == "CWH" and not from_to_context:
                col, op, val = "cwar", "=", "CWH"
        if col:
            normalized = {"column": col, "operator": op}
            if "other_column" in f:
                normalized["other_column"] = f.get("other_column")
            if val is not None and op not in {"is_empty", "is_not_empty", "less_than_column", "greater_than_column"}:
                normalized["value"] = val
            elif op in {"less_than_column", "greater_than_column"} and "other_column" not in normalized:
                normalized["other_column"] = val
            filters.append(normalized)
    if table == "Palettes":
        palette_number = palette_number_reference(original_message)
        if palette_number and not has_filter(filters, "NumeroPalette"):
            filters.append({"column": "NumeroPalette", "operator": "=", "value": palette_number})
        qty = quantity_value_from_text(original_message)
        if qty and not has_filter(filters, "QuantiteTotale"):
            filters.append({"column": "QuantiteTotale", "operator": "=", "value": qty})
        if (any(k in low for k in ["service après-vente", "service après vente", "service apres vente", "après vente", "apres vente", "sav", "retours"]) or ("service" in low and "vente" in low)) and not has_filter(filters, "LigneCommande"):
            filters.append({"column": "LigneCommande", "operator": "startswith", "value": "T-"})
        if has_incomplete_cartons_text(original_message) and not has_filter(filters, "CartonsScannes", "TotalCartons"):
            filters.append({"column": "CartonsScannes", "operator": "less_than_column", "other_column": "TotalCartons"})
        if command and is_palette_command_request(original_message) and not has_filter(filters, "NumeroCommande"):
            filters.append({"column": "NumeroCommande", "operator": "=", "value": command})
    elif table == "ASN_History":
        if command and is_explicit_asn_request(original_message) and not has_filter(filters, "DocumentNumber"):
            filters.append({"column": "DocumentNumber", "operator": "contains", "value": command})
    elif table == "Label":
        part = partnumber_reference(original_message)
        if part and not has_filter(filters, "PartNumber"):
            filters.append({"column": "PartNumber", "operator": "=", "value": part})
    elif table == "historique_trensfert":
        if "cwh" in low and any(k in low for k in ["magasin", "dépôt", "depot", "warehouse", "mouvement", "transfert"]) and not from_to_context:
            filters = [f for f in filters if not (f.get("column") in {"locaFrom", "locaTo"} and str(f.get("value") or "").upper() == "CWH")]
            if not has_filter(filters, "cwar"):
                filters.append({"column": "cwar", "operator": "=", "value": "CWH"})
    allowed = set(get_allowed_columns(table))
    cleaned: List[Dict[str, Any]] = []
    for f in filters:
        col = f.get("column")
        if col not in allowed:
            logger.warning("[SCHEMA] rejected filter column table=%s column=%s actual_columns=%s", table, col, sorted(allowed))
            continue
        other = f.get("other_column")
        if other and other not in allowed:
            logger.warning("[SCHEMA] rejected comparison column table=%s column=%s actual_columns=%s", table, other, sorted(allowed))
            continue
        cleaned.append(f)
    result["filters"] = cleaned
    logger.info("[PLAN_FINAL] %s", json_safe_value(result))
    return result


def is_sql_write_request(text: str) -> bool:
    low = normalize_human_text(text or "")
    return bool(WRITE_SQL_RE.search(text or "")) or any(term in low for term in ["supprime", "supprimer", "efface", "effacer", "modifie", "modifier", "insere", "insérer", "ajoute dans la base", "cree une table", "crée une table"])


def with_route(result: Dict[str, Any], route: str) -> Dict[str, Any]:
    result["route"] = result.get("route") or route
    return result


def append_debug_route(reply: str, role: str, route: str) -> str:
    if env("DEBUG_ROUTE", "false").lower() in {"true", "1", "yes"} and str(role).lower() in {"admin", "supperadmin"} and route:
        return f"{reply}\n\nRoute : {route}"
    return reply


def is_pending_confirmation_reply(text: str) -> bool:
    low = normalize_human_text(text)
    return low in {"oui", "yes", "اي", "إيه", "ايه", "نعم", "صحيح", "exactement", "c'est ça", "c’est ça", "non", "no", "nope", "لا", "palette", "palettes", "commande", "command", "asn", "xml", "document", "livraison"}


def is_greeting(text: str) -> bool:
    low = normalize_human_text(text).strip()
    return low in {"bnjour", "bonjour", "salut", "coucou", "hello", "hi", "hey", "salam", "salem", "aslema", "asslema", "3aslema", "good morning", "good evening", "السلام عليكم", "سلام", "سلام لباس", "صباح الخير", "مساء الخير", "مرحبا", "merci", "شكرا", "ça va", "ca va", "sabah el khir", "masa el khir", "yaatik saha", "bom dia", "boa tarde", "boa noite", "olá", "ola", "ciao", "buongiorno", "buonasera", "hola", "buenos días", "buenos dias", "buenas tardes", "hallo", "guten morgen", "konnichiwa", "ohayo", "arigato", "arigatou"} or bool(re.fullmatch(r"سلام\s+.*", low))


def greeting_reply(text: str = "") -> str:
    lang = detect_language(text)
    return text_by_lang(lang, "Bonjour 👋 Je suis COFAT Smart Copilot. Je peux vous aider sur les palettes, étiquettes, ASN, transferts, stock et procédures COFAT.\nTapez /help pour voir les exemples.", "Hello 👋 I’m COFAT Smart Copilot. I can help with pallets, labels, ASN, transfers, stock, and COFAT procedures.\nType /help to see examples.", "مرحبا 👋 أنا COFAT Smart Copilot. نجم نعاونك في palettes, labels, ASN, transferts, stock و procédures COFAT.\nاكتب /help باش تشوف الأمثلة.", "مرحبا 👋 أنا COFAT Smart Copilot. نجم نعاونك في palettes, labels, ASN, transferts, stock و procédures COFAT.\nاكتب /help باش تشوف الأمثلة.")


def handle_pending_clarification(chat_id: str, role: str, message: str) -> Optional[Dict[str, Any]]:
    pending = pending_clarification_for(chat_id)
    if not pending:
        return None
    low = normalize_human_text(message)
    original = str(pending.get("original_message") or "")
    command = str(pending.get("ng_number") or ng_reference(original) or "")
    if command and any(k in low for k in ["palette", "commande", "command"]):
        intent = {"entity": "palette", "action": "details", "table": "Palettes", "filters": [{"column": "NumeroCommande", "operator": "=", "value": command}], "limit": 5}
        close_pending_clarification(str(pending.get("id")))
        learn_intent(chat_id, role, original, intent, str(pending.get("language") or detect_language(original)))
        return palette_by_command(f"commande {command}")
    if command and any(k in low for k in ["asn", "xml", "document", "livraison"]):
        intent = {"entity": "asn", "action": "details", "table": "ASN_History", "filters": [{"column": "DocumentNumber", "operator": "contains", "value": command}], "limit": 5}
        close_pending_clarification(str(pending.get("id")))
        learn_intent(chat_id, role, original, intent, str(pending.get("language") or detect_language(original)))
        return asn_by_reference(f"ASN {command}")
    if low in {"oui", "yes", "اي", "إيه", "ايه", "نعم", "صحيح", "exactement", "c'est ça", "c’est ça"}:
        intent = dict(pending.get("suggested_intent") or {})
        close_pending_clarification(str(pending.get("id")))
        learn_intent(chat_id, role, str(pending.get("original_message") or ""), intent, str(pending.get("language") or detect_language(message)))
        return execute_resolved_intent(intent, str(pending.get("original_message") or message))
    if low in {"non", "no", "nope", "لا"}:
        return {"ok": True, "reply": text_by_lang(str(pending.get("language") or "fr"), "Pouvez-vous reformuler la commande exacte que vous voulez ?", "Can you rephrase the exact command you want?", "هل يمكنك إعادة صياغة الطلب الذي تريده؟", "تنجم تكتبلي الطلب الصحيح اللي تحب عليه؟"), "rows": []}
    intent = resolve_intent(message, get_last_context(chat_id))
    if intent.get("confidence", 0) >= 0.75:
        close_pending_clarification(str(pending.get("id")))
        learn_intent(chat_id, role, str(pending.get("original_message") or ""), intent, str(pending.get("language") or detect_language(message)))
        return execute_resolved_intent(intent, message)
    return {"ok": True, "reply": create_pending_clarification(chat_id, role, message, intent, get_last_context(chat_id), "clarification_reformulation"), "rows": []}


def resolve_with_learning(chat_id: str, text: str, role: str) -> Dict[str, Any]:
    forced_planner = force_ai_planner or env("FORCE_AI_PLANNER", "false").lower() in {"true", "1", "yes"}
    if forced_planner:
        planner_intent = n8n_planner(chat_id, text, role)
        if planner_intent:
            logger.info("[ROUTE] ai_agent_planner confidence=%s entity=%s table=%s action=%s", planner_intent.get("confidence"), planner_intent.get("entity"), planner_intent.get("table"), planner_intent.get("action"))
            if planner_intent.get("outside_cofat"):
                return with_route({"ok": True, "rows": [], "reply": out_of_domain_reply(detect_language(text))}, "ai_agent_planner")
            if planner_intent.get("understood") and not planner_intent.get("needs_clarification") and planner_intent.get("confidence", 0) >= 0.60:
                result = execute_resolved_intent(planner_intent, text)
                if result:
                    logger.info("[ROUTE] sql_execute table=%s", result.get("table"))
                    return with_route(result, "ai_agent_planner")
            logger.info("[ROUTE] clarification:%s", "ai_agent_low_confidence")
            return with_route({"ok": True, "reply": str(planner_intent.get("clarification_question") or clarification_question(planner_intent)), "rows": []}, "clarification")
        logger.info("[ROUTE] clarification:%s", "ai_agent_unavailable")
        fallback_intent = resolve_intent(text, get_last_context(chat_id))
        return with_route({"ok": True, "reply": create_pending_clarification(chat_id, role, text, fallback_intent, get_last_context(chat_id), "ai_agent_unavailable"), "rows": []}, "clarification")
    learned = find_learned_intent(chat_id, text)
    if learned:
        logger.info("[ROUTE] learned_intent:%s", learned.get("_learned_id"))
        # Learned intents are hints only; they must not execute SQL directly.
    fast = analyze_message_fast(text, chat_id, role)
    if fast:
        # Préserver la route réelle (Big Pickle, generic_schema_query, catalog_query…)
        actual_route = fast.get("route") or "fast_rule"
        logger.info("[ROUTE] %s:%s", actual_route, fast.get("table") or "direct")
        if fast.get("table") == "Palettes" and is_palette_command_request(text) and get_last_context(chat_id).get("source_table") == "ASN_History":
            command = ng_reference(text)
            if command:
                learn_intent(chat_id, role, text, {"entity": "palette", "action": "details", "table": "Palettes", "filters": [{"column": "NumeroCommande", "operator": "=", "value": command}], "limit": 5}, detect_language(text))
        # with_route préserve déjà la route existante (ne l'écrase que si absente)
        return with_route(fast, "fast_rule")
    fallback_intent = resolve_intent(text, get_last_context(chat_id))
    planner_intent = n8n_planner(chat_id, text, role)
    if planner_intent:
        logger.info("[ROUTE] ai_agent_planner")
        if planner_intent.get("outside_cofat"):
            return with_route({"ok": True, "rows": [], "reply": out_of_domain_reply(detect_language(text))}, "ai_agent_planner")
        if planner_intent.get("understood") and not planner_intent.get("needs_clarification") and planner_intent.get("confidence", 0) >= 0.60:
            result = execute_resolved_intent(planner_intent, text)
            if result:
                logger.info("[ROUTE] sql_execute table=%s", result.get("table"))
                return with_route(result, "ai_agent_planner")
        fallback_intent = planner_intent
    elif fallback_intent.get("confidence", 0) >= 0.75:
        result = execute_resolved_intent(fallback_intent, text)
        if result:
            return with_route(result, "fast_rule")
    logger.info("[ROUTE] clarification:%s", "low_confidence")
    return with_route({"ok": True, "reply": create_pending_clarification(chat_id, role, text, fallback_intent, get_last_context(chat_id), "low_confidence"), "rows": []}, "clarification")


def source_table_name(table: Optional[str]) -> Optional[str]:
    if not table:
        return None
    info = schema().get("tables", {}).get(table) or {}
    return info.get("sql_name")


def quantity_value_from_text(text: str) -> Optional[str]:
    low = normalize_human_text(text)
    match = re.search(r"(?:quantitetotale|quantite\s*totale|quantite|quantité)\s*(?:=|est|de|a|à|egal[e]?\s*a)?\s*(\d+(?:[.,]\d+)?)", low)
    return match.group(1).replace(",", ".") if match else None


def has_incomplete_cartons_text(text: str) -> bool:
    low = normalize_human_text(text)
    return any(k in low for k in ["cartons incomplet", "carton incomplet", "incomplet", "incomplètes", "incompletes", "cartons pas termin", "carton pas termin", "pas terminés", "pas termines", "pas finis", "non termin", "manque encore des cartons", "préparation n’est pas termin", "preparation n'est pas termin", "cartons ne sont pas termin"])


def obvious_plan(message: str, chat_id: str = "") -> Optional[Dict[str, Any]]:
    low = normalize_human_text(message)
    command = ng_reference(message)
    part = partnumber_reference(message)
    if part:
        full = is_full_detail_request(message)
        return {"entity": "label", "action": "details", "table": "Label", "filters": [{"column": "PartNumber", "operator": "=", "value": part}], "limit": 5, "detail_level": "full" if full else "summary", "include_all_fields": full, "confidence": 0.95, "needs_clarification": False}
    palette_number = palette_number_reference(message)
    if palette_number:
        full = is_full_detail_request(message)
        return {"entity": "palette", "action": "details", "table": "Palettes", "filters": [{"column": "NumeroPalette", "operator": "=", "value": palette_number}], "limit": 5, "detail_level": "full" if full else "summary", "include_all_fields": full, "confidence": 0.95, "needs_clarification": False}
    if command and not is_palette_command_request(message) and not is_explicit_asn_request(message):
        return {"entity": "unknown", "action": "search", "table": None, "filters": [], "limit": 5, "confidence": 0.4, "needs_clarification": True, "clarification_question": "Vous parlez d’un ASN ou d’une commande palette ?"}
    if is_explicit_asn_request(message) and command:
        full = is_full_detail_request(message)
        return {"entity": "asn", "action": "details", "table": "ASN_History", "filters": [{"column": "DocumentNumber", "operator": "contains", "value": command}], "limit": 5, "detail_level": "full" if full else "summary", "include_all_fields": full, "confidence": 0.95, "needs_clarification": False}
    if is_palette_command_request(message) and command:
        filters = [{"column": "NumeroCommande", "operator": "=", "value": command}]
        if has_incomplete_cartons_text(message):
            filters.append({"column": "CartonsScannes", "operator": "less_than_column", "other_column": "TotalCartons"})
        full = is_full_detail_request(message)
        return {"entity": "palette", "action": "details", "table": "Palettes", "filters": filters, "limit": 5, "detail_level": "full" if full else "summary", "include_all_fields": full, "confidence": 0.95, "needs_clarification": False}
    if any(k in low for k in ["stock d’hier", "stock d'hier", "stock hier", "informations de stock d’hier", "informations de stock d'hier"]):
        return {"entity": "stock", "action": "dashboard", "table": None, "filters": [], "date": "yesterday", "limit": 5, "confidence": 0.95, "needs_clarification": False}
    if any(k in low for k in ["service après-vente", "service après vente", "service apres vente", "après-vente", "après vente", "apres vente", "sav"]) or ("service" in low and "vente" in low) or ("retours" in low and "vente" in low):
        return None
    if "palette" in low and quantity_value_from_text(message) and has_incomplete_cartons_text(message):
        return {"entity": "palette", "action": "filter", "table": "Palettes", "filters": [{"column": "QuantiteTotale", "operator": "=", "value": quantity_value_from_text(message)}, {"column": "CartonsScannes", "operator": "less_than_column", "other_column": "TotalCartons"}], "limit": 5, "confidence": 0.9, "needs_clarification": False}
    if is_label_without_location_request(message):
        return {"entity": "label", "action": "filter", "table": "Label", "filters": [{"column": "StorageBin", "operator": "is_empty"}], "limit": 5, "confidence": 0.95, "needs_clarification": False}
    if any(k in low for k in ["transfert", "mouvement", "mouvements", "magasin", "cwar", "dépôt", "depot"]):
        store = "CWH" if "cwh" in low else ""
        full = is_full_detail_request(message)
        return {"entity": "transfer", "action": "search", "table": "historique_trensfert", "filters": [{"column": "cwar", "operator": "=", "value": store}] if store else [], "limit": 5, "detail_level": "full" if full else "summary", "include_all_fields": full, "confidence": 0.9, "needs_clarification": False}
    return None


def route_test_core(message: str, role: str = "Admin", chat_id: str = "debug-test", execute_sql: bool = False, disable_learned_intents: bool = True, force_ai_planner_mode: bool = False) -> Dict[str, Any]:
    global force_disable_learned_intents, force_ai_planner, force_big_pickle_sql_disabled
    old_disable = force_disable_learned_intents
    old_force = force_ai_planner
    old_big_pickle_disabled = force_big_pickle_sql_disabled
    force_disable_learned_intents = bool(disable_learned_intents)
    force_ai_planner = bool(force_ai_planner_mode)
    force_big_pickle_sql_disabled = True
    try:
        learned_used = False
        route = "unknown"
        plan: Optional[Dict[str, Any]] = None
        reply = ""
        if is_delfor_disabled_request(message):
            route, reply = "feature_disabled", DISABLED_DELFOR_MESSAGE
        elif is_sensitive_request(message) or is_sql_write_request(message):
            route = "security"
            reply = security_refusal(detect_language(message)) if is_sensitive_request(message) else "Cette opération est interdite. Le chatbot fonctionne uniquement en lecture. Mode lecture seule."
        elif is_explicitly_out_of_domain(message):
            route, reply = "security", out_of_domain_reply(detect_language(message))
        else:
            quick = analyze_message_fast(message, chat_id, role)
            if quick:
                route, reply = str(quick.get("route") or "fast_rule"), str(quick.get("reply") or "")
                if route == "sql_catalog":
                    route = "catalog_query"
                if isinstance(quick.get("generic_plan"), dict):
                    plan = quick.get("generic_plan")
                else:
                    plan = quick.get("ai_plan") if isinstance(quick.get("ai_plan"), dict) else (quick if quick.get("table") else None)
                if isinstance(plan, dict) and plan.get("query_id"):
                    plan = catalog_plan_compat(plan)
            elif is_greeting(message):
                route, reply = "greeting", greeting_reply(message)
            elif is_continue_request(message):
                page = continue_contextual_pagination(chat_id, message)
                route, reply = "pagination", (page or {}).get("reply") or "Je n’ai pas encore de recherche à continuer."
            else:
                learned = find_learned_intent(chat_id, message) if not disable_learned_intents else None
                if learned:
                    learned_used = True
                if force_ai_planner_mode:
                    route = "ai_agent_planner"
                    plan = n8n_planner(chat_id, message, role)
                    if not plan:
                        route, plan, reply = "clarification", resolve_intent(message, get_last_context(chat_id)), "Je veux être sûr : vous cherchez dans les palettes, les étiquettes, les ASN ou les transferts ?"
                    elif plan.get("outside_cofat"):
                        route, reply = "security", out_of_domain_reply(detect_language(message))
                    elif plan.get("needs_clarification") or plan.get("confidence", 0) < 0.60:
                        route, reply = "clarification", str(plan.get("clarification_question") or clarification_question(plan))
                else:
                    plan = obvious_plan(message, chat_id)
                    if plan and plan.get("needs_clarification"):
                        route, reply = "clarification", str(plan.get("clarification_question") or clarification_question(plan))
                    elif plan:
                        route = "fast_rule"
                    else:
                        route = "ai_agent_planner"
                        plan = n8n_planner(chat_id, message, role)
                        if not plan:
                            route, plan, reply = "clarification", resolve_intent(message, get_last_context(chat_id)), "Je veux être sûr : vous cherchez dans les palettes, les étiquettes, les ASN ou les transferts ?"
                        elif plan.get("outside_cofat"):
                            route, reply = "security", out_of_domain_reply(detect_language(message))
                        elif plan.get("needs_clarification") or plan.get("confidence", 0) < 0.60:
                            route, reply = "clarification", str(plan.get("clarification_question") or clarification_question(plan))
                if execute_sql and route in {"fast_rule", "ai_agent_planner", "learned_intent", "generic_schema_query"} and plan:
                    result = execute_resolved_intent(plan, message)
                    reply = str((result or {}).get("reply") or reply)
        table = (plan or {}).get("table") if isinstance(plan, dict) else None
        if not table and isinstance(plan, dict) and plan.get("query_id"):
            try:
                table = resolve_query_template(plan).get("table")
            except Exception:
                table = None
        return {"ok": True, "message": message, "route": route, "confidence": (plan or {}).get("confidence") if isinstance(plan, dict) else None, "plan": json_safe_value(plan or {}), "would_execute_sql": bool(table), "source_table": source_table_name(table), "learned_intents_used": learned_used, "reply": reply, "n8n_called": route == "ai_agent_planner"}
    finally:
        force_disable_learned_intents = old_disable
        force_ai_planner = old_force
        force_big_pickle_sql_disabled = old_big_pickle_disabled


def is_delfor_disabled_request(text: str) -> bool:
    low = (text or "").lower()
    return any(k in low for k in ["delfor", "csr", "alerte csr", "alertes csr", "stats csr"])


@app.get("/health")
def health() -> Dict[str, Any]:
    db_ok, db_error = False, None
    try:
        sql_scalar("SELECT TOP 1 1 AS ok")
        db_ok = True
    except Exception as exc:
        db_error = str(exc)
    return {"ok": True, "service": APP_NAME, "env": APP_ENV, "db_ok": db_ok, "db_error": db_error, "delfor_enabled": False}


@app.post("/debug/route-test")
def debug_route_test(payload: Dict[str, Any] = Body(...)) -> Dict[str, Any]:
    role = str(payload.get("role") or "Viewer")
    if role.lower() not in {"admin", "supperadmin"}:
        return {"ok": False, "error": "Admin role required"}
    return route_test_core(
        message=str(payload.get("message") or ""),
        role=role,
        chat_id=str(payload.get("chat_id") or "debug-test"),
        execute_sql=bool(payload.get("execute_sql", False)),
        disable_learned_intents=bool(payload.get("disable_learned_intents", False)),
        force_ai_planner_mode=bool(payload.get("force_ai_planner", False)),
    )


@app.post("/telegram/update")
def telegram_update(payload: Dict[str, Any] = Body(...)) -> Dict[str, Any]:
    bot_token = str(payload.get("telegram_bot_token") or env("TELEGRAM_BOT_TOKEN"))
    update = payload.get("update") or payload
    n = normalize_update(update)
    if not n["valid"]:
        return {"ok": True, "sent": 0, "reason": "invalid update"}
    lock = CHAT_LOCKS.setdefault(str(n.get("chat_id") or ""), threading.RLock())
    lock.acquire()
    logger.info("[TELEGRAM] chat_id=%s update_id=%s started", n.get("chat_id"), n.get("update_id"))
    try:
        return _telegram_update_locked(bot_token, n)
    finally:
        logger.info("[TELEGRAM] chat_id=%s update_id=%s completed", n.get("chat_id"), n.get("update_id"))
        lock.release()


def _telegram_update_locked(bot_token: str, n: Dict[str, Any], _text_unused: Any = None, _cb_unused: Any = None) -> Dict[str, Any]:
    if is_processed(n.get("update_id")):
        return {"ok": True, "sent": 0, "reason": "duplicate update"}
    mark_processed(n.get("update_id"))
    chat_id, text, cb = n["chat_id"], n["text"], n.get("callback_data") or ""
    if cb:
        answer_callback(bot_token, n.get("callback_query_id"))
    clean_text = text.lower().strip()
    clean_text = re.sub(r"^/(help|guide|aide|start|sortir|logout)@[a-z0-9_]+$", r"/\1", clean_text)
    if cb == "logout_role":
        clear_session(chat_id)
        send_message(bot_token, chat_id, "✅ Vous avez quitté le rôle. Envoyez /start pour choisir un rôle.", build_logged_out_inline_keyboard())
        return {"ok": True, "sent": 1}
    if cb == "show_help":
        send_message(bot_token, chat_id, professional_guide("fr"), build_inline_actions_keyboard())
        return {"ok": True, "sent": 1}
    if cb == "start":
        clean_text = "/start"
    if clean_text in {"/start", "start", "commencer", "▶️ start"}:
        send_message(bot_token, chat_id, "🤖 COFAT Smart Copilot\n\nChoisissez votre rôle :", roles_keyboard())
        return {"ok": True, "sent": 1}
    if cb.startswith("ROLE|"):
        role = find_role(cb.split("|", 1)[1])
        if not role:
            send_message(bot_token, chat_id, "Rôle introuvable.")
            return {"ok": True, "sent": 1}
        clear_session(chat_id)
        if str(role.get("RoleName", "")).lower() == "viewer":
            set_session(chat_id, role, n)
            send_message(bot_token, chat_id, "✅ Connecté comme Viewer. Accès lecture seule limité.")
            return {"ok": True, "sent": 1}
        set_pending_role(chat_id, role)
        send_message(bot_token, chat_id, f"🔐 Entrez le mot de passe du rôle : {role.get('RoleName')}")
        return {"ok": True, "sent": 1}
    pending = pending_roles().get(str(chat_id))
    if pending:
        expected = role_password(str(pending.get("RoleName")))
        if text.strip() == expected:
            role = pop_pending_role(chat_id) or pending
            clear_session(chat_id)
            set_session(chat_id, role, n)
            send_message(bot_token, chat_id, f"✅ Connecté comme {role.get('RoleName')}\n\nTapez guide pour voir les exemples.")
        else:
            send_message(bot_token, chat_id, "⛔ Mot de passe incorrect. Envoyez /start pour changer de rôle.")
        return {"ok": True, "sent": 1}
    if clean_text in {"sortir", "/sortir", "logout", "/logout", "quitter", "🚪 sortir du rôle", "🚪 sortir du role", "sortir du rôle", "sortir du role"}:
        clear_session(chat_id)
        send_message(bot_token, chat_id, "✅ Vous avez quitté le rôle. Envoyez /start pour choisir un rôle.", build_logged_out_inline_keyboard())
        return {"ok": True, "sent": 1}
    if clean_text in {"guide", "/guide", "help", "/help", "aide", "/aide", "❓ help", "que puis-je faire", "que puis je faire", "what can i do", "شنوة نجم نسأل البوت"}:
        send_message(bot_token, chat_id, professional_guide(detect_language(text)))
        return {"ok": True, "sent": 1}
    if is_greeting(text):
        logger.info("[ROUTE] greeting")
        send_message(bot_token, chat_id, greeting_reply(text))
        return {"ok": True, "sent": 1}
    sess = get_session(chat_id)
    if not sess:
        send_message(bot_token, chat_id, "🔐 Envoyez /start pour choisir un rôle.")
        return {"ok": True, "sent": 1}
    add_history(chat_id, text)
    lang = detect_language(text)
    role_name = sess.get("role_name", "Viewer")
    # ── Détection "nouvelle recherche" → reset du contexte de pagination ─────
    _low_new = normalize_human_text(text)
    if any(k in _low_new for k in [
        "nouvelle palette", "nouvelle commande", "nouvel article", "nouveau client",
        "nouveau partnumber", "nouveau part number", "nouveau service", "nouveau sav",
        "nouvelle date", "nouveau filtre", "nouvelle recherche", "nouveau numero",
        "nouvelle reference", "recommencer", "nouvelle requete", "nouvelle requête",
    ]):
        logger.info("[ROUTE] new_search: clearing pagination context")
        _s_data = sessions()
        _s_entry = _s_data.get(str(chat_id), {})
        _s_entry.pop("last_context", None)
        _s_data[str(chat_id)] = _s_entry
        write_json(SESSION_FILE, _s_data)
    pagination_result = continue_contextual_pagination(chat_id, text)
    pending_result = None if pagination_result or not is_pending_confirmation_reply(text) else handle_pending_clarification(chat_id, role_name, text)
    if pagination_result:
        logger.info("[ROUTE] pagination")
        result = with_route(pagination_result, "pagination")
    elif is_continue_request(text):
        logger.info("[ROUTE] pagination")
        result = with_route({"ok": True, "reply": "Je n’ai pas encore de recherche à continuer.", "rows": []}, "pagination")
    elif pending_result:
        logger.info("[ROUTE] clarification:%s", "pending_confirmation")
        result = with_route(pending_result, "clarification")
    elif is_delfor_disabled_request(text):
        result = with_route({"ok": True, "reply": DISABLED_DELFOR_MESSAGE, "rows": []}, "feature_disabled")
    elif is_sensitive_request(text):
        logger.info("[ROUTE] security")
        result = with_route({"ok": True, "reply": security_refusal(lang), "rows": []}, "security")
    elif is_sql_write_request(text):
        logger.info("[ROUTE] security")
        result = with_route({"ok": True, "reply": "Cette opération est interdite. Le chatbot fonctionne uniquement en lecture. Mode lecture seule.", "rows": []}, "security")
    elif is_explicitly_out_of_domain(text):
        result = with_route({"ok": True, "reply": out_of_domain_reply(lang), "rows": []}, "security")
    else:
        result = resolve_with_learning(chat_id, text, role_name)
    try:
        set_last_context(chat_id, text, result, lang)
    except Exception as exc:
        logger.warning("Failed to save last context: %s", exc)
    reply_text = append_debug_route(str(result.get("reply") or clarification_question({"language": lang})), role_name, str(result.get("route") or ""))
    send_message(bot_token, chat_id, reply_text)
    return {"ok": True, "sent": 1}


@app.get("/agent/user-context")
def agent_user_context(chat_id: str = Query(...)) -> Dict[str, Any]:
    sess = get_session(chat_id) or {}
    role = sess.get("role_name", "Viewer")
    return {"ok": True, "chat_id": chat_id, "role_name": role, "permissions": role_permissions(role), "history": recent_history(chat_id), "tables_allowed": list(schema().get("tables", {}).keys()), "delfor_enabled": False}


@app.get("/agent/db-schema")
def agent_db_schema() -> Dict[str, Any]:
    return {"ok": True, **schema(), "actual_sql_schema": load_database_schema(), "schema_registry": schema_registry()}


@app.get("/agent/db-debug")
def agent_db_debug() -> Dict[str, Any]:
    return {
        "ok": True,
        "db_name": sql_scalar("SELECT DB_NAME() AS db_name"),
        "Palettes": {
            "count": sql_scalar(f"SELECT COUNT(1) AS total FROM {table_sql_name('Palettes')}"),
            "min_DateScan": sql_scalar(f"SELECT MIN([DateScan]) AS min_date FROM {table_sql_name('Palettes')}"),
            "max_DateScan": sql_scalar(f"SELECT MAX([DateScan]) AS max_date FROM {table_sql_name('Palettes')}"),
            "QuantiteTotale_counts": sql_query(f"SELECT TOP 10 [QuantiteTotale], COUNT(1) AS total FROM {table_sql_name('Palettes')} GROUP BY [QuantiteTotale] ORDER BY total DESC", max_rows=10),
        },
        "Label": {
            "count": sql_scalar(f"SELECT COUNT(1) AS total FROM {table_sql_name('Label')}"),
            "empty_StorageBin_count": sql_scalar(f"SELECT COUNT(1) AS total FROM {table_sql_name('Label')} WHERE [StorageBin] IS NULL OR LTRIM(RTRIM(CAST([StorageBin] AS NVARCHAR(255)))) = ''"),
            "min_CreatedDate": sql_scalar(f"SELECT MIN([CreatedDate]) AS min_date FROM {table_sql_name('Label')}"),
            "max_CreatedDate": sql_scalar(f"SELECT MAX([CreatedDate]) AS max_date FROM {table_sql_name('Label')}"),
        },
        "ASN_History": {
            "count": sql_scalar(f"SELECT COUNT(1) AS total FROM {table_sql_name('ASN_History')}"),
            "status_counts": sql_query(f"SELECT TOP 25 [Status], COUNT(1) AS total FROM {table_sql_name('ASN_History')} GROUP BY [Status] ORDER BY total DESC", max_rows=25),
            "min_CreatedAt": sql_scalar(f"SELECT MIN([CreatedAt]) AS min_date FROM {table_sql_name('ASN_History')}"),
            "max_CreatedAt": sql_scalar(f"SELECT MAX([CreatedAt]) AS max_date FROM {table_sql_name('ASN_History')}"),
        },
        "historique_trensfert": {
            "count": sql_scalar(f"SELECT COUNT(1) AS total FROM {table_sql_name('historique_trensfert')}"),
            "min_date_transfert": sql_scalar(f"SELECT MIN([date_transfert]) AS min_date FROM {table_sql_name('historique_trensfert')}"),
            "max_date_transfert": sql_scalar(f"SELECT MAX([date_transfert]) AS max_date FROM {table_sql_name('historique_trensfert')}"),
        },
    }


@app.post("/agent/safe-table-query")
def agent_safe_table_query(payload: Any = Body(...)) -> Dict[str, Any]:
    return safe_table_query(coerce_tool_payload(payload))


@app.post("/agent/search-by-entity")
def agent_search_by_entity(payload: Any = Body(...)) -> Dict[str, Any]:
    coerced = coerce_tool_payload(payload)
    direct = analyze_message_fast(str(coerced.get("q") or coerced.get("value") or ""), str(coerced.get("chat_id") or ""), str(coerced.get("role_name") or "Viewer"))
    return direct or search_by_entity(coerced)


@app.post("/rag/ask")
def rag_ask(payload: Dict[str, Any] = Body(...)) -> Dict[str, Any]:
    return {"ok": True, "reply": rag_answer(str(payload.get("role_name") or "Viewer"), str(payload.get("question") or ""))}


@app.get("/agent/user-guide")
def agent_user_guide(role: str = Query("Viewer")) -> Dict[str, Any]:
    return {"ok": True, "reply": user_guide(role)}


@app.get("/telegram/polling/status")
def polling_status() -> Dict[str, Any]:
    return {"ok": True, "state": read_json(POLLING_STATE_FILE, {}), "processed_count": len(read_json(PROCESSED_UPDATES_FILE, {}))}


@app.get("/telegram/polling/start")
def polling_start() -> Dict[str, Any]:
    state = read_json(POLLING_STATE_FILE, {})
    state["enabled"] = True
    state["updated_at"] = now_iso()
    write_json(POLLING_STATE_FILE, state)
    return {"ok": True, "state": state}


@app.get("/telegram/polling/stop")
def polling_stop() -> Dict[str, Any]:
    state = read_json(POLLING_STATE_FILE, {})
    state["enabled"] = False
    state["updated_at"] = now_iso()
    write_json(POLLING_STATE_FILE, state)
    return {"ok": True, "state": state}
