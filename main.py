import hashlib
import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pyodbc
import requests
from dotenv import load_dotenv
from fastapi import FastAPI, Body, Query
from fastapi.middleware.cors import CORSMiddleware

load_dotenv()

APP_NAME = os.getenv("APP_NAME", "COFAT Smart Copilot V6 FINAL")
BASE_DIR = Path(__file__).resolve().parent
SESSION_FILE = BASE_DIR / os.getenv("SESSION_FILE", "runtime/telegram_sessions.json")
ALERT_STATE_FILE = BASE_DIR / os.getenv("ALERT_STATE_FILE", "runtime/sent_alerts.json")
HISTORY_FILE = BASE_DIR / os.getenv("HISTORY_FILE", "runtime/user_history.json")
LOGIN_ATTEMPTS_FILE = BASE_DIR / os.getenv("LOGIN_ATTEMPTS_FILE", "runtime/login_attempts.json")
ROLE_PERMISSIONS_FILE = BASE_DIR / os.getenv("ROLE_PERMISSIONS_FILE", "config/role_permissions.json")
ALERT_KEY_VERSION = "delfor_group_v3_monitor_new_only"
RAG_DOCS_DIR = BASE_DIR / os.getenv("RAG_DOCS_DIR", "rag_docs")
PALETTE_WORD_RE = re.compile(r"\b(?:pal{1,2}et{1,2}es?|pallets?|plat{1,2}es?|palets?)\b", re.I)
LABEL_WORD_RE = re.compile(r"\b(?:labels?|etiquettes?|étiquettes?|serial|sérial)\b", re.I)
LATEST_QUERY = "__latest__"
BUSINESS_INTENTS = {
    "palette", "label", "asn", "delivery_tracking", "stats_magasin", "stats_csr",
    "delfor_alerts", "delfor_priority", "magasin_alerts", "magasin_preventive",
    "kpi_week", "kpi_client", "daily_report", "history", "health", "roles", "active_sessions", "audit",
}
WRITE_SQL_RE = re.compile(r"\b(INSERT|UPDATE|DELETE|MERGE|CREATE|ALTER|DROP|TRUNCATE|EXEC|EXECUTE|GRANT|REVOKE|BACKUP|RESTORE)\b", re.I)

app = FastAPI(title=APP_NAME)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# -----------------------------
# Small JSON file store
# -----------------------------

def ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def read_json(path: Path, default: Any) -> Any:
    ensure_parent(path)
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def write_json(path: Path, data: Any) -> None:
    ensure_parent(path)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_iso(value: Any) -> Optional[datetime]:
    if not value:
        return None
    try:
        text = str(value).replace("Z", "+00:00")
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def detect_language(text: str) -> str:
    if re.search(r"[\u0600-\u06FF]", text or ""):
        return "ar"
    low = (text or "").lower()
    if any(w in low for w in ["where", "what", "how", "last", "delivery", "pallet", "label", "history"]):
        return "en"
    return "fr"

# -----------------------------
# SQL Server read-only helpers
# -----------------------------

def env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


TABLE_DATABASE_ENV = {
    "TABLE_ROLES": "SQL_DATABASE_USERMANAGEMENT",
    "TABLE_LABEL": "SQL_DATABASE_CWMS",
    "TABLE_PALETTES": "SQL_DATABASE_CWMS",
    "TABLE_HISTORIQUE_TRANSFERT": "SQL_DATABASE_CWMS",
    "TABLE_HISTORIQUE_TRANSFERT_ARCHIVE": "SQL_DATABASE_CWMS",
    "TABLE_ASN_HISTORY": "SQL_DATABASE_EDI",
    "TABLE_DELFOR_GM": "SQL_DATABASE_EDI",
}


def quote_sql_name(name: str) -> str:
    if not re.match(r"^[A-Za-z0-9_]+$", name or ""):
        raise ValueError(f"Invalid SQL object name: {name}")
    return f"[{name}]"


def table(name_env: str, default: str) -> str:
    raw_table = env(name_env, default) or default
    parts = [p.strip(" []") for p in raw_table.split(".") if p.strip(" []")]
    if len(parts) in {2, 3}:
        return ".".join(quote_sql_name(p) for p in parts)
    if len(parts) != 1:
        raise ValueError(f"Invalid SQL object setting for {name_env}: {raw_table}")

    schema = env("SQL_SCHEMA", "dbo") or "dbo"
    table_name = parts[0]
    database = env(TABLE_DATABASE_ENV.get(name_env, ""), "")
    object_parts = [database, schema, table_name] if database else [schema, table_name]
    return ".".join(quote_sql_name(p) for p in object_parts)


def table_source(name_env: str, default: str) -> str:
    return table(name_env, default).replace("[", "").replace("]", "")


def normalize_odbc_connection_string(value: str) -> str:
    normalized = value.strip().strip('"').strip("'")
    replacements = {
        r"Encrypt\s*=\s*True": "Encrypt=yes",
        r"Encrypt\s*=\s*False": "Encrypt=no",
        r"TrustServerCertificate\s*=\s*True": "TrustServerCertificate=yes",
        r"TrustServerCertificate\s*=\s*False": "TrustServerCertificate=no",
        r"Trusted_Connection\s*=\s*True": "Trusted_Connection=yes",
        r"Trusted_Connection\s*=\s*False": "Trusted_Connection=no",
        r"MultipleActiveResultSets\s*=\s*True": "MARS_Connection=yes",
        r"MultipleActiveResultSets\s*=\s*False": "MARS_Connection=no",
    }
    for pattern, replacement in replacements.items():
        normalized = re.sub(pattern, replacement, normalized, flags=re.I)
    return normalized


def sql_connection_string() -> str:
    driver = env("SQL_DRIVER", "ODBC Driver 17 for SQL Server")
    raw_connection = env("DefaultConnectionCWMS") or env("SQL_CONNECTION_STRING")
    if raw_connection:
        raw_connection = normalize_odbc_connection_string(raw_connection)
        if "DRIVER=" not in raw_connection.upper():
            return f"DRIVER={{{driver}}};{raw_connection}"
        return raw_connection

    server = env("SQL_SERVER", "localhost")
    database = env("SQL_DATABASE", "COFAT_SEND_SAMPLE_DB")
    encrypt = env("SQL_ENCRYPT", "no")
    trust_cert = env("SQL_TRUST_SERVER_CERTIFICATE", "yes")
    trusted = env("SQL_TRUSTED_CONNECTION", "yes").lower() in {"yes", "true", "1"}

    parts = [
        f"DRIVER={{{driver}}}",
        f"SERVER={server}",
        f"DATABASE={database}",
        f"Encrypt={encrypt}",
        f"TrustServerCertificate={trust_cert}",
    ]
    if trusted:
        parts.append("Trusted_Connection=yes")
    else:
        parts.append(f"UID={env('SQL_USERNAME')}")
        parts.append(f"PWD={env('SQL_PASSWORD')}")
    return ";".join(parts) + ";"


def assert_readonly_sql(query: str) -> None:
    compact = re.sub(r"\s+", " ", query or "").strip()
    if not compact:
        raise ValueError("Empty SQL query")
    if WRITE_SQL_RE.search(compact):
        raise ValueError("Only read-only SELECT SQL is allowed")
    if re.search(r"\bSELECT\b.+\bINTO\b", compact, flags=re.I):
        raise ValueError("SELECT INTO is not allowed in read-only mode")
    if not re.match(r"^(SELECT|WITH)\b", compact, flags=re.I):
        raise ValueError("Only SELECT/WITH SQL queries are allowed")


def sql_query(query: str, params: Tuple[Any, ...] = (), max_rows: int = 100) -> List[Dict[str, Any]]:
    assert_readonly_sql(query)
    conn = pyodbc.connect(sql_connection_string(), timeout=10)
    try:
        cur = conn.cursor()
        cur.execute(query, params)
        columns = [c[0] for c in cur.description] if cur.description else []
        rows = []
        for row in cur.fetchmany(max_rows):
            item = {}
            for col, value in zip(columns, row):
                if isinstance(value, datetime):
                    item[col] = value.isoformat(sep=" ", timespec="seconds")
                else:
                    item[col] = value
            rows.append(item)
        return rows
    finally:
        conn.close()


def sql_scalar(query: str, params: Tuple[Any, ...] = ()) -> Any:
    assert_readonly_sql(query)
    conn = pyodbc.connect(sql_connection_string(), timeout=10)
    try:
        cur = conn.cursor()
        cur.execute(query, params)
        row = cur.fetchone()
        return row[0] if row else None
    finally:
        conn.close()

# -----------------------------
# Telegram helpers
# -----------------------------

def tg_api(bot_token: str, method: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    if not bot_token or "PASTE" in bot_token:
        return {"ok": False, "description": "telegramBotToken missing in n8n INIT CONFIG"}
    url = f"https://api.telegram.org/bot{bot_token}/{method}"
    try:
        r = requests.post(url, json=payload, timeout=20)
        try:
            return r.json()
        except Exception:
            return {"ok": r.ok, "status_code": r.status_code, "text": r.text[:500]}
    except Exception as exc:
        return {"ok": False, "description": str(exc)}


def send_message(bot_token: str, chat_id: str, text: str, reply_markup: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "chat_id": chat_id,
        "text": text[:3900],
        "disable_web_page_preview": True,
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup
    return tg_api(bot_token, "sendMessage", payload)


def answer_callback(bot_token: str, callback_query_id: Optional[str], text: str = "") -> None:
    if callback_query_id:
        tg_api(bot_token, "answerCallbackQuery", {"callback_query_id": callback_query_id, "text": text[:200]})


def normalize_update(update: Dict[str, Any]) -> Dict[str, Any]:
    if "body" in update and isinstance(update["body"], dict):
        update = update["body"]

    result = {
        "valid": False,
        "chat_id": "",
        "user_id": "",
        "username": "",
        "first_name": "",
        "text": "",
        "callback_data": "",
        "callback_query_id": None,
        "raw": update,
    }

    msg = update.get("message") or update.get("edited_message")
    if msg and msg.get("chat"):
        result.update({
            "valid": True,
            "chat_id": str(msg.get("chat", {}).get("id", "")),
            "user_id": str(msg.get("from", {}).get("id", "")),
            "username": msg.get("from", {}).get("username", ""),
            "first_name": msg.get("from", {}).get("first_name", ""),
            "text": (msg.get("text") or msg.get("caption") or "").strip(),
        })
        return result

    cb = update.get("callback_query")
    if cb:
        chat = (cb.get("message") or {}).get("chat") or {}
        user = cb.get("from") or {}
        result.update({
            "valid": True,
            "chat_id": str(chat.get("id") or user.get("id") or ""),
            "user_id": str(user.get("id", "")),
            "username": user.get("username", ""),
            "first_name": user.get("first_name", ""),
            "text": (cb.get("data") or "").strip(),
            "callback_data": (cb.get("data") or "").strip(),
            "callback_query_id": cb.get("id"),
        })
        return result
    return result

# -----------------------------
# Roles and sessions, no SQL writes
# -----------------------------

def role_key(role_name: str) -> str:
    key = re.sub(r"[^A-Za-z0-9]+", "_", role_name.strip().upper()).strip("_")
    return f"ROLE_PASSWORD_{key}"


def role_password(role_name: str) -> str:
    return env(role_key(role_name), "")


def load_role_permissions() -> Dict[str, Any]:
    return read_json(ROLE_PERMISSIONS_FILE, {})


def get_role_permissions(role_name: str) -> Dict[str, Any]:
    permissions = load_role_permissions()
    if role_name in permissions:
        return permissions[role_name]
    low = (role_name or "").lower()
    for name, cfg in permissions.items():
        if name.lower() == low:
            return cfg
    return {"password_required": True, "commands": ["help", "procedure_rag"], "reports": [], "alerts": [], "automatic_alerts_enabled": False}


def is_viewer_role(role_name: str) -> bool:
    return (role_name or "").strip().lower() == "viewer"


def is_password_required(role_name: str) -> bool:
    return bool(get_role_permissions(role_name).get("password_required", True))


def normalize_command_category(category: str) -> str:
    return (category or "procedure_rag").strip().lower()


def is_command_allowed(role_name: str, command_category: str) -> bool:
    cfg = get_role_permissions(role_name)
    allowed = {normalize_command_category(c) for c in cfg.get("commands", [])}
    return normalize_command_category(command_category) in allowed


COMMAND_EXAMPLES = {
    "health": "health",
    "roles": "roles",
    "active_sessions": "sessions actives",
    "audit": "audit",
    "stats_csr": "stats csr",
    "csr_alerts": "mes alertes csr",
    "delfor_priority_alerts": "alertes P1",
    "stats_magasin": "stats magasin général",
    "palette_search": "palette 260200264",
    "label_search": "label 123456",
    "asn_search": "asn NG0000993",
    "delivery_tracking": "dernier ASN",
    "kpi_week": "kpi semaine",
    "kpi_client": "kpi client 17576",
    "daily_report": "rapport du jour",
    "finance_report": "rapport finance",
    "magasin_alerts": "alertes magasin",
    "incomplete_palettes": "palettes incomplètes",
    "zero_quantity": "quantité zéro",
    "history": "mes dernières questions",
    "procedure_rag": "que faire si t_item est vide ?",
}


def allowed_examples_for_role(role_name: str, limit: int = 6) -> List[str]:
    commands = get_role_permissions(role_name).get("commands", [])
    examples = []
    for command in commands:
        example = COMMAND_EXAMPLES.get(normalize_command_category(command))
        if example and example not in examples:
            examples.append(example)
    return examples[:limit]


def permission_denied_message(role_name: str = "") -> str:
    examples = allowed_examples_for_role(role_name, limit=5)
    if not examples:
        return "⛔ Cette commande n’est pas autorisée pour votre rôle."
    return "⛔ Non autorisé pour votre rôle.\n\nEssayez plutôt : " + " / ".join(examples[:4])


def get_roles() -> List[Dict[str, Any]]:
    roles_table = table("TABLE_ROLES", "Roles")
    rows = sql_query(
        f"SELECT RoleId, RoleName, Description FROM {roles_table} ORDER BY RoleName",
        max_rows=100,
    )
    for r in rows:
        r["password_env_key"] = role_key(str(r.get("RoleName", "")))
        r["password_required"] = is_password_required(str(r.get("RoleName", "")))
        r["password_configured"] = (not r["password_required"]) or bool(role_password(str(r.get("RoleName", ""))))
    return rows


def get_role_by_id(role_id: int) -> Optional[Dict[str, Any]]:
    roles_table = table("TABLE_ROLES", "Roles")
    rows = sql_query(
        f"SELECT TOP 1 RoleId, RoleName, Description FROM {roles_table} WHERE RoleId = ?",
        (role_id,),
        max_rows=1,
    )
    if not rows:
        return None
    rows[0]["password_env_key"] = role_key(str(rows[0].get("RoleName", "")))
    rows[0]["password_required"] = is_password_required(str(rows[0].get("RoleName", "")))
    rows[0]["password_configured"] = (not rows[0]["password_required"]) or bool(role_password(str(rows[0].get("RoleName", ""))))
    return rows[0]


def sessions() -> Dict[str, Any]:
    return read_json(SESSION_FILE, {})


def save_sessions(data: Dict[str, Any]) -> None:
    write_json(SESSION_FILE, data)


def get_session(chat_id: str) -> Optional[Dict[str, Any]]:
    return sessions().get(str(chat_id))


def set_session(chat_id: str, role_id: int, role_name: str, user: Dict[str, Any]) -> Dict[str, Any]:
    data = sessions()
    data[str(chat_id)] = {
        "chat_id": str(chat_id),
        "role_id": role_id,
        "role_name": role_name,
            "username": user.get("username", ""),
            "first_name": user.get("first_name", ""),
            "language": detect_language(user.get("text", "")),
            "login_at": now_iso(),
            "last_activity_at": now_iso(),
        }
    save_sessions(data)
    return data[str(chat_id)]


def clear_session(chat_id: str) -> None:
    data = sessions()
    data.pop(str(chat_id), None)
    pending = read_json(BASE_DIR / "runtime/pending_roles.json", {})
    pending.pop(str(chat_id), None)
    write_json(BASE_DIR / "runtime/pending_roles.json", pending)
    save_sessions(data)


def set_pending_role(chat_id: str, role_id: int, role_name: str) -> None:
    pending = read_json(BASE_DIR / "runtime/pending_roles.json", {})
    pending[str(chat_id)] = {"role_id": role_id, "role_name": role_name, "created_at": now_iso()}
    write_json(BASE_DIR / "runtime/pending_roles.json", pending)


def get_pending_role(chat_id: str) -> Optional[Dict[str, Any]]:
    return read_json(BASE_DIR / "runtime/pending_roles.json", {}).get(str(chat_id))


def clear_pending_role(chat_id: str) -> None:
    pending = read_json(BASE_DIR / "runtime/pending_roles.json", {})
    pending.pop(str(chat_id), None)
    write_json(BASE_DIR / "runtime/pending_roles.json", pending)


def roles_keyboard(roles: List[Dict[str, Any]]) -> Dict[str, Any]:
    buttons = []
    row = []
    for r in roles:
        role_id = r.get("RoleId")
        role_name = str(r.get("RoleName", "Role"))[:30]
        row.append({"text": role_name, "callback_data": f"ROLE|{role_id}"})
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([{"text": "Sortir", "callback_data": "LOGOUT"}])
    return {"inline_keyboard": buttons}


def logged_keyboard() -> Dict[str, Any]:
    return {"inline_keyboard": [[{"text": "Sortir du rôle", "callback_data": "LOGOUT"}]]}


def is_sensitive_text(text: str) -> bool:
    value = (text or "").strip()
    if not value:
        return True
    if len(value) > 200:
        return True
    low = value.lower()
    return any(k in low for k in ["token", "api_key", "apikey", "password", "mot de passe", "bearer ", "sk-"])


def add_user_history(chat_id: str, text: str) -> None:
    if is_sensitive_text(text):
        return
    data = read_json(HISTORY_FILE, {})
    key = str(chat_id)
    items = data.get(key, [])
    items.append({"text": text.strip(), "at": now_iso()})
    data[key] = items[-10:]
    write_json(HISTORY_FILE, data)


def recent_user_history(chat_id: str) -> List[Dict[str, Any]]:
    return list(read_json(HISTORY_FILE, {}).get(str(chat_id), []))[-10:]


def format_history(chat_id: str) -> str:
    items = recent_user_history(chat_id)
    if not items:
        return "🕘 Aucune question récente trouvée."
    lines = ["🕘 Vos dernières questions", ""]
    for i, item in enumerate(reversed(items), 1):
        lines.append(f"{i}. {fmt_value(item.get('text'))}")
    return "\n".join(lines)


def lockout_remaining_seconds(chat_id: str) -> int:
    data = read_json(LOGIN_ATTEMPTS_FILE, {})
    item = data.get(str(chat_id)) or {}
    until = parse_iso(item.get("locked_until"))
    if not until:
        return 0
    remaining = int((until - datetime.now(timezone.utc)).total_seconds())
    return max(0, remaining)


def clear_login_attempts(chat_id: str) -> None:
    data = read_json(LOGIN_ATTEMPTS_FILE, {})
    data.pop(str(chat_id), None)
    write_json(LOGIN_ATTEMPTS_FILE, data)


def record_failed_login(chat_id: str) -> int:
    data = read_json(LOGIN_ATTEMPTS_FILE, {})
    key = str(chat_id)
    item = data.get(key) or {"count": 0}
    item["count"] = int(item.get("count") or 0) + 1
    item["last_failed_at"] = now_iso()
    if item["count"] >= 3:
        item["locked_until"] = (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()
    data[key] = item
    write_json(LOGIN_ATTEMPTS_FILE, data)
    return int(item["count"])

# -----------------------------
# SQL business queries (read-only)
# -----------------------------

def clean_like(value: str) -> str:
    return f"%{value.strip()}%"


def search_palettes(q: str) -> List[Dict[str, Any]]:
    pal = table("TABLE_PALETTES", "Palettes")
    query_value = (q or "").strip()
    select_columns = """
            NumeroPalette, NumeroLot, NumeroCommande, Article, DescriptionArticle,
            CartonsScannes, TotalCartons, QuantiteTotale, Statut, Status1, TypePalette,
            CodeCostumer, DateScan
    """

    if query_value == LATEST_QUERY:
        return sql_query(
            f"""
            SELECT TOP 1
                {select_columns}
            FROM {pal}
            ORDER BY DateScan DESC, NumeroPalette DESC
            """,
            max_rows=1,
        )

    exact_rows = sql_query(
        f"""
        SELECT TOP 10
            {select_columns}
        FROM {pal}
        WHERE CAST(NumeroPalette AS NVARCHAR(200)) = ?
        ORDER BY DateScan DESC
        """,
        (query_value,),
        max_rows=10,
    )
    if exact_rows:
        return exact_rows

    like = clean_like(query_value)
    return sql_query(
        f"""
        SELECT TOP 10
            {select_columns}
        FROM {pal}
        WHERE CAST(NumeroPalette AS NVARCHAR(200)) LIKE ?
           OR CAST(NumeroLot AS NVARCHAR(200)) LIKE ?
           OR CAST(NumeroCommande AS NVARCHAR(200)) LIKE ?
           OR CAST(Article AS NVARCHAR(200)) LIKE ?
           OR CAST(DescriptionArticle AS NVARCHAR(300)) LIKE ?
           OR CAST(Statut AS NVARCHAR(100)) LIKE ?
           OR CAST(Status1 AS NVARCHAR(100)) LIKE ?
           OR CAST(TypePalette AS NVARCHAR(100)) LIKE ?
        ORDER BY DateScan DESC
        """,
        (like, like, like, like, like, like, like, like),
        max_rows=10,
    )


def search_labels(q: str) -> List[Dict[str, Any]]:
    lab = table("TABLE_LABEL", "Label")
    query_value = (q or "").strip()
    if query_value == LATEST_QUERY:
        return sql_query(
            f"""
            SELECT TOP 1
                PartNumber, SupplierPN, SerialNumber, Lot, Status, QuantityValue,
                LicensePlateValue, StorageLocation, PlantCode, StorageBin, ProductionDescription
            FROM {lab}
            ORDER BY
                CASE WHEN TRY_CONVERT(bigint, SerialNumber) IS NULL THEN 1 ELSE 0 END,
                TRY_CONVERT(bigint, SerialNumber) DESC,
                SerialNumber DESC,
                LicensePlateValue DESC
            """,
            max_rows=1,
        )
    return sql_query(
        f"""
        SELECT TOP 10
            PartNumber, SupplierPN, SerialNumber, Lot, Status, QuantityValue,
            LicensePlateValue, StorageLocation, PlantCode, StorageBin, ProductionDescription
        FROM {lab}
        WHERE CAST(PartNumber AS NVARCHAR(200)) LIKE ?
           OR CAST(SupplierPN AS NVARCHAR(200)) LIKE ?
           OR CAST(SerialNumber AS NVARCHAR(200)) LIKE ?
           OR CAST(LicensePlateValue AS NVARCHAR(200)) LIKE ?
           OR CAST(Lot AS NVARCHAR(200)) LIKE ?
        """,
        (clean_like(query_value), clean_like(query_value), clean_like(query_value), clean_like(query_value), clean_like(query_value)),
        max_rows=10,
    )


def search_asn(q: str) -> List[Dict[str, Any]]:
    asn = table("TABLE_ASN_HISTORY", "ASN_History")
    like = clean_like(q)
    return sql_query(
        f"""
        SELECT TOP 10
            FileName, UserName, CreatedAt, Status, DocumentNumber, FileSize
        FROM {asn}
        WHERE CAST(DocumentNumber AS NVARCHAR(200)) LIKE ?
           OR CAST(FileName AS NVARCHAR(300)) LIKE ?
           OR CAST(Status AS NVARCHAR(100)) LIKE ?
           OR CAST(UserName AS NVARCHAR(200)) LIKE ?
           OR CAST(XmlContent AS NVARCHAR(MAX)) LIKE ?
        ORDER BY CreatedAt DESC
        """,
        (like, like, like, like, like),
        max_rows=10,
    )


def grouped_delfor_alerts(max_rows: int = 50, start_date: Optional[datetime] = None, end_date: Optional[datetime] = None) -> List[Dict[str, Any]]:
    """Return real DELFOR GM data-quality alerts, grouped by business key.

    Important V6 rules:
    - We DO NOT send one alert per SQL row.
    - We group by CustomerCode + PartNumber + CustomerPart + t_aitc + t_item + problem type.
    - We keep real t_aitc separated from ClientPartNumber. If t_aitc is empty but PartNumber exists,
      the bot must not display PartNumber as if it were t_aitc.
    - Automatic monitoring uses AlertKey and baseline state to avoid sending old anomalies repeatedly.
    """
    delfor = table("TABLE_DELFOR_GM", "DelforGM")
    date_filter = ""
    date_params: Tuple[Any, ...] = ()
    if start_date and end_date:
        date_filter = "WHERE DeliveryDate >= ? AND DeliveryDate < ?"
        date_params = (start_date, end_date)
    latest_delivery = get_latest_delfor_delivery_date()
    next_delivery_ref = start_date or (day_bounds(latest_delivery)[0] if latest_delivery else datetime(1900, 1, 1))
    params: Tuple[Any, ...] = date_params + (next_delivery_ref, next_delivery_ref, next_delivery_ref)
    query = f"""
    WITH CleanDelfor AS (
        SELECT
            NULLIF(LTRIM(RTRIM(CAST(CustomerCode AS NVARCHAR(200)))), '') AS CustomerCode,
            CustomerName,
            NULLIF(LTRIM(RTRIM(CAST(PartNumber AS NVARCHAR(200)))), '') AS PartNumber,
            NULLIF(LTRIM(RTRIM(CAST(CustomerPart AS NVARCHAR(200)))), '') AS CustomerPart,
            NULLIF(LTRIM(RTRIM(CAST(t_aitc AS NVARCHAR(200)))), '') AS TAitc,
            NULLIF(LTRIM(RTRIM(CAST(t_item AS NVARCHAR(200)))), '') AS TItem,
            TRY_CONVERT(decimal(18, 3), QuantityValue) AS Qty,
            DeliveryDate
        FROM {delfor}
        {date_filter}
    ), BasicProblems AS (
        SELECT
            CASE
                WHEN TItem IS NULL AND TAitc IS NULL THEN 'MISSING_T_ITEM_AND_T_AITC'
                WHEN TItem IS NULL THEN 'MISSING_T_ITEM'
                WHEN TAitc IS NULL THEN 'MISSING_T_AITC'
                WHEN TAitc <> PartNumber THEN 'TAITC_DIFF_PARTNUMBER'
            END AS AlertType,
            CustomerCode,
            MAX(CustomerName) AS CustomerName,
            PartNumber,
            CustomerPart,
            TAitc,
            COALESCE(TAitc, PartNumber) AS ClientPartNumber,
            TItem AS CofatItem,
            COUNT(*) AS RowsCount,
            SUM(ISNULL(Qty, 0)) AS TotalQuantity,
            MIN(DeliveryDate) AS FirstDeliveryDate,
            MIN(CASE WHEN DeliveryDate >= ? THEN DeliveryDate END) AS NextDeliveryDate,
            MAX(DeliveryDate) AS LastDeliveryDate,
            CASE
                WHEN TItem IS NULL AND TAitc IS NULL THEN 't_item COFAT et t_aitc client sont manquants'
                WHEN TItem IS NULL THEN 't_item COFAT manquant'
                WHEN TAitc IS NULL THEN 't_aitc client manquant'
                WHEN TAitc <> PartNumber THEN 't_aitc différent du PartNumber client'
            END AS Problem
        FROM CleanDelfor
        WHERE CustomerCode IS NOT NULL
          AND PartNumber IS NOT NULL
          AND (
              TItem IS NULL
              OR TAitc IS NULL
              OR (TAitc IS NOT NULL AND TAitc <> PartNumber)
          )
        GROUP BY
            CustomerCode,
            PartNumber,
            CustomerPart,
            TAitc,
            TItem,
            CASE
                WHEN TItem IS NULL AND TAitc IS NULL THEN 'MISSING_T_ITEM_AND_T_AITC'
                WHEN TItem IS NULL THEN 'MISSING_T_ITEM'
                WHEN TAitc IS NULL THEN 'MISSING_T_AITC'
                WHEN TAitc <> PartNumber THEN 'TAITC_DIFF_PARTNUMBER'
            END,
            CASE
                WHEN TItem IS NULL AND TAitc IS NULL THEN 't_item COFAT et t_aitc client sont manquants'
                WHEN TItem IS NULL THEN 't_item COFAT manquant'
                WHEN TAitc IS NULL THEN 't_aitc client manquant'
                WHEN TAitc <> PartNumber THEN 't_aitc différent du PartNumber client'
            END
    ), SamePartMultipleTItemKeys AS (
        SELECT CustomerCode, PartNumber
        FROM CleanDelfor
        WHERE CustomerCode IS NOT NULL AND PartNumber IS NOT NULL AND TItem IS NOT NULL
        GROUP BY CustomerCode, PartNumber
        HAVING COUNT(DISTINCT TItem) > 1
    ), SamePartMultipleTItem AS (
        SELECT
            'SAME_PARTNUMBER_MULTIPLE_TITEM' AS AlertType,
            d.CustomerCode,
            MAX(d.CustomerName) AS CustomerName,
            d.PartNumber,
            d.CustomerPart,
            d.TAitc,
            COALESCE(d.TAitc, d.PartNumber) AS ClientPartNumber,
            d.TItem AS CofatItem,
            COUNT(*) AS RowsCount,
            SUM(ISNULL(d.Qty, 0)) AS TotalQuantity,
            MIN(d.DeliveryDate) AS FirstDeliveryDate,
            MIN(CASE WHEN d.DeliveryDate >= ? THEN d.DeliveryDate END) AS NextDeliveryDate,
            MAX(d.DeliveryDate) AS LastDeliveryDate,
            'Même PartNumber client lié à plusieurs t_item COFAT' AS Problem
        FROM CleanDelfor d
        INNER JOIN SamePartMultipleTItemKeys k ON k.CustomerCode = d.CustomerCode AND k.PartNumber = d.PartNumber
        GROUP BY d.CustomerCode, d.PartNumber, d.CustomerPart, d.TAitc, d.TItem, COALESCE(d.TAitc, d.PartNumber)
    ), SameTItemMultiplePartKeys AS (
        SELECT CustomerCode, TItem
        FROM CleanDelfor
        WHERE CustomerCode IS NOT NULL AND PartNumber IS NOT NULL AND TItem IS NOT NULL
        GROUP BY CustomerCode, TItem
        HAVING COUNT(DISTINCT PartNumber) > 1
    ), SameTItemMultiplePart AS (
        SELECT
            'SAME_TITEM_MULTIPLE_PARTNUMBER' AS AlertType,
            d.CustomerCode,
            MAX(d.CustomerName) AS CustomerName,
            d.PartNumber,
            d.CustomerPart,
            d.TAitc,
            COALESCE(d.TAitc, d.PartNumber) AS ClientPartNumber,
            d.TItem AS CofatItem,
            COUNT(*) AS RowsCount,
            SUM(ISNULL(d.Qty, 0)) AS TotalQuantity,
            MIN(d.DeliveryDate) AS FirstDeliveryDate,
            MIN(CASE WHEN d.DeliveryDate >= ? THEN d.DeliveryDate END) AS NextDeliveryDate,
            MAX(d.DeliveryDate) AS LastDeliveryDate,
            'Même t_item COFAT lié à plusieurs PartNumber client' AS Problem
        FROM CleanDelfor d
        INNER JOIN SameTItemMultiplePartKeys k ON k.CustomerCode = d.CustomerCode AND k.TItem = d.TItem
        GROUP BY d.CustomerCode, d.PartNumber, d.CustomerPart, d.TAitc, d.TItem, COALESCE(d.TAitc, d.PartNumber)
    )
    SELECT TOP ({int(max_rows)}) * FROM (
        SELECT * FROM BasicProblems
        UNION ALL SELECT * FROM SamePartMultipleTItem
        UNION ALL SELECT * FROM SameTItemMultiplePart
    ) x
    ORDER BY RowsCount DESC, CustomerCode, PartNumber, CofatItem
    """
    rows = sql_query(query, params=params, max_rows=max_rows)
    for r in rows:
        raw_key = "|".join(str(r.get(k) or "") for k in [
            "AlertType", "CustomerCode", "PartNumber", "CustomerPart", "TAitc", "CofatItem"
        ])
        signature = "|".join(str(r.get(k) or "") for k in [
            "RowsCount", "TotalQuantity", "FirstDeliveryDate", "LastDeliveryDate"
        ])
        r["ProblemType"] = r.get("AlertType")
        r["AlertKey"] = raw_key
        r["AlertHash"] = hashlib.sha1(raw_key.encode("utf-8")).hexdigest()[:16]
        r["AlertRawKey"] = raw_key
        r["AlertSignature"] = signature
    return rows

def stats_csr() -> Dict[str, Any]:
    delfor = table("TABLE_DELFOR_GM", "DelforGM")
    row = sql_query(
        f"""
        SELECT
            COUNT(*) AS TotalLines,
            SUM(CASE WHEN t_item IS NULL OR LTRIM(RTRIM(CAST(t_item AS NVARCHAR(200)))) = '' THEN 1 ELSE 0 END) AS MissingTItem,
            SUM(CASE WHEN t_aitc IS NULL OR LTRIM(RTRIM(CAST(t_aitc AS NVARCHAR(200)))) = '' THEN 1 ELSE 0 END) AS MissingTAitc,
            SUM(CASE WHEN PartNumber IS NULL OR LTRIM(RTRIM(CAST(PartNumber AS NVARCHAR(200)))) = '' THEN 1 ELSE 0 END) AS MissingPartNumber,
            SUM(CASE WHEN CustomerPart IS NULL OR LTRIM(RTRIM(CAST(CustomerPart AS NVARCHAR(200)))) = '' THEN 1 ELSE 0 END) AS MissingCustomerPart,
            COUNT(DISTINCT CustomerCode) AS Customers
        FROM {delfor}
        """,
        max_rows=1,
    )[0]
    total = int(row.get("TotalLines") or 0)
    bad = int(row.get("MissingTItem") or 0) + int(row.get("MissingTAitc") or 0) + int(row.get("MissingPartNumber") or 0) + int(row.get("MissingCustomerPart") or 0)
    row["DataQualityRate"] = round(max(0, 100 - (bad / max(total, 1) * 100)), 2)
    return row


def stats_magasin() -> Dict[str, Any]:
    pal = table("TABLE_PALETTES", "Palettes")
    row = sql_query(
        f"""
        SELECT
            COUNT(*) AS TotalPalettes,
            SUM(CASE WHEN UPPER(CAST(TypePalette AS NVARCHAR(50))) = 'SN' THEN 1 ELSE 0 END) AS PalettesSN,
            SUM(CASE WHEN UPPER(CAST(TypePalette AS NVARCHAR(50))) IN ('SWMS','CWMS') OR UPPER(CAST(Status1 AS NVARCHAR(50))) IN ('SWMS','CWMS') THEN 1 ELSE 0 END) AS PalettesSWMS_CWMS,
            SUM(CASE WHEN QuantiteTotale IS NULL OR TRY_CONVERT(decimal(18,3), QuantiteTotale) = 0 THEN 1 ELSE 0 END) AS QuantityZero,
            SUM(CASE WHEN NumeroLot IS NULL OR LTRIM(RTRIM(CAST(NumeroLot AS NVARCHAR(200)))) = '' THEN 1 ELSE 0 END) AS MissingLot,
            SUM(CASE WHEN TRY_CONVERT(decimal(18,3), CartonsScannes) < TRY_CONVERT(decimal(18,3), TotalCartons) THEN 1 ELSE 0 END) AS IncompleteCartons
        FROM {pal}
        """,
        max_rows=1,
    )[0]

    # Optional label stats: if Label table/columns have an issue, do not block magasin stats.
    try:
        lab = table("TABLE_LABEL", "Label")
        lab_row = sql_query(
            f"""
            SELECT
                COUNT(*) AS TotalLabels,
                SUM(CASE WHEN SerialNumber IS NULL OR LTRIM(RTRIM(CAST(SerialNumber AS NVARCHAR(200)))) = '' THEN 1 ELSE 0 END) AS LabelsWithoutSerial,
                SUM(CASE WHEN StorageBin IS NULL OR LTRIM(RTRIM(CAST(StorageBin AS NVARCHAR(200)))) = '' THEN 1 ELSE 0 END) AS LabelsWithoutStorageBin,
                SUM(CASE WHEN Status IS NULL OR LTRIM(RTRIM(CAST(Status AS NVARCHAR(100)))) = '' THEN 1 ELSE 0 END) AS LabelsWithoutStatus
            FROM {lab}
            """,
            max_rows=1,
        )[0]
        row.update(lab_row)
    except Exception:
        row.update({"TotalLabels": "N/A", "LabelsWithoutSerial": "N/A", "LabelsWithoutStorageBin": "N/A", "LabelsWithoutStatus": "N/A"})
    return row


def top_delfor_customers(max_rows: int = 5, q: str = "") -> List[Dict[str, Any]]:
    delfor = table("TABLE_DELFOR_GM", "DelforGM")
    where = ""
    params: Tuple[Any, ...] = ()
    if q:
        where = "WHERE CAST(CustomerCode AS NVARCHAR(200)) LIKE ? OR CAST(CustomerName AS NVARCHAR(200)) LIKE ?"
        params = (clean_like(q), clean_like(q))
    return sql_query(
        f"""
        SELECT TOP ({int(max_rows)})
            CustomerCode,
            MAX(CustomerName) AS CustomerName,
            COUNT(*) AS TotalLines,
            SUM(CASE WHEN t_item IS NULL OR LTRIM(RTRIM(CAST(t_item AS NVARCHAR(200)))) = '' THEN 1 ELSE 0 END) AS MissingTItem,
            SUM(CASE WHEN t_aitc IS NULL OR LTRIM(RTRIM(CAST(t_aitc AS NVARCHAR(200)))) = '' THEN 1 ELSE 0 END) AS MissingTAitc,
            SUM(CASE WHEN CustomerPart IS NULL OR LTRIM(RTRIM(CAST(CustomerPart AS NVARCHAR(200)))) = '' THEN 1 ELSE 0 END) AS MissingCustomerPart
        FROM {delfor}
        {where}
        GROUP BY CustomerCode
        ORDER BY (SUM(CASE WHEN t_item IS NULL OR LTRIM(RTRIM(CAST(t_item AS NVARCHAR(200)))) = '' THEN 1 ELSE 0 END)
               + SUM(CASE WHEN t_aitc IS NULL OR LTRIM(RTRIM(CAST(t_aitc AS NVARCHAR(200)))) = '' THEN 1 ELSE 0 END)
               + SUM(CASE WHEN CustomerPart IS NULL OR LTRIM(RTRIM(CAST(CustomerPart AS NVARCHAR(200)))) = '' THEN 1 ELSE 0 END)) DESC
        """,
        params,
        max_rows=max_rows,
    )


def top_delfor_customers_for_period(start: datetime, end: datetime, max_rows: int = 5) -> List[Dict[str, Any]]:
    delfor = table("TABLE_DELFOR_GM", "DelforGM")
    return sql_query(
        f"""
        SELECT TOP ({int(max_rows)})
            CustomerCode,
            MAX(CustomerName) AS CustomerName,
            COUNT(*) AS TotalLines,
            SUM(CASE WHEN t_item IS NULL OR LTRIM(RTRIM(CAST(t_item AS NVARCHAR(200)))) = '' THEN 1 ELSE 0 END) AS MissingTItem,
            SUM(CASE WHEN t_aitc IS NULL OR LTRIM(RTRIM(CAST(t_aitc AS NVARCHAR(200)))) = '' THEN 1 ELSE 0 END) AS MissingTAitc,
            SUM(CASE WHEN CustomerPart IS NULL OR LTRIM(RTRIM(CAST(CustomerPart AS NVARCHAR(200)))) = '' THEN 1 ELSE 0 END) AS MissingCustomerPart
        FROM {delfor}
        WHERE DeliveryDate >= ? AND DeliveryDate < ?
        GROUP BY CustomerCode
        ORDER BY (SUM(CASE WHEN t_item IS NULL OR LTRIM(RTRIM(CAST(t_item AS NVARCHAR(200)))) = '' THEN 1 ELSE 0 END)
               + SUM(CASE WHEN t_aitc IS NULL OR LTRIM(RTRIM(CAST(t_aitc AS NVARCHAR(200)))) = '' THEN 1 ELSE 0 END)
               + SUM(CASE WHEN CustomerPart IS NULL OR LTRIM(RTRIM(CAST(CustomerPart AS NVARCHAR(200)))) = '' THEN 1 ELSE 0 END)) DESC
        """,
        (start, end),
        max_rows=max_rows,
    )


def priority_counts(alerts: Optional[List[Dict[str, Any]]] = None) -> Dict[str, int]:
    alerts = alerts if alerts is not None else prioritized_delfor_alerts(max_rows=200)
    return {
        "P1": sum(1 for a in alerts if a.get("Priority") == "P1"),
        "P2": sum(1 for a in alerts if a.get("Priority") == "P2"),
        "P3": sum(1 for a in alerts if a.get("Priority") == "P3"),
    }


def magasin_extra_stats() -> Dict[str, Any]:
    pal = table("TABLE_PALETTES", "Palettes")
    rows = sql_query(
        f"""
        SELECT
            SUM(CASE WHEN TypePalette IS NULL OR LTRIM(RTRIM(CAST(TypePalette AS NVARCHAR(100)))) = '' THEN 1 ELSE 0 END) AS MissingTypePalette,
            SUM(CASE WHEN Statut IS NULL OR LTRIM(RTRIM(CAST(Statut AS NVARCHAR(100)))) = '' THEN 1 ELSE 0 END) AS MissingStatut,
            SUM(CASE WHEN UPPER(CAST(Statut AS NVARCHAR(100))) IN ('READY','PRET','PRÊT','OK','VALID') OR TRY_CONVERT(decimal(18,3), CartonsScannes) >= TRY_CONVERT(decimal(18,3), TotalCartons) THEN 1 ELSE 0 END) AS PalettesReady,
            SUM(CASE WHEN TRY_CONVERT(decimal(18,3), CartonsScannes) < TRY_CONVERT(decimal(18,3), TotalCartons) THEN 1 ELSE 0 END) AS PalettesIncomplete
        FROM {pal}
        """,
        max_rows=1,
    )
    return rows[0] if rows else {}


def magasin_quality_alerts(max_rows: int = 20, preventive_only: bool = False) -> List[Dict[str, Any]]:
    pal = table("TABLE_PALETTES", "Palettes")
    conditions = [
        "TRY_CONVERT(decimal(18,3), QuantiteTotale) = 0",
        "TRY_CONVERT(decimal(18,3), CartonsScannes) < TRY_CONVERT(decimal(18,3), TotalCartons)",
    ]
    if not preventive_only:
        conditions.extend([
            "TypePalette IS NULL OR LTRIM(RTRIM(CAST(TypePalette AS NVARCHAR(100)))) = ''",
            "Statut IS NULL OR LTRIM(RTRIM(CAST(Statut AS NVARCHAR(100)))) = ''",
            "NumeroLot IS NULL OR LTRIM(RTRIM(CAST(NumeroLot AS NVARCHAR(200)))) = ''",
        ])
    where = " OR ".join(f"({c})" for c in conditions)
    rows = sql_query(
        f"""
        SELECT TOP ({int(max_rows)})
            NumeroPalette,
            Article,
            TypePalette,
            CartonsScannes,
            TotalCartons,
            QuantiteTotale,
            NumeroLot,
            Statut,
            Status1,
            DateScan,
            CASE
                WHEN TRY_CONVERT(decimal(18,3), QuantiteTotale) = 0 THEN 'QUANTITE_ZERO'
                WHEN TRY_CONVERT(decimal(18,3), CartonsScannes) < TRY_CONVERT(decimal(18,3), TotalCartons) THEN 'CARTONS_INCOMPLETS'
                WHEN TypePalette IS NULL OR LTRIM(RTRIM(CAST(TypePalette AS NVARCHAR(100)))) = '' THEN 'TYPE_PALETTE_MANQUANT'
                WHEN Statut IS NULL OR LTRIM(RTRIM(CAST(Statut AS NVARCHAR(100)))) = '' THEN 'STATUT_MANQUANT'
                WHEN NumeroLot IS NULL OR LTRIM(RTRIM(CAST(NumeroLot AS NVARCHAR(200)))) = '' THEN 'LOT_MANQUANT'
                ELSE 'CONTROLE_MAGASIN'
            END AS ProblemType
        FROM {pal}
        WHERE {where}
        ORDER BY DateScan DESC
        """,
        max_rows=max_rows,
    )
    if not preventive_only:
        lab = table("TABLE_LABEL", "Label")
        label_rows = sql_query(
            f"""
            SELECT TOP 3
                ProblemType,
                COUNT(*) AS RowsCount
            FROM (
                SELECT CASE
                    WHEN StorageBin IS NULL OR LTRIM(RTRIM(CAST(StorageBin AS NVARCHAR(200)))) = '' THEN 'LABEL_STORAGEBIN_MANQUANT'
                    WHEN SerialNumber IS NULL OR LTRIM(RTRIM(CAST(SerialNumber AS NVARCHAR(200)))) = '' THEN 'LABEL_SERIAL_MANQUANT'
                    WHEN Status IS NULL OR LTRIM(RTRIM(CAST(Status AS NVARCHAR(100)))) = '' THEN 'LABEL_STATUS_MANQUANT'
                END AS ProblemType
                FROM {lab}
                WHERE StorageBin IS NULL OR LTRIM(RTRIM(CAST(StorageBin AS NVARCHAR(200)))) = ''
                   OR SerialNumber IS NULL OR LTRIM(RTRIM(CAST(SerialNumber AS NVARCHAR(200)))) = ''
                   OR Status IS NULL OR LTRIM(RTRIM(CAST(Status AS NVARCHAR(100)))) = ''
            ) x
            WHERE ProblemType IS NOT NULL
            GROUP BY ProblemType
            ORDER BY RowsCount DESC
            """,
            max_rows=3,
        )
        rows.extend(label_rows)
    return rows[:max_rows]


def format_magasin_alerts(rows: List[Dict[str, Any]], title: str = "⚠️ Alerte Magasin") -> str:
    if not rows:
        return "✅ Aucune alerte magasin détectée."
    parts = [title]
    labels = {
        "QUANTITE_ZERO": "quantité totale à zéro",
        "CARTONS_INCOMPLETS": "cartons incomplets",
        "TYPE_PALETTE_MANQUANT": "TypePalette manquant",
        "STATUT_MANQUANT": "Statut manquant",
        "LOT_MANQUANT": "NumeroLot manquant",
        "LABEL_STORAGEBIN_MANQUANT": "labels sans StorageBin",
        "LABEL_SERIAL_MANQUANT": "labels sans SerialNumber",
        "LABEL_STATUS_MANQUANT": "labels sans Status",
    }
    for r in rows[:8]:
        problem = labels.get(str(r.get("ProblemType")), fmt_value(r.get("ProblemType")))
        if r.get("NumeroPalette"):
            parts.append(
                f"\nPalette : {fmt_value(r.get('NumeroPalette'))}\n"
                f"Article : {fmt_value(r.get('Article'))}\n"
                f"Problème : {problem}\n"
                f"Cartons scannés : {fmt_value(r.get('CartonsScannes'))}\n"
                f"Total cartons : {fmt_value(r.get('TotalCartons'))}\n"
                f"Action : vérifier avant expédition."
            )
        else:
            parts.append(f"\nProblème : {problem}\nLignes regroupées : {fmt_value(r.get('RowsCount'))}\nAction : corriger les labels concernés.")
    return "\n".join(parts)


def asn_rows_for_tracking(q: str, max_rows: int = 10) -> List[Dict[str, Any]]:
    asn = table("TABLE_ASN_HISTORY", "ASN_History")
    low = (q or "").lower().strip()
    if "dernier" in low or "last" in low:
        where = "1=1"
        params: Tuple[Any, ...] = ()
    elif "erreur" in low or "error" in low or "failed" in low:
        where = "UPPER(CAST(Status AS NVARCHAR(100))) NOT IN ('SENT','OK','SUCCESS','VALID')"
        params = ()
    elif "jour" in low or "today" in low:
        ref = get_latest_asn_date()
        if not ref:
            return []
        start, end = day_bounds(ref)
        where = "CreatedAt >= ? AND CreatedAt < ?"
        params = (start, end)
    else:
        where = "CAST(DocumentNumber AS NVARCHAR(200)) LIKE ? OR CAST(FileName AS NVARCHAR(300)) LIKE ? OR CAST(Status AS NVARCHAR(100)) LIKE ?"
        params = (clean_like(q), clean_like(q), clean_like(q))
    return sql_query(
        f"""
        SELECT TOP ({int(max_rows)})
            DocumentNumber, Status, CreatedAt, FileName, UserName, FileSize
        FROM {asn}
        WHERE {where}
        ORDER BY CreatedAt DESC
        """,
        params,
        max_rows=max_rows,
    )


def format_delivery_tracking(rows: List[Dict[str, Any]], q: str) -> str:
    if not rows:
        return f"❌ Aucun ASN / livraison trouvé pour : {q}"
    parts = ["🚚 Suivi ASN / Livraison"]
    for r in rows[:5]:
        status = str(r.get("Status") or "").upper()
        if status in {"SENT", "OK", "SUCCESS", "VALID"}:
            interpretation = "L'ASN a été généré et envoyé au client."
        elif status:
            interpretation = "L'ASN nécessite une vérification du statut."
        else:
            interpretation = "Statut ASN non renseigné."
        parts.append(
            f"\nDocument : {fmt_value(r.get('DocumentNumber'))}\n"
            f"Statut : {fmt_value(r.get('Status'))}\n"
            f"Créé par : {fmt_value(r.get('UserName'))}\n"
            f"Date : {fmt_value(r.get('CreatedAt'))}\n"
            f"Fichier : {fmt_value(r.get('FileName'))}\n"
            f"Interprétation :\n{interpretation}"
        )
    return "\n".join(parts)


def day_bounds(ref: datetime) -> Tuple[datetime, datetime]:
    start = datetime(ref.year, ref.month, ref.day)
    return start, start + timedelta(days=1)


def week_bounds_ending(ref: datetime) -> Tuple[datetime, datetime]:
    day_start, day_end = day_bounds(ref)
    return day_start - timedelta(days=6), day_end


def date_label(value: Optional[datetime]) -> str:
    return value.date().isoformat() if isinstance(value, datetime) else "-"


def period_label(start: Optional[datetime], end_exclusive: Optional[datetime]) -> str:
    if not start or not end_exclusive:
        return "-"
    return f"{start.date().isoformat()} → {(end_exclusive - timedelta(days=1)).date().isoformat()}"


def get_latest_asn_date() -> Optional[datetime]:
    asn = table("TABLE_ASN_HISTORY", "ASN_History")
    return sql_scalar(f"SELECT MAX(CreatedAt) FROM {asn}")


def get_latest_palette_date() -> Optional[datetime]:
    pal = table("TABLE_PALETTES", "Palettes")
    return sql_scalar(f"SELECT MAX(DateScan) FROM {pal}")


def get_latest_delfor_delivery_date() -> Optional[datetime]:
    delfor = table("TABLE_DELFOR_GM", "DelforGM")
    tomorrow = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    return sql_scalar(f"SELECT MAX(DeliveryDate) FROM {delfor} WHERE DeliveryDate < ?", (tomorrow,))


def no_date_message(table_name: str) -> str:
    return f"⚠️ Aucune date disponible dans {table_name} pour calculer la période."


def delfor_stats_for_period(start: datetime, end: datetime) -> Dict[str, Any]:
    delfor = table("TABLE_DELFOR_GM", "DelforGM")
    row = sql_query(
        f"""
        SELECT
            COUNT(*) AS TotalLines,
            SUM(CASE WHEN t_item IS NULL OR LTRIM(RTRIM(CAST(t_item AS NVARCHAR(200)))) = '' THEN 1 ELSE 0 END) AS MissingTItem,
            SUM(CASE WHEN t_aitc IS NULL OR LTRIM(RTRIM(CAST(t_aitc AS NVARCHAR(200)))) = '' THEN 1 ELSE 0 END) AS MissingTAitc,
            SUM(CASE WHEN CustomerPart IS NULL OR LTRIM(RTRIM(CAST(CustomerPart AS NVARCHAR(200)))) = '' THEN 1 ELSE 0 END) AS MissingCustomerPart,
            COUNT(DISTINCT CustomerCode) AS Customers
        FROM {delfor}
        WHERE DeliveryDate >= ? AND DeliveryDate < ?
        """,
        (start, end),
        max_rows=1,
    )[0]
    total = int(row.get("TotalLines") or 0)
    bad = int(row.get("MissingTItem") or 0) + int(row.get("MissingTAitc") or 0) + int(row.get("MissingCustomerPart") or 0)
    row["DataQualityRate"] = round(max(0, 100 - (bad / max(total, 1) * 100)), 2)
    return row


def palette_stats_for_period(start: datetime, end: datetime) -> Dict[str, Any]:
    pal = table("TABLE_PALETTES", "Palettes")
    rows = sql_query(
        f"""
        SELECT
            COUNT(*) AS TotalPalettes,
            SUM(CASE WHEN UPPER(CAST(TypePalette AS NVARCHAR(50))) = 'SN' THEN 1 ELSE 0 END) AS PalettesSN,
            SUM(CASE WHEN UPPER(CAST(TypePalette AS NVARCHAR(50))) IN ('SWMS','CWMS') OR UPPER(CAST(Status1 AS NVARCHAR(50))) IN ('SWMS','CWMS') THEN 1 ELSE 0 END) AS PalettesSWMS_CWMS,
            SUM(CASE WHEN QuantiteTotale IS NULL OR TRY_CONVERT(decimal(18,3), QuantiteTotale) = 0 THEN 1 ELSE 0 END) AS QuantityZero,
            SUM(CASE WHEN NumeroLot IS NULL OR LTRIM(RTRIM(CAST(NumeroLot AS NVARCHAR(200)))) = '' THEN 1 ELSE 0 END) AS MissingLot,
            SUM(CASE WHEN TRY_CONVERT(decimal(18,3), CartonsScannes) < TRY_CONVERT(decimal(18,3), TotalCartons) THEN 1 ELSE 0 END) AS IncompleteCartons,
            SUM(CASE WHEN TypePalette IS NULL OR LTRIM(RTRIM(CAST(TypePalette AS NVARCHAR(100)))) = '' THEN 1 ELSE 0 END) AS MissingTypePalette,
            SUM(CASE WHEN Statut IS NULL OR LTRIM(RTRIM(CAST(Statut AS NVARCHAR(100)))) = '' THEN 1 ELSE 0 END) AS MissingStatut,
            SUM(CASE WHEN UPPER(CAST(Statut AS NVARCHAR(100))) IN ('READY','PRET','PRÊT','OK','VALID') OR TRY_CONVERT(decimal(18,3), CartonsScannes) >= TRY_CONVERT(decimal(18,3), TotalCartons) THEN 1 ELSE 0 END) AS PalettesReady,
            SUM(CASE WHEN TRY_CONVERT(decimal(18,3), CartonsScannes) < TRY_CONVERT(decimal(18,3), TotalCartons) THEN 1 ELSE 0 END) AS PalettesIncomplete
        FROM {pal}
        WHERE DateScan >= ? AND DateScan < ?
        """,
        (start, end),
        max_rows=1,
    )
    return rows[0] if rows else {}


def asn_stats_for_period(start: datetime, end: datetime) -> Dict[str, Any]:
    asn = table("TABLE_ASN_HISTORY", "ASN_History")
    rows = sql_query(
        f"""
        SELECT
            COUNT(*) AS TotalASN,
            SUM(CASE WHEN UPPER(CAST(Status AS NVARCHAR(100))) IN ('SENT','OK','SUCCESS','VALID') THEN 1 ELSE 0 END) AS ASNSuccess,
            SUM(CASE WHEN UPPER(CAST(Status AS NVARCHAR(100))) NOT IN ('SENT','OK','SUCCESS','VALID') THEN 1 ELSE 0 END) AS ASNOther
        FROM {asn}
        WHERE CreatedAt >= ? AND CreatedAt < ?
        """,
        (start, end),
        max_rows=1,
    )
    return rows[0] if rows else {}


def kpi_week() -> Dict[str, Any]:
    return kpi_last_7_days_from_latest_date()


def kpi_last_7_days_from_latest_date() -> Dict[str, Any]:
    delfor_ref = get_latest_delfor_delivery_date()
    asn_ref = get_latest_asn_date()
    palette_ref = get_latest_palette_date()
    d_start = d_end = a_start = a_end = p_start = p_end = None
    d = {"TotalLines": 0, "MissingTItem": 0, "MissingTAitc": 0, "MissingCustomerPart": 0, "DataQualityRate": 0}
    a = {"TotalASN": 0, "ASNSuccess": 0, "ASNOther": 0}
    p = {"TotalPalettes": 0}
    alerts: List[Dict[str, Any]] = []
    if delfor_ref:
        d_start, d_end = week_bounds_ending(delfor_ref)
        d = delfor_stats_for_period(d_start, d_end)
        alerts = prioritized_delfor_alerts_for_period(d_start, d_end, max_rows=200)
    if asn_ref:
        a_start, a_end = week_bounds_ending(asn_ref)
        a = asn_stats_for_period(a_start, a_end)
    if palette_ref:
        p_start, p_end = week_bounds_ending(palette_ref)
        p = palette_stats_for_period(p_start, p_end)
    total = int(d.get("TotalDelforLines") or 0)
    if not total:
        total = int(d.get("TotalLines") or 0)
    counts = priority_counts(alerts)
    return {
        **d,
        "TotalDelforLines": total,
        "TotalASNWeek": a.get("TotalASN", 0),
        "ASNSuccess": a.get("ASNSuccess", 0),
        "ASNOther": a.get("ASNOther", 0),
        "TotalPalettesWeek": p.get("TotalPalettes", 0),
        **counts,
        "GroupedDelforAnomalies": len(alerts),
        "TopCustomers": top_delfor_customers_for_period(d_start, d_end, 5) if d_start and d_end else [],
        "DelforPeriod": period_label(d_start, d_end),
        "DelforPeriodNote": "hors prévisions futures",
        "ASNPeriod": period_label(a_start, a_end),
        "PalettePeriod": period_label(p_start, p_end),
    }


def format_kpi_week(k: Dict[str, Any]) -> str:
    top = ", ".join(fmt_value(c.get("CustomerCode")) for c in k.get("TopCustomers", [])[:5]) or "-"
    return (
        "📊 KPI Semaine COFAT\n\n"
        f"Période DELFOR : {fmt_value(k.get('DelforPeriod'))} ({fmt_value(k.get('DelforPeriodNote'))})\n"
        f"Période ASN : {fmt_value(k.get('ASNPeriod'))}\n"
        f"Période Palettes : {fmt_value(k.get('PalettePeriod'))}\n\n"
        f"DELFOR lignes : {fmt_value(k.get('TotalDelforLines'), '0')}\n"
        f"Alertes groupées : {fmt_value(k.get('GroupedDelforAnomalies'), '0')}\n"
        f"P1/P2/P3 : {fmt_value(k.get('P1'), '0')}/{fmt_value(k.get('P2'), '0')}/{fmt_value(k.get('P3'), '0')}\n"
        f"Taux qualité : {fmt_value(k.get('DataQualityRate'), '0')}%\n"
        f"ASN semaine : {fmt_value(k.get('TotalASNWeek'), '0')}\n"
        f"Palettes semaine : {fmt_value(k.get('TotalPalettesWeek'), '0')}\n"
        f"ASN succès/autres : {fmt_value(k.get('ASNSuccess'), '0')}/{fmt_value(k.get('ASNOther'), '0')}\n"
        f"Top clients à corriger : {top}"
    )


def kpi_client(q: str) -> Dict[str, Any]:
    delfor = table("TABLE_DELFOR_GM", "DelforGM")
    asn = table("TABLE_ASN_HISTORY", "ASN_History")
    d = sql_query(
        f"""
        SELECT
            COUNT(*) AS TotalLines,
            SUM(CASE WHEN t_item IS NULL OR LTRIM(RTRIM(CAST(t_item AS NVARCHAR(200)))) = '' THEN 1 ELSE 0 END) AS MissingTItem,
            SUM(CASE WHEN t_aitc IS NULL OR LTRIM(RTRIM(CAST(t_aitc AS NVARCHAR(200)))) = '' THEN 1 ELSE 0 END) AS MissingTAitc,
            SUM(CASE WHEN CustomerPart IS NULL OR LTRIM(RTRIM(CAST(CustomerPart AS NVARCHAR(200)))) = '' THEN 1 ELSE 0 END) AS MissingCustomerPart,
            COUNT(DISTINCT CustomerCode) AS Customers
        FROM {delfor}
        WHERE CAST(CustomerCode AS NVARCHAR(200)) LIKE ? OR CAST(CustomerName AS NVARCHAR(200)) LIKE ?
        """,
        (clean_like(q), clean_like(q)),
        max_rows=1,
    )[0]
    a = sql_query(
        f"""
        SELECT
            COUNT(*) AS ASNDocuments,
            SUM(CASE WHEN UPPER(CAST(Status AS NVARCHAR(100))) IN ('SENT','OK','SUCCESS','VALID') THEN 1 ELSE 0 END) AS ASNSuccess,
            SUM(CASE WHEN UPPER(CAST(Status AS NVARCHAR(100))) NOT IN ('SENT','OK','SUCCESS','VALID') THEN 1 ELSE 0 END) AS ASNError
        FROM {asn}
        WHERE CAST(DocumentNumber AS NVARCHAR(200)) LIKE ? OR CAST(FileName AS NVARCHAR(300)) LIKE ?
        """,
        (clean_like(q), clean_like(q)),
        max_rows=1,
    )[0]
    total = int(d.get("TotalLines") or 0)
    bad = int(d.get("MissingTItem") or 0) + int(d.get("MissingTAitc") or 0) + int(d.get("MissingCustomerPart") or 0)
    docs = int(a.get("ASNDocuments") or 0)
    success = int(a.get("ASNSuccess") or 0)
    return {**d, **a, "DataQualityRate": round(max(0, 100 - (bad / max(total, 1) * 100)), 2), "ASNSuccessRate": round(success / max(docs, 1) * 100, 2)}


def format_kpi_client(q: str, k: Dict[str, Any]) -> str:
    mapping_ok = int(k.get("TotalLines") or 0) - int(k.get("MissingTItem") or 0) - int(k.get("MissingTAitc") or 0) - int(k.get("MissingCustomerPart") or 0)
    return (
        f"📊 KPI Client {q}\n\n"
        f"DELFOR :\n"
        f"- Total lignes : {fmt_value(k.get('TotalLines'), '0')}\n"
        f"- Mapping OK estimé : {max(0, mapping_ok)}\n"
        f"- t_item manquant : {fmt_value(k.get('MissingTItem'), '0')}\n"
        f"- t_aitc manquant : {fmt_value(k.get('MissingTAitc'), '0')}\n"
        f"- Taux qualité : {fmt_value(k.get('DataQualityRate'), '0')}%\n\n"
        f"ASN :\n"
        f"- Documents : {fmt_value(k.get('ASNDocuments'), '0')}\n"
        f"- Erreur/autres : {fmt_value(k.get('ASNError'), '0')}\n"
        f"- Taux succès ASN : {fmt_value(k.get('ASNSuccessRate'), '0')}%"
    )


def daily_report(role: str) -> str:
    r = (role or "CSR").upper()
    if "CSR" in r:
        ref = get_latest_delfor_delivery_date()
        if not ref:
            return no_date_message("dbo.DelforGM")
        start, end = day_bounds(ref)
        s = delfor_stats_for_period(start, end)
        alerts = prioritized_delfor_alerts_for_period(start, end, max_rows=200)
        counts = priority_counts(alerts)
        top = ", ".join(fmt_value(c.get("CustomerCode")) for c in top_delfor_customers_for_period(start, end, 5)) or "-"
        return (
            "📅 Rapport quotidien CSR\n\n"
            f"Période : dernier jour disponible hors prévisions futures = {date_label(ref)}\n\n"
            f"DELFOR GM :\n"
            f"- Lignes analysées : {fmt_value(s.get('TotalLines'), '0')}\n"
            f"- t_item manquant : {fmt_value(s.get('MissingTItem'), '0')}\n"
            f"- t_aitc manquant : {fmt_value(s.get('MissingTAitc'), '0')}\n"
            f"- CustomerPart manquant : {fmt_value(s.get('MissingCustomerPart'), '0')}\n"
            f"- Alertes groupées : {len(alerts)}\n"
            f"- P1 : {counts['P1']}\n- P2 : {counts['P2']}\n- P3 : {counts['P3']}\n"
            f"- Taux qualité : {fmt_value(s.get('DataQualityRate'), '0')}%\n"
            f"- Top clients : {top}\n\n"
            f"Action prioritaire : traiter les P1 avant validation livraison."
        )
    if "FINANCE" in r:
        asn_ref = get_latest_asn_date()
        delfor_ref = get_latest_delfor_delivery_date()
        if not asn_ref and not delfor_ref:
            return "Aucune date disponible dans ASN_History ou DelforGM."
        asn_stats = {}
        delfor_stats = {}
        asn_period = "-"
        delfor_period = "-"
        if asn_ref:
            asn_start, asn_end = day_bounds(asn_ref)
            asn_stats = asn_stats_for_period(asn_start, asn_end)
            asn_period = date_label(asn_ref)
        if delfor_ref:
            delfor_start, delfor_end = day_bounds(delfor_ref)
            delfor_stats = delfor_stats_for_period(delfor_start, delfor_end)
            delfor_period = date_label(delfor_ref)
        return (
            "📅 Rapport finance\n\n"
            f"Période ASN : dernier jour disponible = {asn_period}\n"
            f"Période DELFOR : dernier jour disponible hors prévisions futures = {delfor_period}\n\n"
            f"- ASN du jour : {fmt_value(asn_stats.get('TotalASN'), '0')}\n"
            f"- ASN succès : {fmt_value(asn_stats.get('ASNSuccess'), '0')}\n"
            f"- ASN à vérifier : {fmt_value(asn_stats.get('ASNOther'), '0')}\n"
            f"- Lignes DELFOR du jour : {fmt_value(delfor_stats.get('TotalLines'), '0')}\n"
            f"- Taux qualité DELFOR : {fmt_value(delfor_stats.get('DataQualityRate'), '0')}%\n\n"
            "Résumé : suivi global lecture seule, sans alerte opérationnelle."
        )
    if "MASTER" in r:
        ref = get_latest_delfor_delivery_date()
        if not ref:
            return no_date_message("dbo.DelforGM")
        day_start, day_end = day_bounds(ref)
        delfor = table("TABLE_DELFOR_GM", "DelforGM")
        row = sql_query(
            f"""
            SELECT
                COUNT(*) AS TotalLines,
                COUNT(DISTINCT CustomerCode) AS CustomersImpacted
            FROM {delfor}
            WHERE DeliveryDate >= ? AND DeliveryDate < ?
            """,
            (day_start, day_end),
            max_rows=1,
        )[0]
        alerts = prioritized_delfor_alerts_for_period(day_start, day_end, max_rows=200)
        return (
            "📅 Rapport quotidien Master Scheduler\n\n"
            f"Période : dernier jour disponible hors prévisions futures = {date_label(ref)}\n\n"
            f"- Lignes DELFOR : {fmt_value(row.get('TotalLines'), '0')}\n"
            f"- Livraisons du jour : {fmt_value(row.get('TotalLines'), '0')}\n"
            f"- Anomalies mapping groupées : {len(alerts)}\n"
            f"- Clients impactés : {fmt_value(row.get('CustomersImpacted'), '0')}"
        )
    palette_ref = get_latest_palette_date()
    if not palette_ref:
        return no_date_message("dbo.Palettes")
    palette_start, palette_end = day_bounds(palette_ref)
    s = palette_stats_for_period(palette_start, palette_end)
    if "FINSH" in r or "FINISH" in r or "GOOD" in r:
        asn_ref = get_latest_asn_date()
        asn_today = 0
        asn_period = "-"
        if asn_ref:
            asn_start, asn_end = day_bounds(asn_ref)
            asn_stats = asn_stats_for_period(asn_start, asn_end)
            asn_today = asn_stats.get("TotalASN", 0)
            asn_period = date_label(asn_ref)
        return (
            "📅 Rapport quotidien Finsh Good\n\n"
            f"Période palettes : {date_label(palette_ref)}\n"
            f"Période ASN : {asn_period}\n\n"
            f"- Palettes prêtes : {fmt_value(s.get('PalettesReady'), '0')}\n"
            f"- Palettes incomplètes : {fmt_value(s.get('PalettesIncomplete'), '0')}\n"
            f"- ASN du jour disponible : {fmt_value(asn_today, '0')}\n"
            f"- Palettes SWMS/CWMS : {fmt_value(s.get('PalettesSWMS_CWMS'), '0')}"
        )
    return (
        "📅 Rapport quotidien Magasin\n\n"
        f"Période : dernier jour disponible dans la base = {date_label(palette_ref)}\n\n"
        f"- Total palettes : {fmt_value(s.get('TotalPalettes'), '0')}\n"
        f"- Palettes SN : {fmt_value(s.get('PalettesSN'), '0')}\n"
        f"- Palettes SWMS/CWMS : {fmt_value(s.get('PalettesSWMS_CWMS'), '0')}\n"
        f"- Quantité zéro : {fmt_value(s.get('QuantityZero'), '0')}\n"
        f"- Cartons incomplets : {fmt_value(s.get('IncompleteCartons'), '0')}\n"
        f"- TypePalette manquant : {fmt_value(s.get('MissingTypePalette'), '0')}\n"
        f"- Statut manquant : {fmt_value(s.get('MissingStatut'), '0')}\n"
        "- Labels : période non calculée (pas de colonne date disponible)"
    )


def daily_report_latest_day(role: str) -> str:
    return daily_report(role)

# -----------------------------
# RAG + LLM
# -----------------------------

def read_rag_docs(role_name: str, question: str) -> List[Tuple[str, str]]:
    q = question.lower()
    role = role_name.lower()
    candidates: List[Path] = []
    folders = [RAG_DOCS_DIR / "common"]
    if "csr" in role or "master" in role:
        folders.append(RAG_DOCS_DIR / "csr")
    if any(x in role for x in ["warehouse", "werhouse", "finsh", "production", "viewer"]):
        folders.append(RAG_DOCS_DIR / "magasin")
    if "quality" in role or "qual" in role:
        folders.append(RAG_DOCS_DIR / "quality")
    # keyword fallback
    if any(k in q for k in ["asn", "delfor", "t_item", "t-aitc", "aitc", "csr", "partnumber"]):
        folders.append(RAG_DOCS_DIR / "csr")
    if any(k in q for k in ["palette", "label", "stock", "swms", "sn", "magasin"]):
        folders.append(RAG_DOCS_DIR / "magasin")

    seen = set()
    for folder in folders:
        if folder.exists():
            for p in folder.glob("*.md"):
                if p not in seen:
                    candidates.append(p)
                    seen.add(p)

    scored = []
    words = set(re.findall(r"[a-zA-Z0-9_À-ÿ-]{3,}", q))
    for p in candidates:
        text = p.read_text(encoding="utf-8", errors="ignore")
        low = text.lower()
        score = sum(1 for w in words if w.lower() in low)
        scored.append((score, p.name, text))
    scored.sort(key=lambda x: (-x[0], x[1]))
    max_docs = int(env("RAG_MAX_DOCS", "4") or "4")
    return [(name, text) for _, name, text in scored[:max_docs]]


def llm_answer(role_name: str, question: str, docs: List[Tuple[str, str]]) -> str:
    if env("LLM_ENABLED", "true").lower() not in {"true", "yes", "1"}:
        return fallback_rag_answer(role_name, question, docs)
    api_key = env("LLM_API_KEY")
    if not api_key or "PASTE" in api_key:
        return fallback_rag_answer(role_name, question, docs) + "\n\n⚠️ LLM_API_KEY n'est pas encore configurée dans .env."

    max_chars = int(env("RAG_MAX_CHARS", "9000") or "9000")
    context = "\n\n".join([f"SOURCE: {name}\n{text}" for name, text in docs])[:max_chars]
    system = (
        "Tu es COFAT Smart Copilot. Réponds simplement en français clair, parfois avec mots métier COFAT. "
        "Si l'utilisateur écrit en anglais ou arabe, réponds dans la même langue quand c'est possible. "
        "L'utilisateur n'est pas technicien. Ne jamais inventer de données SQL. "
        "Si la question concerne une procédure, donne étapes courtes. Si une source est utile, cite le nom du fichier. "
        "Ne propose jamais de modifier directement la base SQL depuis Telegram."
    )
    prompt = f"Rôle utilisateur: {role_name}\n\nDocuments internes:\n{context}\n\nQuestion: {question}"
    base_url = env("LLM_BASE_URL", "https://opencode.ai/zen/v1").rstrip("/")
    model = env("LLM_MODEL", "big-pickle")
    style = env("LLM_API_STYLE", "chat").lower()
    timeout = int(env("LLM_TIMEOUT_SECONDS", "30") or "30")
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    try:
        if style == "responses":
            payload = {"model": model, "input": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}
            r = requests.post(f"{base_url}/responses", headers=headers, json=payload, timeout=timeout)
            data = r.json()
            if "output_text" in data:
                return data["output_text"].strip()
            # Basic generic parser for Responses output blocks
            parts = []
            for item in data.get("output", []):
                for c in item.get("content", []):
                    if isinstance(c, dict) and c.get("text"):
                        parts.append(c["text"])
            if parts:
                return "\n".join(parts).strip()
            return fallback_rag_answer(role_name, question, docs) + f"\n\n⚠️ LLM réponse non lisible: {str(data)[:300]}"
        else:
            payload = {"model": model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}], "temperature": 0.2}
            r = requests.post(f"{base_url}/chat/completions", headers=headers, json=payload, timeout=timeout)
            data = r.json()
            content = data.get("choices", [{}])[0].get("message", {}).get("content")
            if content:
                return content.strip()
            return fallback_rag_answer(role_name, question, docs) + f"\n\n⚠️ LLM réponse non lisible: {str(data)[:300]}"
    except Exception as exc:
        return fallback_rag_answer(role_name, question, docs) + f"\n\n⚠️ LLM indisponible: {exc}"


def fallback_rag_answer(role_name: str, question: str, docs: List[Tuple[str, str]]) -> str:
    if not docs:
        return "Je n'ai pas trouvé une procédure liée. Essayez avec : palette, label, ASN, DELFOR, t_item ou stats."
    name, text = docs[0]
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    short = "\n".join(lines[:12])
    return f"📄 Réponse procédure ({name})\n\n{short}"


def parse_json_object(text: str) -> Optional[Dict[str, Any]]:
    raw = (text or "").strip()
    raw = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.I).strip()
    raw = re.sub(r"\s*```$", "", raw).strip()
    match = re.search(r"\{.*\}", raw, flags=re.S)
    if match:
        raw = match.group(0)
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def llm_classify_intent(role_name: str, text: str) -> Optional[Dict[str, str]]:
    """Use the configured LLM only as an intent router, never as a data source."""
    question = (text or "").strip()
    if not question or env("LLM_ENABLED", "true").lower() not in {"true", "yes", "1"}:
        return None
    api_key = env("LLM_API_KEY")
    if not api_key or "PASTE" in api_key:
        return None

    system = (
        "Tu es le routeur d'intention de COFAT Smart Copilot. "
        "Tu ne réponds jamais à la question et tu n'inventes jamais de données SQL. "
        "Tu retournes uniquement un JSON valide, sans markdown. "
        "Intentions autorisées: palette, label, asn, delivery_tracking, stats_magasin, stats_csr, delfor_alerts, delfor_priority, magasin_alerts, magasin_preventive, kpi_week, kpi_client, daily_report, history, rag. "
        "Choisis une intention SQL quand l'utilisateur demande une donnée réelle COFAT, même avec fautes de frappe. "
        "Choisis rag pour procédures, explications, 'que faire', définitions, formation, ou aide générale. "
        "Pour palette/label/asn, extrais dans q le code numérique ou alphanumérique le plus utile. "
        "Si l'utilisateur demande la dernière palette ou la dernière étiquette sans numéro, mets q='__latest__'. "
        "Pour les stats ou alertes, q peut rester la phrase courte. "
        "Format exact: {\"intent\":\"...\",\"q\":\"...\",\"confidence\":0.0}"
    )
    prompt = (
        f"Rôle: {role_name}\n"
        f"Message: {question}\n\n"
        "Exemples:\n"
        "- 'donne moi infos 260100017' -> palette, q=260100017\n"
        "- 'sur la numero de platte 260100017' -> palette, q=260100017\n"
        "- 'donne moi la dernière palette générée' -> palette, q=__latest__\n"
        "- 'donne moi la dernière étiquette' -> label, q=__latest__\n"
        "- 'combien de palettes aujourd'hui' -> stats_magasin\n"
        "- 'etat csr delfor' -> stats_csr\n"
        "- 'mes anomalies delfor' -> delfor_alerts\n"
        "- 'que faire si t_item est vide ?' -> rag\n"
        "- 'explique c'est quoi ASN' -> rag"
    )
    base_url = env("LLM_BASE_URL", "https://opencode.ai/zen/v1").rstrip("/")
    model = env("LLM_MODEL", "big-pickle")
    style = env("LLM_API_STYLE", "chat").lower()
    timeout = int(env("LLM_INTENT_TIMEOUT_SECONDS", "8") or "8")
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    try:
        if style == "responses":
            payload = {"model": model, "input": [{"role": "system", "content": system}, {"role": "user", "content": prompt}], "temperature": 0}
            r = requests.post(f"{base_url}/responses", headers=headers, json=payload, timeout=timeout)
            data = r.json()
            content = data.get("output_text") or ""
            if not content:
                parts = []
                for item in data.get("output", []):
                    for c in item.get("content", []):
                        if isinstance(c, dict) and c.get("text"):
                            parts.append(c["text"])
                content = "\n".join(parts)
        else:
            payload = {"model": model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}], "temperature": 0}
            r = requests.post(f"{base_url}/chat/completions", headers=headers, json=payload, timeout=timeout)
            data = r.json()
            content = data.get("choices", [{}])[0].get("message", {}).get("content") or ""
        parsed = parse_json_object(content)
        if not parsed:
            return None
        intent = str(parsed.get("intent") or "rag").strip().lower()
        if intent not in BUSINESS_INTENTS and intent != "rag":
            return None
        q = str(parsed.get("q") or question).strip()
        confidence = parsed.get("confidence", 0)
        try:
            confidence_value = float(confidence)
        except Exception:
            confidence_value = 0.0
        if intent != "rag" and confidence_value < 0.45:
            return None
        return {"intent": intent, "q": q or question}
    except Exception:
        return None

# -----------------------------
# Formatters
# -----------------------------

def fmt_value(v: Any, default: str = "-") -> str:
    if v is None or v == "":
        return default
    return str(v)


def sql_footer(source: str, elapsed: float) -> str:
    return f"\n\n⏱️ Données SQL chargées en {elapsed:.2f}s\nSource : {source}"


def with_sql_footer(reply: str, source: str, started_at: float) -> str:
    return reply + sql_footer(source, time.perf_counter() - started_at)


def format_palettes(rows: List[Dict[str, Any]], q: str) -> str:
    if not rows:
        label = "la dernière palette" if q == LATEST_QUERY else q
        return f"❌ Aucune palette trouvée pour : {label}"
    text = "✅ Dernière palette trouvée dans dbo.Palettes\n\n" if q == LATEST_QUERY else "✅ Palette trouvée dans dbo.Palettes\n\n"
    for i, r in enumerate(rows[:5], 1):
        text += (
            f"{i}. NumeroPalette : {fmt_value(r.get('NumeroPalette'))}\n"
            f"Article : {fmt_value(r.get('Article'))}\n"
            f"DescriptionArticle : {fmt_value(r.get('DescriptionArticle'))}\n"
            f"NumeroLot : {fmt_value(r.get('NumeroLot'))}\n"
            f"NumeroCommande : {fmt_value(r.get('NumeroCommande'))}\n"
            f"QuantiteTotale : {fmt_value(r.get('QuantiteTotale'))}\n"
            f"CartonsScannes : {fmt_value(r.get('CartonsScannes'))}\n"
            f"TotalCartons : {fmt_value(r.get('TotalCartons'))}\n"
            f"Statut : {fmt_value(r.get('Statut'))}\n"
            f"Status1 : {fmt_value(r.get('Status1'))}\n"
            f"TypePalette : {fmt_value(r.get('TypePalette'))}\n"
            f"DateScan : {fmt_value(r.get('DateScan'))}\n\n"
        )
    return text.strip()


def format_labels(rows: List[Dict[str, Any]], q: str) -> str:
    if not rows:
        label = "la dernière étiquette" if q == LATEST_QUERY else q
        return f"❌ Aucun label trouvé pour : {label}"
    text = "✅ Dernière étiquette trouvée\n\n" if q == LATEST_QUERY else "✅ Label trouvé\n\n"
    for i, r in enumerate(rows[:5], 1):
        text += (
            f"{i}. PartNumber : {fmt_value(r.get('PartNumber'))}\n"
            f"Serial : {fmt_value(r.get('SerialNumber'))}\n"
            f"Lot : {fmt_value(r.get('Lot'))}\n"
            f"Status : {fmt_value(r.get('Status'))}\n"
            f"Quantité : {fmt_value(r.get('QuantityValue'))}\n"
            f"License Plate : {fmt_value(r.get('LicensePlateValue'))}\n"
            f"Emplacement : {fmt_value(r.get('StorageLocation'))} / {fmt_value(r.get('StorageBin'))}\n\n"
        )
    return text.strip()


def format_asn(rows: List[Dict[str, Any]], q: str) -> str:
    if not rows:
        return f"❌ Aucun ASN trouvé pour : {q}"
    text = "✅ ASN / Livraison trouvé\n\n"
    for i, r in enumerate(rows[:5], 1):
        text += (
            f"{i}. Document : {fmt_value(r.get('DocumentNumber'))}\n"
            f"Statut : {fmt_value(r.get('Status'))}\n"
            f"Fichier : {fmt_value(r.get('FileName'))}\n"
            f"Utilisateur : {fmt_value(r.get('UserName'))}\n"
            f"Créé le : {fmt_value(r.get('CreatedAt'))}\n"
            f"Taille : {fmt_value(r.get('FileSize'))}\n\n"
        )
    return text.strip()


def format_alert(r: Dict[str, Any], automatic: bool = False) -> str:
    title = "⚠️ Alerte automatique CSR - DELFOR GM" if automatic else "⚠️ Alerte CSR - DELFOR GM"
    return (
        f"{title}\n\n"
        f"Client : {fmt_value(r.get('CustomerCode'))} - {fmt_value(r.get('CustomerName'))}\n"
        f"PartNumber client : {fmt_value(r.get('PartNumber'))}\n"
        f"CustomerPart : {fmt_value(r.get('CustomerPart'))}\n"
        f"t_aitc dans la base : {fmt_value(r.get('TAitc'))}\n"
        f"Référence client utilisée : {fmt_value(r.get('ClientPartNumber'))}\n"
        f"t_item COFAT : {fmt_value(r.get('CofatItem'))}\n\n"
        f"Problème : {fmt_value(r.get('Problem'))}\n"
        f"Lignes regroupées : {fmt_value(r.get('RowsCount'))}\n"
        f"Quantité totale : {fmt_value(r.get('TotalQuantity'))}\n"
        f"Dates livraison : {fmt_value(r.get('FirstDeliveryDate'))} → {fmt_value(r.get('LastDeliveryDate'))}\n\n"
        f"Action : vérifier la correspondance article client / article COFAT avant validation."
    )


def format_new_delfor_monitor_alert(r: Dict[str, Any]) -> str:
    return (
        "⚠️ Nouvelle anomalie CSR - DELFOR GM\n\n"
        f"Type : {fmt_value(r.get('ProblemType') or r.get('AlertType'))}\n"
        f"Client : {fmt_value(r.get('CustomerCode'))}\n"
        f"PartNumber client : {fmt_value(r.get('PartNumber'))}\n"
        f"CustomerPart : {fmt_value(r.get('CustomerPart'))}\n"
        f"t_aitc : {fmt_value(r.get('TAitc'))}\n"
        f"t_item : {fmt_value(r.get('CofatItem'))}\n\n"
        f"Lignes regroupées : {fmt_value(r.get('RowsCount'))}\n"
        f"Quantité totale : {fmt_value(r.get('TotalQuantity'))}\n"
        f"Dates livraison : {fmt_value(r.get('FirstDeliveryDate'))} → {fmt_value(r.get('LastDeliveryDate'))}\n\n"
        "Action :\n"
        "Vérifier la correspondance CustomerCode + PartNumber + t_item avant validation."
    )


def get_target_roles_for_alert(alert_type: str, priority: str = "", context: Optional[Dict[str, Any]] = None) -> List[str]:
    alert_type = (alert_type or "").upper()
    priority = (priority or "").upper()
    if alert_type in {"SYSTEM_ERROR", "SQL_ERROR", "N8N_ERROR", "TELEGRAM_ERROR", "MONITORING_ERROR"}:
        return ["Admin", "SUPPERAdmin"]
    if alert_type in {"PALETTE_ZERO", "PALETTE_INCOMPLETE", "LABEL_STORAGEBIN_MISSING", "PALETTE_BLOCKED", "PALETTE_READY_BLOCKED"}:
        return ["warehouse Nogales", "Werhouse RioRico", "Finsh Good"]
    if alert_type in {"ASN_ERROR", "ASN_NOT_CONFIRMED"}:
        return ["CSR", "CSR Leader", "Finsh Good", "Master Scheduler"]
    if alert_type in {"P1_CRITICAL"}:
        return ["Manger", "SUPPERAdmin"]
    if alert_type.startswith("DELFOR") or alert_type in {"MISSING_T_ITEM", "MISSING_T_AITC", "MISSING_T_ITEM_AND_T_AITC", "TAITC_DIFF_PARTNUMBER", "SAME_PARTNUMBER_MULTIPLE_TITEM", "SAME_TITEM_MULTIPLE_PARTNUMBER", "MAPPING_CONFLICT"}:
        if priority == "P1":
            return ["CSR", "CSR Leader", "Master Scheduler"]
        if priority == "P2":
            return ["CSR", "CSR Leader"]
        return ["CSR"]
    return []


def role_can_receive_alert(role_name: str, alert_type: str, priority: str = "") -> bool:
    if is_viewer_role(role_name) or "production worker" in (role_name or "").lower():
        return False
    cfg = get_role_permissions(role_name)
    if not cfg.get("automatic_alerts_enabled", False):
        return False
    allowed = {str(a).upper() for a in cfg.get("alerts", [])}
    alert_type = (alert_type or "").upper()
    priority = (priority or "").upper()
    if alert_type.startswith("DELFOR") or alert_type in {"MISSING_T_ITEM", "MISSING_T_AITC", "MISSING_T_ITEM_AND_T_AITC", "TAITC_DIFF_PARTNUMBER", "SAME_PARTNUMBER_MULTIPLE_TITEM", "SAME_TITEM_MULTIPLE_PARTNUMBER", "MAPPING_CONFLICT"}:
        if priority == "P1":
            return "DELFOR_P1" in allowed or "DELIVERY_48H_BLOCKED" in allowed or "DELFOR_MAPPING" in allowed
        if priority == "P2":
            return "DELFOR_P2" in allowed or "DELFOR_MAPPING" in allowed
        return "DELFOR_MAPPING" in allowed
    return alert_type in allowed


def get_active_sessions_by_roles(target_roles: List[str], alert_type: str = "", priority: str = "") -> List[Dict[str, Any]]:
    targets = {r.lower() for r in target_roles}
    result = []
    for sess in sessions().values():
        role_name = sess.get("role_name", "")
        if role_name.lower() in targets and role_can_receive_alert(role_name, alert_type, priority):
            result.append(sess)
    return result


def send_alert_to_target_roles(bot_token: str, alert: Dict[str, Any], target_roles: List[str]) -> List[Dict[str, Any]]:
    alert_type = str(alert.get("alert_type") or alert.get("ProblemType") or alert.get("AlertType") or "")
    priority = str(alert.get("priority") or alert.get("Priority") or "")
    message = str(alert.get("message") or format_new_delfor_monitor_alert(alert))
    targets = get_active_sessions_by_roles(target_roles, alert_type, priority)
    return [send_message(bot_token, sess["chat_id"], message, logged_keyboard()) for sess in targets]


def alert_delivery_date(r: Dict[str, Any]) -> Optional[datetime]:
    return parse_iso(r.get("NextDeliveryDate") or r.get("FirstDeliveryDate") or r.get("LastDeliveryDate"))


def delfor_priority(alert: Dict[str, Any]) -> str:
    due = alert_delivery_date(alert)
    alert_type = str(alert.get("AlertType") or "")
    now = datetime.now(timezone.utc)
    hours = None if not due else (due - now).total_seconds() / 3600
    blocking = alert_type in {"MISSING_T_ITEM", "MISSING_T_AITC", "MISSING_T_ITEM_AND_T_AITC", "SAME_PARTNUMBER_MULTIPLE_TITEM", "SAME_TITEM_MULTIPLE_PARTNUMBER"}
    inconsistent = blocking or alert_type in {"MISSING_CUSTOMER_PART", "TAITC_DIFF_PARTNUMBER"}
    if hours is not None and 0 <= hours <= 48 and blocking:
        return "P1"
    if hours is not None and 0 <= hours <= 24 * 7 and inconsistent:
        return "P2"
    return "P3"


def prioritized_delfor_alerts(max_rows: int = 50) -> List[Dict[str, Any]]:
    rows = grouped_delfor_alerts(max_rows=max_rows)
    rank = {"P1": 1, "P2": 2, "P3": 3}
    for row in rows:
        row["Priority"] = delfor_priority(row)
    rows.sort(key=lambda r: (rank.get(str(r.get("Priority")), 9), str(r.get("NextDeliveryDate") or r.get("FirstDeliveryDate") or ""), -int(r.get("RowsCount") or 0)))
    return rows


def prioritized_delfor_alerts_for_period(start: datetime, end: datetime, max_rows: int = 50) -> List[Dict[str, Any]]:
    rows = grouped_delfor_alerts(max_rows=max_rows, start_date=start, end_date=end)
    rank = {"P1": 1, "P2": 2, "P3": 3}
    for row in rows:
        row["Priority"] = delfor_priority(row)
    rows.sort(key=lambda r: (rank.get(str(r.get("Priority")), 9), str(r.get("NextDeliveryDate") or r.get("FirstDeliveryDate") or ""), -int(r.get("RowsCount") or 0)))
    return rows


def format_priority_alert(r: Dict[str, Any]) -> str:
    priority = str(r.get("Priority") or delfor_priority(r))
    icon = {"P1": "🔴", "P2": "🟠", "P3": "🟡"}.get(priority, "⚠️")
    risk = "Livraison client peut être bloquée." if priority == "P1" else "Risque de retard ou contrôle manuel avant validation."
    due = fmt_value(r.get("NextDeliveryDate") or r.get("FirstDeliveryDate"))
    return (
        f"{icon} {priority} - Alerte CSR DELFOR GM\n\n"
        f"Client : {fmt_value(r.get('CustomerCode'))} - {fmt_value(r.get('CustomerName'))}\n"
        f"PartNumber client : {fmt_value(r.get('PartNumber'))}\n"
        f"CustomerPart : {fmt_value(r.get('CustomerPart'))}\n"
        f"t_aitc dans la base : {fmt_value(r.get('TAitc'))}\n"
        f"t_item COFAT : {fmt_value(r.get('CofatItem'))}\n\n"
        f"Problème :\n{fmt_value(r.get('Problem'))}\n\n"
        f"Lignes regroupées : {fmt_value(r.get('RowsCount'))}\n"
        f"Date livraison proche : {due}\n\n"
        f"Risque :\n{risk}\n\n"
        f"Action :\nVérifier la correspondance article client / article COFAT avant validation."
    )


def format_stats_csr(s: Dict[str, Any]) -> str:
    return (
        "📊 Stats CSR - DELFOR GM\n\n"
        f"Total lignes : {fmt_value(s.get('TotalLines'), '0')}\n"
        f"t_item manquant : {fmt_value(s.get('MissingTItem'), '0')}\n"
        f"t_aitc manquant : {fmt_value(s.get('MissingTAitc'), '0')}\n"
        f"PartNumber manquant : {fmt_value(s.get('MissingPartNumber'), '0')}\n"
        f"CustomerPart manquant : {fmt_value(s.get('MissingCustomerPart'), '0')}\n"
        f"Clients : {fmt_value(s.get('Customers'), '0')}\n"
        f"Taux qualité estimé : {fmt_value(s.get('DataQualityRate'), '0')}%"
    )


def format_stats_magasin(s: Dict[str, Any]) -> str:
    return (
        "📊 Stats Magasin général - SQL COFAT\n\n"
        "Palettes :\n"
        f"- Total palettes : {fmt_value(s.get('TotalPalettes'), '0')}\n"
        f"- Palettes SN : {fmt_value(s.get('PalettesSN'), '0')}\n"
        f"- Palettes SWMS/CWMS : {fmt_value(s.get('PalettesSWMS_CWMS'), '0')}\n"
        f"- Quantité 0 : {fmt_value(s.get('QuantityZero'), '0')}\n"
        f"- Lot manquant : {fmt_value(s.get('MissingLot'), '0')}\n"
        f"- Cartons incomplets : {fmt_value(s.get('IncompleteCartons'), '0')}\n\n"
        "Labels :\n"
        f"- Total labels : {fmt_value(s.get('TotalLabels'), '0')}\n"
        f"- Sans SerialNumber : {fmt_value(s.get('LabelsWithoutSerial'), '0')}\n"
        f"- Sans StorageBin : {fmt_value(s.get('LabelsWithoutStorageBin'), '0')}\n"
        f"- Sans Status : {fmt_value(s.get('LabelsWithoutStatus'), '0')}"
    )

# -----------------------------
# Message routing
# -----------------------------

def has_palette_word(text: str) -> bool:
    return bool(PALETTE_WORD_RE.search(text or ""))


def has_label_word(text: str) -> bool:
    return bool(LABEL_WORD_RE.search(text or ""))


def has_specific_business_reference(text: str) -> bool:
    original = text or ""
    if re.search(r"\b\d{5,}\b", original):
        return True
    codes = re.findall(r"\b[A-Z]{1,6}[-_]?[A-Z0-9]{3,}\b", original, flags=re.I)
    return any(re.search(r"\d", c) for c in codes)


def asks_for_latest_record(text: str) -> bool:
    low = (text or "").lower()
    if has_specific_business_reference(text):
        return False
    return bool(re.search(r"\b(dernier|derniere|dernière|latest|last|recent|récente|recente|nouveau|nouvelle)\b", low, flags=re.I)) or "génér" in low or "gener" in low


def is_procedure_question(text: str) -> bool:
    low = (text or "").lower()
    normalized = low.replace("4", "'")
    normalized = re.sub(r"[’`´]", "'", normalized)
    phrases = [
        "que faire", "c'est quoi", "c est quoi", "cest quoi", "c'est quoi", "c'es quoi",
        "qu'est ce que", "qu est ce que", "que veut dire", "ça veut dire", "ca veut dire",
        "qu'est-ce que", "what is", "what does", "what means", "meaning of", "define",
    ]
    if any(p in normalized for p in phrases):
        return True
    if re.search(r"\b(quoi|definition|définition|signification)\b", normalized, flags=re.I):
        return True
    return bool(re.search(r"\b(comment|explique|expliquer|signifie|pourquoi|procedure|procédure|aide|formation)\b", normalized, flags=re.I))


def asks_for_delfor_alerts(text: str) -> bool:
    low = (text or "").lower()
    if is_procedure_question(low):
        return False
    if any(k in low for k in ["alerte", "alert", "anomalie", "anomalies"]):
        return "csr" in low or "delfor" in low or "mes" in low
    return "delfor" in low and any(k in low for k in ["manque", "missing", "erreur", "problème", "probleme"])


def sql_first_reply_for_intent(intent: str, q: str) -> Optional[str]:
    started = time.perf_counter()
    if intent == "health":
        try:
            sql_scalar("SELECT 1")
            db_status = "OK"
        except Exception:
            db_status = "Erreur"
        return f"✅ Système COFAT Smart Copilot\n\nAPI : OK\nSQL : {db_status}"
    if intent == "roles":
        roles = [str(r.get("RoleName")) for r in get_roles()]
        return "👥 Rôles disponibles\n\n" + "\n".join(f"- {r}" for r in roles[:30])
    if intent == "active_sessions":
        active = list(sessions().values())
        return f"👥 Sessions actives : {len(active)}"
    if intent == "audit":
        return "✅ Audit rapide\n\nSQL : lecture seule\nSessions : fichiers JSON\nAlertes DELFOR : groupées\nSecrets : dans .env"
    if intent == "history":
        return None
    if intent == "delfor_priority":
        alerts = prioritized_delfor_alerts(max_rows=10)
        if q and re.search(r"\bP[123]\b", q, flags=re.I):
            p = re.search(r"\b(P[123])\b", q, flags=re.I).group(1).upper()
            alerts = [a for a in alerts if a.get("Priority") == p]
        reply = "✅ Aucune alerte prioritaire DELFOR GM détectée." if not alerts else "\n\n---\n\n".join(format_priority_alert(a) for a in alerts[:5])
        return with_sql_footer(reply, "dbo.DelforGM", started)
    if intent == "magasin_alerts":
        return with_sql_footer(format_magasin_alerts(magasin_quality_alerts(max_rows=10)), "dbo.Palettes + dbo.Label", started)
    if intent == "magasin_preventive":
        return with_sql_footer(format_magasin_alerts(magasin_quality_alerts(max_rows=10, preventive_only=True), "⚠️ Alerte préventive Magasin"), "dbo.Palettes", started)
    if intent == "kpi_week":
        return with_sql_footer(format_kpi_week(kpi_week()), "dbo.DelforGM + dbo.ASN_History", started)
    if intent == "kpi_client":
        client_q = extract_query(q, ["kpi", "client", "customer"])
        return with_sql_footer(format_kpi_client(client_q, kpi_client(client_q)), "dbo.DelforGM + dbo.ASN_History", started)
    if intent == "daily_report":
        return with_sql_footer(daily_report(q), "SQL COFAT", started)
    if intent == "delivery_tracking":
        return with_sql_footer(format_delivery_tracking(asn_rows_for_tracking(q), q), "dbo.ASN_History", started)
    if intent == "stats_magasin":
        return with_sql_footer(format_stats_magasin(stats_magasin()), "dbo.Palettes + dbo.Label", started)
    if intent == "stats_csr":
        return with_sql_footer(format_stats_csr(stats_csr()), "dbo.DelforGM", started)
    if intent == "delfor_alerts":
        alerts = grouped_delfor_alerts(max_rows=5)
        if not alerts:
            return with_sql_footer("✅ Aucune alerte CSR DELFOR GM détectée.", "dbo.DelforGM", started)
        return with_sql_footer("\n\n---\n\n".join(format_alert(a) for a in alerts[:5]), "dbo.DelforGM", started)
    if intent == "asn":
        return with_sql_footer(format_asn(search_asn(q), q), "dbo.ASN_History", started)
    if intent == "palette":
        return with_sql_footer(format_palettes(search_palettes(q), q), "dbo.Palettes", started)
    if intent == "label":
        return with_sql_footer(format_labels(search_labels(q), q), "dbo.Label", started)
    return None


def looks_like_specific_cofat_request(text: str) -> bool:
    low = (text or "").lower()
    if is_procedure_question(text):
        return False
    if any(k in low for k in ["donner", "donne", "dooner", "detail", "détail", "information", "infos", "chercher", "recherche", "trouver", "c'est le role", "c est le role"]):
        return True
    return bool(re.search(r"\b[A-Z]{2,}[A-Z0-9_-]{2,}\b|\b\d{5,}\b", text or "", flags=re.I))


def sql_context_reply_for_role(role_name: str, text: str) -> Optional[str]:
    if not looks_like_specific_cofat_request(text):
        return None
    q = extract_query(text, [
        "donner", "donne", "dooner", "detail", "details", "détail", "détails", "information", "informations", "infos",
        "sur", "de", "du", "des", "le", "la", "les", "role", "rôle", "qui", "quoi", "cofat",
    ])
    if not q or len(q.strip()) < 3:
        return None

    started = time.perf_counter()
    searches: List[Tuple[str, str, Any, Any]] = []
    low = (text or "").lower()
    if is_command_allowed(role_name, "palette_search"):
        searches.append(("dbo.Palettes", "palette", search_palettes, format_palettes))
    if is_command_allowed(role_name, "asn_search"):
        if "asn" in low:
            searches.insert(0, ("dbo.ASN_History", "asn", search_asn, format_asn))
        else:
            searches.append(("dbo.ASN_History", "asn", search_asn, format_asn))
    if is_command_allowed(role_name, "label_search"):
        searches.append(("dbo.Label", "label", search_labels, format_labels))

    tried_sources = []
    for source, _name, search_fn, formatter in searches:
        tried_sources.append(source)
        rows = search_fn(q)
        if rows:
            return with_sql_footer(formatter(rows, q), source, started)

    if tried_sources:
        examples = allowed_examples_for_role(role_name, limit=4)
        reply = (
            f"Je n’ai pas trouvé « {q} » dans les données COFAT autorisées pour votre rôle.\n\n"
            "Vérifiez le numéro ou donnez plus de précision : palette, ASN, label, client ou article."
        )
        if examples:
            reply += "\n\nExemples autorisés :\n" + "\n".join(f"- {e}" for e in examples)
        return with_sql_footer(reply, " + ".join(tried_sources), started)
    return None


def extract_query(text: str, keywords: List[str]) -> str:
    """Extract a useful business reference from natural language.

    Examples:
    - "La palette 260200267 donner des informations" -> "260200267"
    - "donne moi label SN123456" -> "SN123456"
    - "asn NG0000993" -> "NG0000993"

    This makes the bot behave like a real chatbot: the user does not need
    to write an exact command format.
    """
    original = (text or "").strip()
    q = original
    for k in keywords:
        q = re.sub(rf"\b{re.escape(k)}\b", "", q, flags=re.I)

    # Prefer explicit COFAT product references.
    m = re.search(r"\bPF-[A-Z0-9]+-\d+\b", original, flags=re.I)
    if m:
        return m.group(0).upper()

    # Prefer long numeric identifiers used for palettes, labels and ASN docs.
    nums = re.findall(r"\b\d{5,}\b", original)
    if nums:
        return nums[0]

    # Then alphanumeric references like NG0000993, PAL-001, SHIP-001.
    # Prefer values containing digits, so typo words like "dooner" are not used as business references.
    codes = re.findall(r"\b[A-Z]{1,6}[-_]?[A-Z0-9]{3,}\b", original, flags=re.I)
    stop = {
        "DONNER", "DONNE", "DONNEER", "DOONER", "DETAIL", "DETAILS", "DETAILLE", "DETAILLES",
        "INFORMATION", "INFORMATIONS", "INFO", "INFOS", "STATUT", "STATUS", "SUR", "POUR", "QUOI",
        "PALETTE", "PALETTES", "PALLETTE", "PALLETTES", "PALLET", "PALLETS", "PLATTE", "PLATTES", "PALET", "PALETS",
        "LABEL", "LABELS", "ETIQUETTE", "ETIQUETTES", "ÉTIQUETTE", "ÉTIQUETTES", "ASN", "LIVRAISON", "DELIVERY", "DOCUMENT",
        "DERNIER", "DERNIERE", "DERNIÈRE", "LATEST", "LAST", "GENERE", "GÉNÉRÉ", "GENEREE", "GÉNÉRÉE",
    }
    codes = [c for c in codes if c.upper() not in stop]
    digit_codes = [c for c in codes if re.search(r"\d", c)]
    if digit_codes:
        return digit_codes[0].upper()
    if codes:
        return codes[0].upper()

    q = re.sub(r"\b(la|le|les|des|de|du|un|une|donner|donne|donneer|information|informations|statut|statu|sur|pour|moi|dernier|derniere|dernière|genere|généré|generee|générée)\b", "", q, flags=re.I)
    q = re.sub(r"\s+", " ", q).strip(" :,-_.")
    return q or original


def is_csr_role(role: str) -> bool:
    r = role.lower()
    return "csr" in r or "master" in r or "scheduler" in r


def is_magasin_role(role: str) -> bool:
    r = role.lower()
    return any(x in r for x in ["warehouse", "werhouse", "finsh", "production", "viewer", "magasin"])


def route_authenticated_message(role_name: str, text: str, chat_id: Optional[str] = None) -> str:
    low = text.lower().strip()

    if low in {"help", "aide", "menu"}:
        return (
            f"✅ Connecté comme {role_name}\n\n"
            "Exemples :\n"
            "- stats csr\n"
            "- mes alertes csr\n"
            "- asn NUMERO\n"
            "- palette NUMERO\n"
            "- label NUMERO\n"
            "- que faire si t_item est vide ?\n"
            "- sortir"
        )

    detected_for_permission = detect_intent_for_n8n(role_name, text)
    denied = unauthorized_reply_for(role_name, text, detected_for_permission.get("intent", ""))
    if denied:
        return denied

    direct_sql_reply = sql_first_reply_for_intent(detected_for_permission.get("intent", ""), detected_for_permission.get("q", text))
    if direct_sql_reply is not None:
        return direct_sql_reply

    if any(k in low for k in ["mes dernières questions", "mes dernieres questions", "historique", "last questions"]):
        return format_history(chat_id or "")

    # If the user explicitly asks magasin/palette/stock statistics, always use real SQL magasin stats,
    # even if the current role is CSR. This prevents RAG/procedure answers for "stats magasin général".
    if ("stats" in low or "stat" in low or "kpi" in low) and (has_palette_word(text) or any(k in low for k in ["magasin", "stock", "general", "général"])):
        return format_stats_magasin(stats_magasin())

    if ("stats" in low or "stat" in low or "kpi" in low) and ("csr" in low or "delfor" in low or is_csr_role(role_name)):
        return format_stats_csr(stats_csr())

    if asks_for_delfor_alerts(text):
        if is_csr_role(role_name):
            alerts = grouped_delfor_alerts(max_rows=5)
            if not alerts:
                return "✅ Aucune alerte CSR DELFOR GM détectée."
            return "\n\n---\n\n".join(format_alert(a) for a in alerts[:5])

    if is_procedure_question(text):
        docs = read_rag_docs(role_name, text)
        return llm_answer(role_name, text, docs)

    if low.startswith("asn") or "livraison" in low:
        q = extract_query(text, ["asn", "livraison", "delivery", "document"])
        return format_asn(search_asn(q), q)

    if has_palette_word(text) or "swms" in low or "cwms" in low:
        q = LATEST_QUERY if asks_for_latest_record(text) else extract_query(text, ["palette", "palettes", "pallette", "pallettes", "pallet", "pallets", "platte", "plattes", "palet", "palets", "sn", "swms", "cwms", "où", "ou", "statut"])
        return format_palettes(search_palettes(q), q)

    if has_label_word(text):
        q = LATEST_QUERY if asks_for_latest_record(text) else extract_query(text, ["label", "labels", "étiquette", "étiquettes", "etiquette", "etiquettes", "vérifier", "verifier", "serial", "sérial", "partnumber"])
        return format_labels(search_labels(q), q)

    classified = llm_classify_intent(role_name, text)
    if classified and classified.get("intent") in BUSINESS_INTENTS:
        reply = sql_first_reply_for_intent(classified["intent"], classified.get("q", text))
        if reply is not None:
            return reply

    context_reply = sql_context_reply_for_role(role_name, text)
    if context_reply is not None:
        return context_reply

    # Generic RAG via LLM for natural messages.
    docs = read_rag_docs(role_name, text)
    return llm_answer(role_name, text, docs)



# -----------------------------
# V4 branchable API helpers for professional n8n workflow
# These endpoints do NOT modify SQL. They return route/context so n8n can show clear role branches.
# -----------------------------

def role_group(role_name: str) -> str:
    r = (role_name or "").lower()
    if "csr" in r:
        return "CSR"
    if "master" in r or "scheduler" in r:
        return "MASTER_SCHEDULER"
    if "finsh" in r or "finish" in r or "good" in r:
        return "FINSH_GOOD"
    if "warehouse" in r or "werhouse" in r or "rio" in r or "nogales" in r or "production" in r:
        return "MAGASIN"
    if "finance" in r:
        return "FINANCE"
    if "purchas" in r:
        return "PURCHASING"
    if "viewer" in r:
        return "VIEWER"
    if "admin" in r or "manger" in r or "manager" in r:
        return "MANAGEMENT"
    return "GENERAL"


def detect_intent_for_n8n(role_name: str, text: str) -> Dict[str, str]:
    low = (text or "").lower().strip()
    group = role_group(role_name)

    if low in {"help", "aide", "menu"}:
        return {"intent": "help", "q": text}

    if any(k in low for k in ["health", "santé api", "sante api"]):
        return {"intent": "health", "q": text}
    if low in {"roles", "role", "rôles"}:
        return {"intent": "roles", "q": text}
    if any(k in low for k in ["sessions actives", "active sessions"]):
        return {"intent": "active_sessions", "q": text}
    if "audit" in low:
        return {"intent": "audit", "q": text}

    if any(k in low for k in ["mes dernières questions", "mes dernieres questions", "historique", "last questions"]):
        return {"intent": "history", "q": text}

    if "rapport finance" in low or "finance report" in low:
        return {"intent": "daily_report", "q": "finance"}

    if "rapport" in low or "daily report" in low or "rapport du jour" in low:
        return {"intent": "daily_report", "q": group}

    if "kpi" in low:
        if "client" in low or "customer" in low:
            return {"intent": "kpi_client", "q": extract_query(text, ["kpi", "client", "customer"])}
        return {"intent": "kpi_week", "q": text}

    if re.search(r"\balertes?\s*p[123]\b|\bp[123]\b", low, flags=re.I):
        return {"intent": "delfor_priority", "q": text}

    if any(k in low for k in ["alerte magasin", "alertes magasin", "palettes incompl", "palette incomplet", "quantité zéro", "quantite zero", "cartons incomplets"]):
        if "quant" in low or "carton" in low or "incompl" in low:
            return {"intent": "magasin_preventive", "q": text}
        return {"intent": "magasin_alerts", "q": text}

    if "stats" in low or "stat" in low or "kpi" in low:
        # Explicit magasin/palette/stock wins over the user's role.
        if has_palette_word(text) or any(k in low for k in ["magasin", "stock", "general", "général"]):
            return {"intent": "stats_magasin", "q": text}
        if group in {"CSR", "MASTER_SCHEDULER"} or "csr" in low or "delfor" in low:
            return {"intent": "stats_csr", "q": text}
        return {"intent": "stats_magasin", "q": text}

    if asks_for_delfor_alerts(text):
        return {"intent": "delfor_alerts", "q": text}

    if is_procedure_question(text):
        return {"intent": "rag", "q": text}

    if any(k in low for k in ["suivi livraison", "livraison", "delivery", "dernier asn", "last asn", "asn en erreur", "asn du jour"]):
        return {"intent": "delivery_tracking", "q": text}

    if low.startswith("asn") or "asn" in low or "document" in low:
        q = extract_query(text, ["asn", "livraison", "delivery", "document", "statut"])
        return {"intent": "asn", "q": q}

    if any(k in low for k in ["numerolot", "numero lot", "numéro lot", "numero commande", "numéro commande", "numerocommande", "article"]):
        q = extract_query(text, ["palette", "palettes", "numerolot", "numero", "numéro", "lot", "commande", "article", "donner", "detail", "details", "information", "informations"])
        return {"intent": "palette", "q": q}

    if has_palette_word(text) or "swms" in low or "cwms" in low:
        q = LATEST_QUERY if asks_for_latest_record(text) else extract_query(text, ["palette", "palettes", "pallette", "pallettes", "pallet", "pallets", "platte", "plattes", "palet", "palets", "sn", "swms", "cwms", "où", "ou", "statut", "emplacement"])
        return {"intent": "palette", "q": q}

    if has_label_word(text) or "license" in low:
        q = LATEST_QUERY if asks_for_latest_record(text) else extract_query(text, ["label", "labels", "étiquette", "étiquettes", "etiquette", "etiquettes", "vérifier", "verifier", "serial", "sérial", "partnumber", "license", "plate"])
        return {"intent": "label", "q": q}

    classified = llm_classify_intent(role_name, text)
    if classified:
        return classified

    return {"intent": "rag", "q": text}


def detect_command_category(message: str, intent: str = "") -> str:
    low = (message or "").lower().strip()
    if intent == "help" or low in {"help", "aide", "menu"}:
        return "help"
    if any(k in low for k in ["health", "santé api", "sante api"]):
        return "health"
    if low in {"roles", "role", "rôles"}:
        return "roles"
    if any(k in low for k in ["sessions actives", "active sessions"]):
        return "active_sessions"
    if "audit" in low:
        return "audit"
    if "rapport finance" in low or "finance report" in low:
        return "finance_report"
    mapping = {
        "palette": "palette_search",
        "label": "label_search",
        "asn": "asn_search",
        "delivery_tracking": "delivery_tracking",
        "stats_csr": "stats_csr",
        "stats_magasin": "stats_magasin",
        "delfor_alerts": "csr_alerts",
        "delfor_priority": "delfor_priority_alerts",
        "magasin_alerts": "magasin_alerts",
        "magasin_preventive": "incomplete_palettes" if "incompl" in low or "carton" in low else "zero_quantity",
        "kpi_week": "kpi_week",
        "kpi_client": "kpi_client",
        "daily_report": "daily_report",
        "history": "history",
        "rag": "procedure_rag",
    }
    if intent in mapping:
        return mapping[intent]
    if "rapport" in low:
        return "daily_report"
    return "procedure_rag"


def unauthorized_reply_for(role_name: str, message: str, intent: str = "") -> Optional[str]:
    category = detect_command_category(message, intent)
    if is_command_allowed(role_name, category):
        return None
    return permission_denied_message(role_name)


def direct_context(n: Dict[str, Any], route: str, reply: str, reply_markup: Optional[Dict[str, Any]] = None, **extra: Any) -> Dict[str, Any]:
    data = {
        "ok": True,
        "route": route,
        "chat_id": n.get("chat_id", ""),
        "user_id": n.get("user_id", ""),
        "username": n.get("username", ""),
        "first_name": n.get("first_name", ""),
        "reply": reply,
        "reply_markup": reply_markup,
        "intent": extra.pop("intent", "direct"),
        "role_name": extra.pop("role_name", None),
        "role_group": extra.pop("role_group", None),
        "q": extra.pop("q", ""),
    }
    data.update(extra)
    return data


def format_help_for_role(role_name: str) -> str:
    examples = allowed_examples_for_role(role_name, limit=7)
    denied_notes = {
        "Viewer": "Accès limité : pas d’alertes ni audit.",
        "CSR": "Pas d’alertes magasin ni commandes système.",
        "warehouse Nogales": "Pas d’alertes CSR ni audit.",
        "Werhouse RioRico": "Pas d’alertes CSR ni audit.",
        "finance": "Pas d’alertes opérationnelles.",
        "Production Worker": "Accès simple : palette, label, procédure.",
        "Admin": "Admin : système + consultation lecture seule."
    }
    text = f"✅ Connecté comme {role_name}\n\nCommandes utiles :\n"
    text += "\n".join(f"- {e}" for e in examples[:5]) if examples else "- aide"
    note = denied_notes.get(role_name)
    if note:
        text += f"\n\n{note}"
    return text

# -----------------------------
# API routes
# -----------------------------

@app.get("/health")
def health() -> Dict[str, Any]:
    db_ok = False
    db_error = None
    try:
        sql_scalar("SELECT 1")
        db_ok = True
    except Exception as exc:
        db_error = str(exc)
    sources = {
        "roles": table_source("TABLE_ROLES", "Roles"),
        "palettes": table_source("TABLE_PALETTES", "Palettes"),
        "labels": table_source("TABLE_LABEL", "Label"),
        "asn": table_source("TABLE_ASN_HISTORY", "ASN_History"),
        "delfor": table_source("TABLE_DELFOR_GM", "DelforGM"),
    }
    return {"ok": True, "service": APP_NAME, "db_ok": db_ok, "db_error": db_error, "sources": sources}


@app.get("/roles")
def roles_api() -> Dict[str, Any]:
    return {"ok": True, "roles": get_roles()}


@app.get("/roles/permissions")
def roles_permissions_api() -> Dict[str, Any]:
    return {"ok": True, "permissions": load_role_permissions()}


@app.get("/sessions")
def sessions_api(role: Optional[str] = None) -> Dict[str, Any]:
    data = sessions()
    values = list(data.values())
    if role:
        values = [s for s in values if role.lower() in s.get("role_name", "").lower()]
    return {"ok": True, "count": len(values), "sessions": values}


@app.get("/sessions/active")
def sessions_active_api(role: Optional[str] = None) -> Dict[str, Any]:
    data = sessions()
    values = list(data.values())
    if role:
        values = [s for s in values if role.lower() in s.get("role_name", "").lower() or role.lower() in role_group(s.get("role_name", "")).lower()]
    return {"ok": True, "count": len(values), "sessions": values}


@app.post("/telegram/handle")
def telegram_handle(payload: Dict[str, Any] = Body(...)) -> Dict[str, Any]:
    bot_token = str(payload.get("telegram_bot_token") or payload.get("bot_token") or "")
    update = payload.get("update") or payload
    n = normalize_update(update)
    if not n["valid"] or not n["chat_id"]:
        return {"ok": True, "sent": 0, "reason": "invalid telegram update"}

    chat_id = n["chat_id"]
    text = n["text"] or ""
    cb = n.get("callback_data") or ""
    sent_results = []

    if cb:
        answer_callback(bot_token, n.get("callback_query_id"), "OK")

    if cb == "LOGOUT" or text.lower().strip() in {"sortir", "/logout", "logout", "quitter"}:
        old = get_session(chat_id)
        clear_session(chat_id)
        msg = "✅ Vous avez quitté le rôle. Envoyez /start pour choisir un nouveau rôle."
        if old:
            msg = f"✅ Vous avez quitté le rôle {old.get('role_name')}. Envoyez /start pour choisir un nouveau rôle."
        sent_results.append(send_message(bot_token, chat_id, msg))
        return {"ok": True, "sent": len(sent_results), "results": sent_results}

    if text.lower().strip() in {"/start", "start", "commencer"}:
        roles = get_roles()
        msg = "🤖 COFAT Smart Copilot\n\nChoisissez votre rôle dans la société :"
        sent_results.append(send_message(bot_token, chat_id, msg, roles_keyboard(roles)))
        return {"ok": True, "sent": len(sent_results), "results": sent_results}

    if cb.startswith("ROLE|"):
        try:
            role_id = int(cb.split("|", 1)[1])
            role = get_role_by_id(role_id)
            if not role:
                sent_results.append(send_message(bot_token, chat_id, "❌ Rôle introuvable dans dbo.Roles."))
                return {"ok": True, "sent": len(sent_results), "results": sent_results}
            role_name = str(role.get("RoleName"))
            if not is_password_required(role_name):
                sess = set_session(chat_id, role_id, role_name, n)
                clear_pending_role(chat_id)
                clear_login_attempts(chat_id)
                msg = "✅ Connecté comme Viewer. Vous avez un accès lecture seule limité."
                sent_results.append(send_message(bot_token, chat_id, msg, logged_keyboard()))
                return {"ok": True, "sent": len(sent_results), "results": sent_results, "session": sess}
            if not role_password(role_name):
                sent_results.append(send_message(
                    bot_token,
                    chat_id,
                    f"❌ Aucun mot de passe configuré pour le rôle {role_name}.\nAjoutez dans .env :\n{role_key(role_name)}=VOTRE_MDP",
                ))
                return {"ok": True, "sent": len(sent_results), "results": sent_results}
            set_pending_role(chat_id, role_id, role_name)
            sent_results.append(send_message(bot_token, chat_id, f"🔐 Entrez le mot de passe du rôle : {role_name}"))
            return {"ok": True, "sent": len(sent_results), "results": sent_results}
        except Exception as exc:
            sent_results.append(send_message(bot_token, chat_id, f"❌ Erreur rôle : {exc}"))
            return {"ok": True, "sent": len(sent_results), "results": sent_results}

    # Password step
    pending = get_pending_role(chat_id)
    if pending and not get_session(chat_id):
        remaining = lockout_remaining_seconds(chat_id)
        if remaining > 0:
            sent_results.append(send_message(bot_token, chat_id, "🛡️ Accès temporairement bloqué.\nTrop de tentatives incorrectes.\nRéessayez dans 5 minutes."))
            return {"ok": True, "sent": len(sent_results), "results": sent_results}
        expected = role_password(pending["role_name"])
        given = text.strip().strip(" .;,")
        if given == expected:
            sess = set_session(chat_id, int(pending["role_id"]), pending["role_name"], n)
            clear_pending_role(chat_id)
            clear_login_attempts(chat_id)
            msg = (
                f"✅ Connecté comme {sess['role_name']}\n\n"
                "Vous pouvez poser vos questions.\n"
                "Exemples : stats csr, mes alertes csr, asn document, palette numéro, label numéro, que faire si t_item est vide ?"
            )
            sent_results.append(send_message(bot_token, chat_id, msg, logged_keyboard()))
            return {"ok": True, "sent": len(sent_results), "results": sent_results}
        attempts = record_failed_login(chat_id)
        if attempts >= 3:
            sent_results.append(send_message(bot_token, chat_id, "🛡️ Accès temporairement bloqué.\nTrop de tentatives incorrectes.\nRéessayez dans 5 minutes."))
        else:
            sent_results.append(send_message(bot_token, chat_id, "⛔ Mot de passe incorrect. Réessayez ou envoyez /start pour choisir un autre rôle."))
        return {"ok": True, "sent": len(sent_results), "results": sent_results}

    sess = get_session(chat_id)
    if not sess:
        sent_results.append(send_message(bot_token, chat_id, "🔐 Vous devez d'abord choisir un rôle. Envoyez /start."))
        return {"ok": True, "sent": len(sent_results), "results": sent_results}

    # Update last activity
    data = sessions()
    data[str(chat_id)]["last_activity_at"] = now_iso()
    save_sessions(data)

    try:
        add_user_history(chat_id, text)
        reply = route_authenticated_message(sess["role_name"], text, chat_id)
    except Exception as exc:
        reply = f"❌ Erreur pendant le traitement : {exc}"
    sent_results.append(send_message(bot_token, chat_id, reply, logged_keyboard()))
    return {"ok": True, "sent": len(sent_results), "results": sent_results}


@app.api_route("/monitor/run", methods=["GET", "POST"])
def monitor_run(
    payload: Optional[Dict[str, Any]] = Body(default=None),
    telegram_bot_token: Optional[str] = Query(default=None),
    role: str = Query("CSR"),
    max_alerts: int = Query(default=5, ge=1, le=20),
) -> Dict[str, Any]:
    """Automatic DELFOR monitoring: baseline first, then new grouped anomaly keys only."""
    payload = payload or {}
    bot_token = str(payload.get("telegram_bot_token") or telegram_bot_token or env("TELEGRAM_BOT_TOKEN", ""))
    role = str(payload.get("role") or role or "CSR")
    max_alerts = int(payload.get("max_alerts") or max_alerts or 5)
    initialize_only = bool(payload.get("initialize_only", False))

    alerts = grouped_delfor_alerts(max_rows=200)
    for alert in alerts:
        alert["Priority"] = delfor_priority(alert)
    current_keys = {a.get("AlertKey") for a in alerts if a.get("AlertKey")}
    current_signatures = {a.get("AlertKey"): a.get("AlertSignature") for a in alerts if a.get("AlertKey")}
    state = read_json(ALERT_STATE_FILE, {})
    known_keys = set(state.get("known_alert_keys") or [])

    if not state.get("baseline_initialized") or state.get("alert_key_version") != ALERT_KEY_VERSION:
        state["known_alert_keys"] = sorted(current_keys)
        state["alert_signatures"] = current_signatures
        state["baseline_initialized"] = True
        state["baseline_initialized_at"] = now_iso()
        state["alert_key_version"] = ALERT_KEY_VERSION
        state["last_run_at"] = now_iso()
        write_json(ALERT_STATE_FILE, state)
        return {
            "ok": True,
            "baseline_created": True,
            "new_alerts_count": 0,
            "sent_alerts": [],
            "message": "Baseline created. No historical alerts sent."
        }

    new_alerts = [a for a in alerts if a.get("AlertKey") not in known_keys]
    new_alerts = new_alerts[:max_alerts]
    if initialize_only:
        state["known_alert_keys"] = sorted(current_keys | known_keys)
        state["alert_signatures"] = {**(state.get("alert_signatures") or {}), **current_signatures}
        state["alert_key_version"] = ALERT_KEY_VERSION
        state["last_run_at"] = now_iso()
        write_json(ALERT_STATE_FILE, state)
        return {"ok": True, "baseline_created": False, "new_alerts_count": 0, "sent_alerts": [], "message": "Baseline updated. No Telegram alerts sent."}

    results = []
    sent_alerts = []
    for alert in new_alerts:
        priority = str(alert.get("Priority") or delfor_priority(alert))
        target_roles = get_target_roles_for_alert(str(alert.get("ProblemType") or alert.get("AlertType")), priority, alert)
        alert_payload = {
            **alert,
            "alert_type": str(alert.get("ProblemType") or alert.get("AlertType")),
            "priority": priority,
            "target_roles": target_roles,
            "message": format_new_delfor_monitor_alert(alert),
        }
        results.extend(send_alert_to_target_roles(bot_token, alert_payload, target_roles))
        known_keys.add(alert["AlertKey"])
        sent_alerts.append({
            "alert_key": alert.get("AlertKey"),
            "signature": alert.get("AlertSignature"),
            "problem_type": alert.get("ProblemType"),
            "priority": priority,
            "target_roles": target_roles,
            "customer_code": alert.get("CustomerCode"),
            "part_number": alert.get("PartNumber"),
            "t_item": alert.get("CofatItem"),
        })

    state["known_alert_keys"] = sorted(current_keys | known_keys)
    state["alert_signatures"] = {**(state.get("alert_signatures") or {}), **current_signatures}
    state["alert_key_version"] = ALERT_KEY_VERSION
    state["last_run_at"] = now_iso()
    write_json(ALERT_STATE_FILE, state)
    if not new_alerts:
        return {
            "ok": True,
            "baseline_created": False,
            "new_alerts_count": 0,
            "sent_alerts": [],
            "message": "No new grouped DELFOR anomalies detected"
        }
    return {
        "ok": True,
        "baseline_created": False,
        "new_alerts_count": len(new_alerts),
        "sent_alerts": sent_alerts,
        "telegram_messages_sent": len(results),
        "results": results[:3]
    }


@app.api_route("/monitor/magasin/preventive", methods=["GET", "POST"])
def monitor_magasin_preventive(
    payload: Optional[Dict[str, Any]] = Body(default=None),
    telegram_bot_token: Optional[str] = Query(default=None),
    role: str = Query("MAGASIN"),
    max_alerts: int = Query(default=5, ge=1, le=20),
) -> Dict[str, Any]:
    payload = payload or {}
    bot_token = str(payload.get("telegram_bot_token") or telegram_bot_token or env("TELEGRAM_BOT_TOKEN", ""))
    role = str(payload.get("role") or role or "MAGASIN")
    max_alerts = int(payload.get("max_alerts") or max_alerts or 5)
    alerts = magasin_quality_alerts(max_rows=50, preventive_only=True)
    for alert in alerts:
        raw_key = "|".join(str(alert.get(k) or "") for k in ["ProblemType", "NumeroPalette", "Article", "CartonsScannes", "TotalCartons", "QuantiteTotale"])
        alert["AlertKey"] = hashlib.sha1(raw_key.encode("utf-8")).hexdigest()[:16]
    current_keys = {a.get("AlertKey") for a in alerts if a.get("AlertKey")}
    state = read_json(ALERT_STATE_FILE, {})
    known_keys = set(state.get("magasin_preventive_known_keys") or [])
    if not state.get("magasin_preventive_baseline_initialized"):
        state["magasin_preventive_known_keys"] = sorted(current_keys)
        state["magasin_preventive_baseline_initialized"] = True
        state["magasin_preventive_baseline_at"] = now_iso()
        state["magasin_preventive_last_run_at"] = now_iso()
        write_json(ALERT_STATE_FILE, state)
        return {"ok": True, "mode": "baseline_initialized", "sent": 0, "current_alert_groups": len(current_keys)}
    new_alerts = [a for a in alerts if a.get("AlertKey") not in known_keys][:max_alerts]
    results = []
    for alert in new_alerts:
        known_keys.add(alert["AlertKey"])
        alert_type = "PALETTE_ZERO" if str(alert.get("ProblemType")) == "QUANTITE_ZERO" else "PALETTE_INCOMPLETE"
        target_roles = get_target_roles_for_alert(alert_type, "", alert)
        alert_payload = {**alert, "alert_type": alert_type, "target_roles": target_roles, "message": format_magasin_alerts([alert], "⚠️ Alerte préventive Magasin")}
        results.extend(send_alert_to_target_roles(bot_token, alert_payload, target_roles))
    state["magasin_preventive_known_keys"] = sorted(current_keys | known_keys)
    state["magasin_preventive_last_run_at"] = now_iso()
    write_json(ALERT_STATE_FILE, state)
    return {"ok": True, "mode": "new_only", "new_alerts": len(new_alerts), "sent": len(results), "results": results[:3]}


@app.get("/csr/delfor/alerts-grouped")
def alerts_grouped_api(max_rows: int = 20) -> Dict[str, Any]:
    return {"ok": True, "alerts": grouped_delfor_alerts(max_rows=max_rows)}


@app.get("/stats/csr")
def stats_csr_api() -> Dict[str, Any]:
    return {"ok": True, "stats": stats_csr()}


@app.get("/stats/magasin")
def stats_magasin_api() -> Dict[str, Any]:
    return {"ok": True, "stats": stats_magasin()}


@app.get("/alerts/delfor/prioritized/telegram")
def delfor_prioritized_telegram_api(priority: Optional[str] = None, max_rows: int = 5) -> Dict[str, Any]:
    started = time.perf_counter()
    alerts = prioritized_delfor_alerts(max_rows=50)
    if priority:
        p = priority.upper().strip()
        alerts = [a for a in alerts if a.get("Priority") == p]
    selected = alerts[:max_rows]
    reply = "✅ Aucune alerte prioritaire DELFOR GM détectée." if not selected else "\n\n---\n\n".join(format_priority_alert(a) for a in selected)
    return {"ok": True, "reply": with_sql_footer(reply, "dbo.DelforGM", started), "alerts": selected, "reply_markup": logged_keyboard()}


@app.get("/alerts/magasin/quality/telegram")
def magasin_quality_telegram_api(max_rows: int = 10) -> Dict[str, Any]:
    started = time.perf_counter()
    alerts = magasin_quality_alerts(max_rows=max_rows)
    return {"ok": True, "reply": with_sql_footer(format_magasin_alerts(alerts), "dbo.Palettes + dbo.Label", started), "alerts": alerts, "reply_markup": logged_keyboard()}


@app.get("/alerts/magasin/preventive/telegram")
def magasin_preventive_telegram_api(max_rows: int = 10) -> Dict[str, Any]:
    started = time.perf_counter()
    alerts = magasin_quality_alerts(max_rows=max_rows, preventive_only=True)
    return {"ok": True, "reply": with_sql_footer(format_magasin_alerts(alerts, "⚠️ Alerte préventive Magasin"), "dbo.Palettes", started), "alerts": alerts, "reply_markup": logged_keyboard()}


@app.get("/reports/daily/telegram")
def daily_report_telegram_api(role: str = Query("CSR")) -> Dict[str, Any]:
    started = time.perf_counter()
    return {"ok": True, "role": role, "reply": with_sql_footer(daily_report(role), "SQL COFAT", started), "reply_markup": logged_keyboard()}


@app.api_route("/reports/daily/send", methods=["GET", "POST"])
def daily_report_send_api(
    payload: Optional[Dict[str, Any]] = Body(default=None),
    telegram_bot_token: Optional[str] = Query(default=None),
    role: str = Query("CSR"),
) -> Dict[str, Any]:
    payload = payload or {}
    bot_token = str(payload.get("telegram_bot_token") or telegram_bot_token or env("TELEGRAM_BOT_TOKEN", ""))
    role = str(payload.get("role") or role or "CSR")
    started = time.perf_counter()
    reply = with_sql_footer(daily_report(role), "SQL COFAT", started)
    targets = [s for s in sessions().values() if role.lower() in role_group(s.get("role_name", "")).lower() or role.lower() in s.get("role_name", "").lower()]
    results = [send_message(bot_token, s["chat_id"], reply, logged_keyboard()) for s in targets]
    return {"ok": True, "role": role, "target_sessions": len(targets), "sent": len(results), "results": results[:3]}


@app.get("/kpi/week/telegram")
def kpi_week_telegram_api() -> Dict[str, Any]:
    started = time.perf_counter()
    data = kpi_week()
    return {"ok": True, "reply": with_sql_footer(format_kpi_week(data), "dbo.DelforGM + dbo.ASN_History", started), "kpi": data, "reply_markup": logged_keyboard()}


@app.get("/kpi/client/telegram")
def kpi_client_telegram_api(q: str = Query(...)) -> Dict[str, Any]:
    started = time.perf_counter()
    data = kpi_client(q)
    return {"ok": True, "reply": with_sql_footer(format_kpi_client(q, data), "dbo.DelforGM + dbo.ASN_History", started), "kpi": data, "reply_markup": logged_keyboard()}


@app.get("/tracking/delivery/telegram")
def delivery_tracking_telegram_api(q: str = Query(...)) -> Dict[str, Any]:
    started = time.perf_counter()
    rows = asn_rows_for_tracking(q)
    return {"ok": True, "reply": with_sql_footer(format_delivery_tracking(rows, q), "dbo.ASN_History", started), "rows": rows, "reply_markup": logged_keyboard()}


@app.get("/history/recent/telegram")
def history_recent_telegram_api(chat_id: str = Query(...)) -> Dict[str, Any]:
    return {"ok": True, "reply": format_history(chat_id), "history": recent_user_history(chat_id), "reply_markup": logged_keyboard()}


@app.post("/history/add")
def history_add_api(payload: Dict[str, Any] = Body(...)) -> Dict[str, Any]:
    chat_id = str(payload.get("chat_id") or "")
    text = str(payload.get("text") or "")
    if chat_id and text:
        add_user_history(chat_id, text)
    return {"ok": True, "count": len(recent_user_history(chat_id)) if chat_id else 0}

@app.post("/telegram/analyze")
def telegram_analyze(payload: Dict[str, Any] = Body(...)) -> Dict[str, Any]:
    """Analyze Telegram update and return a clear route for n8n branch workflow.
    This endpoint does not send Telegram messages. n8n sends the final reply.
    It also does not write to SQL; sessions are local JSON files only.
    """
    bot_token = str(payload.get("telegram_bot_token") or payload.get("bot_token") or "")
    update = payload.get("update") or payload
    n = normalize_update(update)
    if not n["valid"] or not n["chat_id"]:
        return {"ok": True, "route": "invalid", "should_send": False, "reason": "invalid telegram update"}

    chat_id = n["chat_id"]
    text = n["text"] or ""
    cb = n.get("callback_data") or ""

    if cb:
        answer_callback(bot_token, n.get("callback_query_id"), "OK")

    if cb == "LOGOUT" or text.lower().strip() in {"sortir", "/logout", "logout", "quitter"}:
        old = get_session(chat_id)
        clear_session(chat_id)
        msg = "✅ Vous avez quitté le rôle. Envoyez /start pour choisir un nouveau rôle."
        if old:
            msg = f"✅ Vous avez quitté le rôle {old.get('role_name')}. Envoyez /start pour choisir un nouveau rôle."
        return direct_context(n, "logout", msg)

    if text.lower().strip() in {"/start", "start", "commencer"}:
        roles = get_roles()
        msg = "🤖 COFAT Smart Copilot\n\nChoisissez votre rôle dans la société :"
        return direct_context(n, "roles_menu", msg, roles_keyboard(roles))

    if cb.startswith("ROLE|"):
        try:
            role_id = int(cb.split("|", 1)[1])
            role = get_role_by_id(role_id)
            if not role:
                return direct_context(n, "role_error", "❌ Rôle introuvable dans dbo.Roles.")
            role_name = str(role.get("RoleName"))
            if not is_password_required(role_name):
                sess = set_session(chat_id, role_id, role_name, n)
                clear_pending_role(chat_id)
                clear_login_attempts(chat_id)
                return direct_context(n, "login_success", "✅ Connecté comme Viewer. Vous avez un accès lecture seule limité.", logged_keyboard(), role_name=sess["role_name"], role_group=role_group(sess["role_name"]))
            if not role_password(role_name):
                return direct_context(
                    n,
                    "role_error",
                    f"❌ Aucun mot de passe configuré pour le rôle {role_name}.\nAjoutez dans .env :\n{role_key(role_name)}=VOTRE_MDP",
                )
            set_pending_role(chat_id, role_id, role_name)
            return direct_context(n, "password_required", f"🔐 Entrez le mot de passe du rôle : {role_name}", role_name=role_name, role_group=role_group(role_name))
        except Exception as exc:
            return direct_context(n, "role_error", f"❌ Erreur rôle : {exc}")

    pending = get_pending_role(chat_id)
    if pending and not get_session(chat_id):
        remaining = lockout_remaining_seconds(chat_id)
        if remaining > 0:
            return direct_context(n, "password_locked", "🛡️ Accès temporairement bloqué.\nTrop de tentatives incorrectes.\nRéessayez dans 5 minutes.")
        expected = role_password(pending["role_name"])
        given = text.strip().strip(" .;,")
        if given == expected:
            sess = set_session(chat_id, int(pending["role_id"]), pending["role_name"], n)
            clear_pending_role(chat_id)
            clear_login_attempts(chat_id)
            msg = format_help_for_role(sess["role_name"])
            return direct_context(n, "login_success", msg, logged_keyboard(), role_name=sess["role_name"], role_group=role_group(sess["role_name"]))
        attempts = record_failed_login(chat_id)
        if attempts >= 3:
            return direct_context(n, "password_locked", "🛡️ Accès temporairement bloqué.\nTrop de tentatives incorrectes.\nRéessayez dans 5 minutes.")
        return direct_context(n, "password_failed", "⛔ Mot de passe incorrect. Réessayez ou envoyez /start pour choisir un autre rôle.")

    sess = get_session(chat_id)
    if not sess:
        return direct_context(n, "no_session", "🔐 Vous devez d'abord choisir un rôle. Envoyez /start.")

    data = sessions()
    data[str(chat_id)]["last_activity_at"] = now_iso()
    save_sessions(data)
    add_user_history(chat_id, text)

    role_name = sess["role_name"]
    g = role_group(role_name)
    detected = detect_intent_for_n8n(role_name, text)
    if detected["intent"] == "help":
        return direct_context(n, "help", format_help_for_role(role_name), logged_keyboard(), role_name=role_name, role_group=g, intent="help", q=text)
    denied = unauthorized_reply_for(role_name, text, detected.get("intent", ""))
    if denied:
        return direct_context(n, "permission_denied", denied, logged_keyboard(), role_name=role_name, role_group=g, intent=detected["intent"], q=detected["q"])
    if detected["intent"] == "history":
        return direct_context(n, "sql_reply", format_history(chat_id), logged_keyboard(), role_name=role_name, role_group=g, intent="history", q=text)
    try:
        sql_reply = sql_first_reply_for_intent(detected["intent"], detected["q"])
    except Exception as exc:
        return direct_context(
            n,
            "sql_error",
            f"❌ Erreur pendant la recherche SQL en lecture seule : {exc}",
            logged_keyboard(),
            role_name=role_name,
            role_group=g,
            intent=detected["intent"],
            q=detected["q"],
        )
    if sql_reply is not None:
        return direct_context(n, "sql_reply", sql_reply, logged_keyboard(), role_name=role_name, role_group=g, intent=detected["intent"], q=detected["q"])
    context_reply = sql_context_reply_for_role(role_name, text)
    if context_reply is not None:
        return direct_context(n, "sql_reply", context_reply, logged_keyboard(), role_name=role_name, role_group=g, intent="sql_context", q=text)
    return {
        "ok": True,
        "route": "authenticated",
        "chat_id": chat_id,
        "user_id": n.get("user_id", ""),
        "username": n.get("username", ""),
        "first_name": n.get("first_name", ""),
        "text": text,
        "role_name": role_name,
        "role_group": g,
        "intent": detected["intent"],
        "q": detected["q"],
        "reply_markup": logged_keyboard(),
    }


@app.post("/rag/ask")
def rag_ask_api(payload: Dict[str, Any] = Body(...)) -> Dict[str, Any]:
    role_name = str(payload.get("role_name") or payload.get("role") or "Viewer")
    question = str(payload.get("question") or payload.get("q") or "")
    docs = read_rag_docs(role_name, question)
    return {"ok": True, "reply": llm_answer(role_name, question, docs), "sources": [name for name, _ in docs], "reply_markup": logged_keyboard()}


@app.get("/data/palettes/search")
def data_palettes_search_api(q: str = Query(...)) -> Dict[str, Any]:
    started = time.perf_counter()
    rows = search_palettes(q)
    return {"ok": True, "reply": with_sql_footer(format_palettes(rows, q), "dbo.Palettes", started), "rows": rows, "reply_markup": logged_keyboard()}


@app.get("/data/labels/search")
def data_labels_search_api(q: str = Query(...)) -> Dict[str, Any]:
    started = time.perf_counter()
    rows = search_labels(q)
    return {"ok": True, "reply": with_sql_footer(format_labels(rows, q), "dbo.Label", started), "rows": rows, "reply_markup": logged_keyboard()}


@app.get("/data/asn/search")
def data_asn_search_api(q: str = Query(...)) -> Dict[str, Any]:
    started = time.perf_counter()
    rows = search_asn(q)
    return {"ok": True, "reply": with_sql_footer(format_asn(rows, q), "dbo.ASN_History", started), "rows": rows, "reply_markup": logged_keyboard()}


@app.get("/csr/delfor/alerts-grouped/telegram")
def alerts_grouped_telegram_api(max_rows: int = 5) -> Dict[str, Any]:
    started = time.perf_counter()
    alerts = grouped_delfor_alerts(max_rows=max_rows)
    if not alerts:
        reply = "✅ Aucune alerte CSR DELFOR GM détectée."
    else:
        reply = "\n\n---\n\n".join(format_alert(a) for a in alerts[:max_rows])
    return {"ok": True, "reply": with_sql_footer(reply, "dbo.DelforGM", started), "alerts": alerts, "reply_markup": logged_keyboard()}


@app.get("/stats/csr/telegram")
def stats_csr_telegram_api() -> Dict[str, Any]:
    started = time.perf_counter()
    s = stats_csr()
    return {"ok": True, "reply": with_sql_footer(format_stats_csr(s), "dbo.DelforGM", started), "stats": s, "reply_markup": logged_keyboard()}


@app.get("/stats/magasin/telegram")
def stats_magasin_telegram_api() -> Dict[str, Any]:
    started = time.perf_counter()
    s = stats_magasin()
    return {"ok": True, "reply": with_sql_footer(format_stats_magasin(s), "dbo.Palettes + dbo.Label", started), "stats": s, "reply_markup": logged_keyboard()}
