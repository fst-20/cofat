import json
import os
import re
import time
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from .schema_registry import column_info, find_table, load_schema_registry


ALLOWED_TABLES = {
    "Palettes": {"database": "CWMS_MP", "schema": "dbo", "entity": "palette"},
    "Label": {"database": "CWMS_MP", "schema": "dbo", "entity": "label"},
    "historique_trensfert": {"database": "CWMS_MP", "schema": "dbo", "entity": "transfer"},
    "historique_trensfert_archive_20260324_125244": {"database": "CWMS_MP", "schema": "dbo", "entity": "transfer_archive"},
    "ASN_History": {"database": "EDI_CWH_NOG", "schema": "dbo", "entity": "asn"},
    "Roles": {"database": "UserManagementDB", "schema": "dbo", "entity": "role"},
}

DATE_TYPES = {"date", "datetime", "datetime2", "smalldatetime", "datetimeoffset", "time"}
NUMERIC_TYPES = {"int", "bigint", "smallint", "tinyint", "decimal", "numeric", "float", "real", "money", "smallmoney"}
NUMERIC_SEMANTIC_COLUMNS = {"QuantiteTotale", "CartonsScannes", "TotalCartons", "PoidsTotal", "Quantity", "QuantityValue", "GrossWeight", "CartonWeight", "qtyToMove", "FileSize", "Id", "IdEdi", "id", "RoleId", "DeliveredQuantity", "PackageQuantity", "TotalShipQuantity"}
ASN_VIRTUAL_COLUMNS = ["SupplierCode", "SupplierName", "CustomerCode", "CustomerName", "DeliveryDate", "Partner", "Location", "ReferenceNumber", "CarrierName", "CarrierSCAC", "TransportMode", "Equipment", "PackageQuantity", "TotalShipQuantity", "PurchaseOrderNumber", "PartNumber", "CustomerPart", "DeliveredQuantity"]
DEFAULT_PAGE_SIZE = 5
MAX_PAGE_SIZE = 50

BIG_PICKLE_SQL_SYSTEM_PROMPT = """Tu es le moteur de compréhension métier SQL de COFAT Smart Copilot.

Tu reçois une question complète en français, arabe, Derja tunisienne ou avec des fautes d’écriture, ainsi que le schéma réel des bases autorisées.

Comprends le sens complet de la demande.

Tu ne génères jamais de SQL, jamais de count_sql, jamais de data_sql et jamais de paramètres SQL.
Tu retournes uniquement un QueryPlan JSON métier strict, sans markdown et sans texte libre.

Identifie :
- la base ;
- la table ;
- les colonnes demandées ;
- tous les filtres ;
- tous les nombres ;
- les dates ;
- les opérateurs ;
- la limite ;
- le tri ;
- l’agrégation ;
- le groupement ;
- le besoin de DISTINCT.

Ne supprime jamais une condition demandée.

Règles métier :
- SAV ou service après-vente : Palettes.LigneCommande LIKE 'T-%'
- commande : Palettes.NumeroCommande
- numéro de palette : Palettes.NumeroPalette
- client : Palettes.CodeCostumer
- palette créée ou générée : Palettes.DateCreation
- palette modifiée : Palettes.DateModification
- palette scannée ou sortie : Palettes.DateScan
- étiquette créée : Label.CreatedDate
- ASN créé ou exporté : ASN_History.CreatedAt
- transfert : historique_trensfert.date_transfert
- palette incomplète : CartonsScannes < TotalCartons
- terminée : Statut = 'Terminé'
- en cours : Statut = 'En cours'

Comprendre notamment :
- supérieur à / dépasse / plus de / akther men / أكبر من : >
- inférieur à / moins de / a9al men / أقل من : <
- entre X et Y / bin X w Y / بين X و Y : BETWEEN inclusif
- égal à / exactement / يساوي : =
- différent de : !=
- commence par / tebda b / يبدأ بـ : LIKE 'valeur%'
- contient : LIKE '%valeur%'
- vide / sans / فارغ : NULL ou chaîne vide
- combien / 9adech / كم : COUNT
- somme / quantité totale : SUM
- moyenne : AVG
- différent ou distinct : DISTINCT
- dernier / e5er / آخر : ORDER BY date DESC, TOP 1

Dates :
- un jour précis utilise : date >= début du jour AND date < jour suivant
- un mois utilise : date >= premier jour du mois AND date < premier jour du mois suivant
- demain, hier et avant-hier utilisent la date système réelle.

Format obligatoire :
{
  "language": "fr|ar|derja|other",
  "intent": "sql",
  "database": null,
  "table": null,
  "entity": null,
  "action": "list|single|count|count_distinct|sum|avg|min|max|distinct|grouped",
  "select": [],
  "filters": [{"column": null, "operator": "=|!=|>|>=|<|<=|between|contains|starts_with|ends_with|is_empty|not_empty|column_lt|column_gt", "value": null, "second_value": null, "right_column": null}],
  "date_filters": [{"column": null, "start": null, "end": null}],
  "aggregate_column": null,
  "group_by": [],
  "order_by": [{"column": null, "direction": "ASC|DESC"}],
  "limit": 5,
  "use_previous_context": false,
  "needs_clarification": false,
  "clarification_question": null,
  "confidence": 0.0
}

Si le message est logique et contient table/colonne/valeur déductibles, ne clarifie pas.
Retourne uniquement le JSON demandé."""

AI_PLAN_KEYS = {
    "language", "intent", "database", "table", "entity", "action", "select", "filters", "date_filters",
    "aggregate_column", "group_by", "order_by", "limit", "use_previous_context", "needs_clarification",
    "clarification_question", "confidence",
}
FORBIDDEN_SQL_RE = re.compile(r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|MERGE|EXEC|EXECUTE|CREATE|GRANT|REVOKE|DENY|INTO|OPENROWSET|OPENDATASOURCE|xp_|sp_)\b", re.I)
COMMENT_SQL_RE = re.compile(r"(--|/\*|\*/)")
CONTEXT_REFERENCES_RE = re.compile(r"\b(seulement\s+(ceux|celles)|ce\s+fichier|cette\s+commande|le\s+plus\s+r[eé]cent|ajoute\s+aussi|continue)\b", re.I)


class BigPickleTemporaryError(RuntimeError):
    pass


class BigPickleAuthError(RuntimeError):
    pass


def q(name: str) -> str:
    if not re.match(r"^[A-Za-z0-9_]+$", str(name or "")):
        raise ValueError(f"Invalid SQL identifier: {name}")
    return f"[{name}]"


def norm(ctx: Dict[str, Any], text: str) -> str:
    low = ctx["normalize_human_text"](text or "")
    replacements = {
        "akther men": "superieur a", "akthar men": "superieur a", "a9al men": "inferieur a", " w ": " et ",
        "e5er": "dernier", "ekher": "dernier", "آخر": "dernier", "اخر": "dernier", "lbere7": "hier", "البارح": "hier",
        "9bal lbere7": "avant-hier", "9adech": "combien", "ma 3andhech": "sans", "mazelt ma kamletch": "incomplet",
        "tscanet": "scannée", "t3amlet": "créée", "mte3hom": "", "ili": "dont", "mta3 client": "client",
        "supérieure": "superieur", "supérieur": "superieur", "inférieure": "inferieur", "inférieur": "inferieur",
        "égale": "egal", "égal": "egal", "créés": "crees", "créé": "cree", "créée": "cree", "créées": "crees",
    }
    for old, new in replacements.items():
        low = low.replace(old, new)
    low = re.sub(r"\bbin\b", "entre", low)
    return re.sub(r"\s+", " ", low.replace("’", "'")).strip()


# ─────────────────────────────────────────────────────────────────────────────
# Helper : détection du concept SAV (Service Après Vente)
# Couvre toutes les variantes orthographiques, avec/sans accents, avec/sans
# tiret, en français et en Derja tunisienne.
# ─────────────────────────────────────────────────────────────────────────────
_SAV_RE = re.compile(
    r"\bsav\b"
    r"|service\s*apr[eè]s[-\s]*vente"
    r"|apr[eè]s[-\s]vente"
    r"|retours?\s+(?:sav|service|apr[eè]s)"
    r"|service\s+apres"
    r"|bade3\s+beya3"
    r"|خدمة\s+ما\s+بعد",
    re.IGNORECASE,
)


def _is_sav_message(low: str) -> bool:
    """
    Retourne True si le texte normalisé contient un indicateur SAV.
    Paramètre : low = texte déjà normalisé via norm(ctx, message).
    """
    return bool(_SAV_RE.search(low))


def registry() -> Dict[str, Any]:
    return load_schema_registry()


def normalize_identifier_spacing(text: str) -> str:
    value = str(text or "")
    value = re.sub(r"(?i)\b(palltte|pallete|pallette|palete|palette)(\d{4,})\b", r"\1 \2", value)
    value = re.sub(r"(?i)\b(commande|cmd|asn|partnumber|part\s*number)(NG\d+|\d{4,})\b", r"\1 \2", value)
    value = re.sub(r"(?i)\b([A-Za-zÀ-ÿ]+)(NG\d+)\b", r"\1 \2", value)
    value = re.sub(r"(?i)\b(partnumber)(\d+)\b", r"\1 \2", value)
    return re.sub(r"\s+", " ", value).strip()


def column_family(dtype: str, column: str = "") -> str:
    low = str(dtype or "").lower()
    if low in DATE_TYPES:
        return "date"
    if low in NUMERIC_TYPES or column in NUMERIC_SEMANTIC_COLUMNS:
        return "numeric"
    return "text"


def live_schema(ctx: Dict[str, Any]) -> Dict[str, Any]:
    loader = ctx.get("load_database_schema")
    if callable(loader):
        try:
            data = loader(False)
            if isinstance(data, dict) and data.get("tables"):
                return data
        except Exception as exc:
            ctx["logger"].warning("Big Pickle schema load failed: %s", exc)
    tables = {}
    for table, meta in ALLOWED_TABLES.items():
        info = table_info(table)
        tables[table] = {
            "database": meta["database"],
            "schema": meta["schema"],
            "table": table,
            "columns": [
                {
                    "database": meta["database"],
                    "schema": meta["schema"],
                    "table": table,
                    "name": c.get("column"),
                    "data_type": c.get("data_type"),
                    "nullable": bool(c.get("nullable", True)),
                    "family": column_family(str(c.get("data_type") or ""), str(c.get("column") or "")),
                    "ordinal_position": c.get("ordinal_position"),
                }
                for c in info.get("columns", [])
                if c.get("enabled", True) and c.get("selectable", True)
            ],
        }
    return {"read_at": None, "tables": tables}


def schema_description(ctx: Dict[str, Any]) -> str:
    data = live_schema(ctx)
    lines = []
    for table in sorted((data.get("tables") or {}).keys()):
        if table not in ALLOWED_TABLES or table == "DelforGM":
            continue
        meta = ALLOWED_TABLES[table]
        entry = (data.get("tables") or {}).get(table) or {}
        database = entry.get("database") or meta["database"]
        schema = entry.get("schema") or meta["schema"]
        lines.append(f"Table autorisée: {database}.{schema}.{table}")
        for col in entry.get("columns") or []:
            name = str(col.get("name") or col.get("column") or "")
            if not name:
                continue
            dtype = str(col.get("data_type") or "")
            nullable = "YES" if bool(col.get("nullable", True)) else "NO"
            family = str(col.get("family") or column_family(dtype, name))
            lines.append(f"- database={database}; schema={schema}; table={table}; column={name}; data_type={dtype}; nullable={nullable}; family={family}")
        if table == "ASN_History":
            lines.append("- Champs XML ASN disponibles après parsing XmlContent: " + ", ".join(ASN_VIRTUAL_COLUMNS))
    return "\n".join(lines)


def detected_columns(ctx: Dict[str, Any], message: str) -> Dict[str, List[str]]:
    low = norm(ctx, normalize_identifier_spacing(message))
    found: Dict[str, List[str]] = {}
    for table in ALLOWED_TABLES:
        for col in columns(ctx, table):
            aliases = {col, norm(ctx, col), re.sub(r"(?<!^)([A-Z])", r" \1", col).strip()}
            if any(alias and norm(ctx, alias) in low for alias in aliases):
                found.setdefault(table, []).append(col)
    return {k: list(dict.fromkeys(v)) for k, v in found.items()}


def candidate_tables(ctx: Dict[str, Any], message: str) -> List[str]:
    table = table_from_text(ctx, message)
    detected = detected_columns(ctx, message)
    result = []
    if table:
        result.append(table)
    for item in detected:
        if item not in result:
            result.append(item)
    if not result and re.search(r"\b\d{7,}\b", message or ""):
        result.append("Palettes")
    return result or list(ALLOWED_TABLES.keys())


def compact_table_catalog(ctx: Dict[str, Any], tables: List[str], include_all_columns: bool = False) -> List[Dict[str, Any]]:
    data = live_schema(ctx)
    detected = set(tables)
    catalog = []
    for table in tables:
        if table not in ALLOWED_TABLES:
            continue
        meta = ALLOWED_TABLES[table]
        entry = (data.get("tables") or {}).get(table) or {}
        cols = []
        for col in entry.get("columns") or []:
            name = str(col.get("name") or col.get("column") or "")
            if name:
                cols.append({"name": name, "type": col.get("data_type"), "family": col.get("family") or column_family(str(col.get("data_type") or ""), name), "nullable": bool(col.get("nullable", True))})
        if not cols:
            cols = [{"name": c, "type": col_info(ctx, table, c).get("data_type"), "family": column_family(str(col_info(ctx, table, c).get("data_type") or ""), c), "nullable": True} for c in columns(ctx, table)]
        if not include_all_columns:
            cols = cols[:12]
        catalog.append({"database": entry.get("database") or meta["database"], "schema": entry.get("schema") or meta["schema"], "table": table, "entity": meta["entity"], "columns": cols, "candidate": table in detected})
    return catalog


def schema_context_for_prompt(ctx: Dict[str, Any], message: str, level: int = 1, repaired_table: Optional[str] = None) -> Dict[str, Any]:
    candidates = [repaired_table] if repaired_table else candidate_tables(ctx, message)
    direct = detected_columns(ctx, message)
    if level == 1:
        tables = candidates
        compact = compact_table_catalog(ctx, tables, include_all_columns=False)
        for item in compact:
            extras = set(direct.get(item["table"], []))
            existing = {c["name"] for c in item["columns"]}
            for col in extras - existing:
                info = col_info(ctx, item["table"], col)
                item["columns"].append({"name": col, "type": info.get("data_type"), "family": column_family(str(info.get("data_type") or ""), col), "nullable": bool(info.get("nullable", True))})
    elif level == 2:
        tables = candidates[:1] if candidates else list(ALLOWED_TABLES.keys())
        compact = compact_table_catalog(ctx, tables, include_all_columns=True)
    else:
        tables = list(ALLOWED_TABLES.keys())
        compact = compact_table_catalog(ctx, tables, include_all_columns=False)
    return {"level": level, "candidate_tables": candidates, "detected_columns": direct, "tables": compact}


def business_concepts() -> str:
    return """Concepts métier courts:
- palette, pallete, pallette, palete, palltte -> Palettes
- commande palette -> Palettes.NumeroCommande
- numéro palette -> Palettes.NumeroPalette
- label, étiquette, partnumber, LicensePlateValue -> Label
- ASN, fichier XML, livraison, export -> ASN_History
- transfert, mouvement, magasin, dépôt -> historique_trensfert
- SAV -> Palettes.LigneCommande commence par T-
- en cours -> Palettes.Statut = En cours
- terminée -> Palettes.Statut = Terminé
- incomplète -> CartonsScannes < TotalCartons"""


def context_payload(ctx: Dict[str, Any], chat_id: str, message: str) -> Optional[Dict[str, Any]]:
    if not CONTEXT_REFERENCES_RE.search(message or ""):
        return None
    last = ctx.get("get_last_context", lambda _c: {})(chat_id)
    if not isinstance(last, dict) or not last:
        return None
    return {
        "last_original_message": last.get("last_original_message") or last.get("last_query"),
        "last_ai_json": last.get("last_ai_json") or last.get("ai_json"),
        "pending_clarification": last.get("pending_clarification"),
    }


def is_business_sql_candidate(ctx: Dict[str, Any], message: str) -> bool:
    original = normalize_identifier_spacing(str(message or ""))
    low = norm(ctx, original)
    if not low:
        return False
    if CONTEXT_REFERENCES_RE.search(original):
        return True
    if re.fullmatch(r"[\w\s]{0,20}", low) and low in {"bonjour", "salut", "hello", "hi", "salam", "سلام", "bom dia", "arigatou"}:
        return False
    terms = [
        "palette", "palltte", "pallete", "pallette", "palete", "commande", "ng", "asn", "xml", "label", "labels",
        "etiquette", "étiquette", "partnumber", "licenseplate", "storagelocation", "storagebin", "transfert",
        "transfer", "mouvement", "magasin", "depot", "dépôt", "cwar", "sav", "quantite", "quantity",
        "carrier", "transporteur", "customer", "supplier", "تحويل", "المخزن", "كم", "آخر",
    ]
    if any(term in low for term in terms):
        return True
    if re.search(r"\b(NG\d+|\d{7,})\b", original, re.I):
        return True
    for table in ALLOWED_TABLES:
        if table.lower() in low:
            return True
        for col in columns(ctx, table):
            if norm(ctx, col) in low:
                return True
    return False


def build_big_pickle_prompt(ctx: Dict[str, Any], message: str, chat_id: str, level: int = 1, repair_instructions: Optional[List[str]] = None, repaired_table: Optional[str] = None) -> str:
    original = str(message or "")
    normalized = normalize_identifier_spacing(original)
    current_time = ctx.get("now", datetime.now)()
    lang = ctx["detect_language"](original)
    payload = {
        "original_message": original,
        "normalized_message": normalized,
        "current_datetime": str(current_time),
        "detected_language": lang,
        "default_page_size": int(ctx.get("DEFAULT_PAGE_SIZE") or DEFAULT_PAGE_SIZE),
        "max_page_size": int(ctx.get("MAX_PAGE_SIZE") or MAX_PAGE_SIZE),
        "schema_context": schema_context_for_prompt(ctx, original, level=level, repaired_table=repaired_table),
        "business_concepts": business_concepts(),
        "previous_context": context_payload(ctx, chat_id, original),
        "context_instruction": "Si previous_context est présent, fusionne les nouveaux filtres avec last_ai_json. Sinon ignore totalement l'ancien contexte.",
        "repair_instructions": repair_instructions or [],
        "required_json_shape": {
            "language": "fr|ar|derja|other", "intent": "sql", "database": None, "table": None, "entity": None,
            "action": "list|single|count|count_distinct|sum|avg|min|max|distinct|grouped", "select": [],
            "filters": [{"column": None, "operator": "=|!=|>|>=|<|<=|between|contains|starts_with|ends_with|is_empty|not_empty|column_lt|column_gt", "value": None, "second_value": None, "right_column": None}],
            "date_filters": [{"column": None, "start": None, "end": None}], "aggregate_column": None,
            "group_by": [], "order_by": [{"column": None, "direction": "ASC|DESC"}], "limit": 5,
            "use_previous_context": False, "needs_clarification": False, "clarification_question": None, "confidence": 0.0,
        },
    }
    return json.dumps(payload, ensure_ascii=False, indent=2, default=str)


def strict_json_object(text: str) -> Dict[str, Any]:
    raw = str(text or "").strip()
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("Big Pickle response is not a JSON object")
    return data


def extract_llm_content(data: Dict[str, Any]) -> str:
    if data.get("output_text"):
        return str(data.get("output_text") or "")
    choices = data.get("choices") if isinstance(data.get("choices"), list) else []
    if choices:
        return str(((choices[0].get("message") or {}).get("content")) or choices[0].get("text") or "")
    parts = []
    for item in data.get("output", []) if isinstance(data.get("output"), list) else []:
        for c in item.get("content", []) if isinstance(item, dict) else []:
            if isinstance(c, dict) and c.get("text"):
                parts.append(str(c.get("text")))
    return "\n".join(parts)


def call_big_pickle(ctx: Dict[str, Any], message: str, chat_id: str, role: str, level: int = 1, repair_instructions: Optional[List[str]] = None, repaired_table: Optional[str] = None) -> Optional[Dict[str, Any]]:
    if ctx.get("big_pickle_enabled") is False:
        return None
    if not is_business_sql_candidate(ctx, message):
        return None
    override = ctx.get("big_pickle_override")
    if callable(override):
        return override(message, build_big_pickle_prompt(ctx, message, chat_id, level=level, repair_instructions=repair_instructions, repaired_table=repaired_table))
    env_fn = ctx.get("env") or (lambda name, default="": os.getenv(name, default).strip())
    if str(env_fn("LLM_ENABLED", "true")).lower() not in {"true", "yes", "1"}:
        raise BigPickleTemporaryError("Big Pickle désactivé par configuration")
    api_key = env_fn("LLM_API_KEY", "")
    if not api_key or "PASTE" in api_key:
        raise BigPickleTemporaryError("Clé Big Pickle absente")
    requests_mod = ctx.get("requests")
    if requests_mod is None:
        return None
    endpoint = "https://opencode.ai/zen/v1/chat/completions"
    model = "big-pickle"
    timeout_seconds = int(env_fn("BIG_PICKLE_TIMEOUT_SECONDS", "45") or 45)
    max_retries = int(env_fn("BIG_PICKLE_MAX_RETRIES", "1") or 1)
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    user_prompt = build_big_pickle_prompt(ctx, message, chat_id, level=level, repair_instructions=repair_instructions, repaired_table=repaired_table)
    ctx["_big_pickle_trace"] = {"model": model, "endpoint": endpoint, "timeout": timeout_seconds, "schema_context": schema_context_for_prompt(ctx, message, level=level, repaired_table=repaired_table), "attempts": 0, "raw_response": None}
    payload = {"model": model, "messages": [{"role": "system", "content": BIG_PICKLE_SQL_SYSTEM_PROMPT}, {"role": "user", "content": user_prompt}], "temperature": 0}
    last_error: Optional[Exception] = None
    for attempt in range(1, max_retries + 2):
        started = time.perf_counter()
        status: Any = "no_response"
        try:
            response = requests_mod.post(endpoint, headers=headers, json=payload, timeout=(10, timeout_seconds))
            status = response.status_code
            latency = time.perf_counter() - started
            ctx["logger"].info("[BIG_PICKLE_HTTP] model=%s endpoint=%s timeout=%s tentative=%s HTTP status=%s latence=%.3fs", model, endpoint, timeout_seconds, attempt, status, latency)
            if status in {401, 403}:
                raise BigPickleAuthError("Clé Big Pickle invalide ou non autorisée")
            response.raise_for_status()
            content = extract_llm_content(response.json())
            ctx["_big_pickle_trace"].update({"attempts": attempt, "raw_response": content, "http_status": status, "latency_seconds": latency})
            return strict_json_object(content)
        except BigPickleAuthError:
            raise
        except Exception as exc:
            last_error = exc
            latency = time.perf_counter() - started
            ctx["logger"].warning("[BIG_PICKLE_HTTP] model=%s endpoint=%s timeout=%s tentative=%s HTTP status=%s latence=%.3fs error=%s", model, endpoint, timeout_seconds, attempt, status, latency, exc)
            ctx["_big_pickle_trace"].update({"attempts": attempt, "http_status": status, "latency_seconds": latency, "error": str(exc)})
            if attempt > max_retries:
                break
    raise BigPickleTemporaryError(f"Big Pickle indisponible après {max_retries + 1} tentatives: {last_error}")


def table_info(table: str) -> Dict[str, Any]:
    meta = ALLOWED_TABLES.get(table)
    if not meta:
        raise ValueError("Table not allowed")
    info = find_table(registry(), table, database=meta["database"], schema=meta["schema"])
    if info:
        return info
    return {"database": meta["database"], "schema": meta["schema"], "table": table, "columns": []}


def table_sql(table: str) -> str:
    info = table_info(table)
    return ".".join(q(part) for part in [info.get("database"), info.get("schema") or "dbo", info.get("table")])


def columns(ctx: Dict[str, Any], table: str) -> List[str]:
    info = table_info(table)
    cols = [str(c.get("column")) for c in info.get("columns", []) if c.get("enabled", True) and c.get("selectable", True)]
    if not cols:
        cols = list(ctx["get_allowed_columns"](table))
    if table == "ASN_History":
        for col in ASN_VIRTUAL_COLUMNS:
            if col not in cols:
                cols.append(col)
    return cols


def col_info(ctx: Dict[str, Any], table: str, col: str) -> Dict[str, Any]:
    if table == "ASN_History" and col in ASN_VIRTUAL_COLUMNS:
        return {"column": col, "data_type": "nvarchar", "virtual": True, "selectable": True, "searchable": True}
    info = column_info(table_info(table), col)
    if info:
        return info
    if col in columns(ctx, table):
        return {"column": col, "data_type": "nvarchar", "selectable": True, "searchable": True}
    raise ValueError(f"Column not allowed: {col}")


def is_numeric(ctx: Dict[str, Any], table: str, col: str) -> bool:
    dtype = str(col_info(ctx, table, col).get("data_type") or "").lower()
    return col in NUMERIC_SEMANTIC_COLUMNS or dtype in NUMERIC_TYPES


def numeric_expr(col: str) -> str:
    raw = f"NULLIF(LTRIM(RTRIM(CAST({q(col)} AS NVARCHAR(4000)))), '')"
    return f"CASE WHEN ISNUMERIC({raw}) = 1 THEN CONVERT(decimal(38,10), {raw}) END"


def asn_xml_expr(col: str) -> str:
    paths = {
        "SupplierCode": "(//SupplierCode/text())[1]", "SupplierName": "(//SupplierName/text())[1]",
        "CustomerCode": "(//CustomerCode/text())[1]", "CustomerName": "(//CustomerName/text())[1]",
        "DeliveryDate": "(//DeliveryDate/text())[1]", "Partner": "(//Partner/text())[1]", "Location": "(//Location/text())[1]",
        "ReferenceNumber": "(//ReferenceNumber/text())[1]", "CarrierName": "(//CarrierName/text())[1]",
        "CarrierSCAC": "(//CarrierSCAC/text())[1]", "TransportMode": "(//TransportMode/text())[1]", "Equipment": "(//Equipment/text())[1]",
        "PackageQuantity": "(//PackageQuantity/text())[1]", "TotalShipQuantity": "(//TotalShipQuantity/text())[1]",
        "PurchaseOrderNumber": "(//PurchaseOrderNumber/text())[1]", "PartNumber": "(//PartNumber/text())[1]",
        "CustomerPart": "(//CustomerPart/text())[1]", "DeliveredQuantity": "(//DeliveredQuantity/text())[1]",
    }
    xml_text = "REPLACE(REPLACE(CAST([XmlContent] AS NVARCHAR(MAX)), 'encoding=\"utf-8\"', ''), 'encoding=\"UTF-8\"', '')"
    return f"CAST({xml_text} AS XML).value('{paths[col]}', 'nvarchar(4000)')"


def sql_value_expr(ctx: Dict[str, Any], table: str, col: str) -> str:
    if table == "ASN_History" and col in ASN_VIRTUAL_COLUMNS:
        return asn_xml_expr(col)
    return q(col)


def sql_numeric_expr(ctx: Dict[str, Any], table: str, col: str) -> str:
    if table == "ASN_History" and col in ASN_VIRTUAL_COLUMNS:
        raw = f"NULLIF(LTRIM(RTRIM({asn_xml_expr(col)})), '')"
        return f"CASE WHEN ISNUMERIC({raw}) = 1 THEN CONVERT(decimal(38,10), {raw}) END"
    return numeric_expr(col)


def build_service_after_sale_filter() -> str:
    trimmed = "LTRIM(RTRIM(Article))"
    return f"LEN({trimmed}) - LEN(REPLACE({trimmed}, ' ', '')) >= 1"


def plan_base(ctx: Dict[str, Any], **updates: Any) -> Dict[str, Any]:
    plan = {
        "language": "fr", "action": "list", "database": None, "table": None, "entity": None, "select": [], "filters": [], "time_filters": [],
        "group_by": [], "aggregations": [], "distinct": False, "order_by": [], "cardinality": "multiple", "limit": 5, "page_size": 5,
        "pagination": True, "context_operation": "new", "confidence": 0.0, "unresolved": [], "hidden_verification_columns": [],
    }
    plan.update(updates)
    return plan


def filt(col: str, op: str, value: Any = None, right_col: Optional[str] = None) -> Dict[str, Any]:
    return {"left": {"type": "column", "column": col}, "operator": op, "right": {"type": "column", "column": right_col} if right_col else {"type": "value", "value": value, "column": None}}


def table_from_text(ctx: Dict[str, Any], message: str) -> Optional[str]:
    low = norm(ctx, message)
    if re.search(r"\b(role|rolename)\b", low):
        return "Roles"
    if re.search(r"\b(asn|xml|fichier|livraison|export|mslavinski|csedano|cbasurto)\b", low):
        return "ASN_History"
    if re.search(r"\b(label|labels|étiquette|étiquettes|partnumber|supplierpn|licenseplate|storagebin)\b", low):
        return "Label"
    if re.search(r"\b(transfert|transferts|mouvement|mouvements|magasin|cwar|qtytomove|locafrom|locato)\b", low):
        return "historique_trensfert"
    if re.search(r"\b(palette|palettes|commande|commandes|sav|service après-vente|client|quantitetotale|quantite totale|status2|status1|statut|cartons)\b", low):
        return "Palettes"
    if "article" in low:
        return "historique_trensfert" if re.search(r"\b(transfert|mouvement)\b", low) else "Palettes"
    return None


def date_col(table: str, text: str, ctx: Dict[str, Any]) -> Optional[str]:
    low = norm(ctx, text)
    if table == "Palettes":
        if re.search(r"\b(scan|sorti|sortie|sortent)\b", low):
            return "DateScan"
        if "modifi" in low:
            return "DateModification"
        return "DateCreation"
    if table == "Label":
        return "ModifiedDate" if "modifi" in low else "CreatedDate"
    if table == "ASN_History":
        return "DeliveryDate" if "livraison" in low else "CreatedAt"
    if table.startswith("historique_trensfert"):
        return "date_transfert"
    if table == "Roles":
        return "CreatedAt"
    return None


def parse_date_range(ctx: Dict[str, Any], message: str, table: str) -> Optional[Dict[str, Any]]:
    low = norm(ctx, message)
    col = date_col(table, message, ctx)
    if not col:
        return None
    exact_dt = re.search(r"\b(20\d{2}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}(?:\.\d{1,7})?)\b", message or "")
    if exact_dt:
        return {"column": col, "raw_expression": exact_dt.group(1), "start": exact_dt.group(1), "end": None, "inclusive_start": True, "inclusive_end": True, "exact": True}
    today = date.today()
    target = None
    raw = None
    if re.search(r"\bavant[- ]hier\b", low):
        target, raw = today - timedelta(days=2), "avant-hier"
    elif re.search(r"\bdemain\b", low):
        target, raw = today + timedelta(days=1), "demain"
    elif re.search(r"\bhier\b", low):
        target, raw = today - timedelta(days=1), "hier"
    explicit = ctx["parse_french_date"](message)
    if explicit:
        target, raw = explicit, str(explicit)
    year = re.search(r"\b(20\d{2})\b", low)
    if not target and year and re.search(r"\b(créé en|cree en|année|annee)\b", low):
        y = int(year.group(1))
        return {"column": col, "raw_expression": year.group(1), "start": f"{y}-01-01 00:00:00", "end": f"{y + 1}-01-01 00:00:00", "inclusive_start": True, "inclusive_end": False}
    if target:
        start, end = ctx["day_bounds"](target)
        return {"column": col, "raw_expression": raw, "start": start, "end": end, "inclusive_start": True, "inclusive_end": False}
    return None


def add_filter(plan: Dict[str, Any], col: str, op: str, value: Any = None, right_col: Optional[str] = None) -> None:
    plan["filters"] = [item for item in plan.get("filters") or [] if (item.get("left") or {}).get("column") != col]
    plan["filters"].append(filt(col, op, value, right_col))


def default_select(ctx: Dict[str, Any], table: str, detail: str = "summary") -> List[str]:
    if detail == "all":
        return [c for c in columns(ctx, table) if not (table != "ASN_History" and c == "XmlContent")]
    if table == "Palettes":
        return [c for c in ctx["PALETTE_DISPLAY_COLUMNS"] if c in columns(ctx, table)]
    if table == "Label":
        return [c for c in ctx["LABEL_DISPLAY_COLUMNS"] if c in columns(ctx, table)]
    if table == "ASN_History":
        return [c for c in ["Id", "FileName", "DocumentNumber", "Status", "UserName", "CreatedAt", "FileSize", "XmlContent"] if c in columns(ctx, table)]
    if table == "historique_trensfert":
        return [c for c in ["id", "cwar", "item", "locaFrom", "locaTo", "qtyToMove", "clot", "date_transfert"] if c in columns(ctx, table)]
    if table == "Roles":
        return [c for c in ["RoleId", "RoleName", "Description", "CreatedAt", "UpdatedAt"] if c in columns(ctx, table)]
    return columns(ctx, table)[:10]


def extract_select(ctx: Dict[str, Any], message: str, table: str, action: str) -> List[str]:
    low = norm(ctx, message)
    if action == "distinct" and table == "Palettes" and "commande" in low:
        return ["NumeroCommande"]
    if re.search(r"\b(toutes les informations|tous les champs|all)\b", low):
        return default_select(ctx, table, "all")
    source = low
    explicit = re.search(r"\b(?:uniquement|seulement|affiche|donne(?:r| moi)?)\s+(.+?)(?:\s+(?:des|de|du|pour|où|ou|avec|dont)\b|$)", low)
    if explicit:
        source = explicit.group(1)
    selected = []
    alias_select = {
        "document number": "DocumentNumber", "documentnumber": "DocumentNumber", "username": "UserName", "user name": "UserName",
        "partnumber": "PartNumber", "part number": "PartNumber", "transporteur": "CarrierName", "carriername": "CarrierName", "carrier name": "CarrierName",
    }
    for alias, col in alias_select.items():
        if alias in source and col in columns(ctx, table):
            selected.append(col)
    for col in columns(ctx, table):
        if col == "StorageBin" and re.search(r"\bsans\s+storagebin\b", low) and not re.search(r"\b(uniquement|affiche|champ)\s+storagebin\b", low):
            continue
        if re.search(rf"\b{re.escape(norm(ctx, col))}\b", source, re.I):
            selected.append(col)
    return list(dict.fromkeys(selected))


def planner(ctx: Dict[str, Any], message: str, chat_id: str = "") -> Optional[Dict[str, Any]]:
    low = norm(ctx, message)
    if not ctx["is_cofat_related"](message, ctx["get_last_context"](chat_id)) and not re.search(r"\b(role|rolename|qtytomove|quantitetotale|status2)\b", low):
        return None
    table = table_from_text(ctx, message)
    if not table:
        return None
    meta = ALLOWED_TABLES[table]
    action = "list"
    if re.search(r"\b(combien|nombre|count)\b", low):
        action = "count"
    elif re.search(r"\b(somme|sum|quantité totale|quantite totale)\b", low) and table == "Palettes":
        action = "sum"
    elif re.search(r"\b(moyenne|avg)\b", low):
        action = "avg"
    elif re.search(r"\b(distinctes?|diff[eé]rentes?|differentes?)\b", low):
        action = "distinct"
    elif re.search(r"\bderni[eè]re?\s+commande\b", low) and (re.search(r"\bsav\b", low) or "service après-vente" in low):
        action = "grouped_list"
    plan = plan_base(ctx, language=ctx["detect_language"](message), action=action, database=meta["database"], table=table, entity=meta["entity"], confidence=0.86)
    if ("derni" in low or "latest" in low or "plus récent" in low) and action == "list":
        plan["action"] = "single"
        plan["cardinality"] = "single"
        plan["limit"] = plan["page_size"] = 1
        plan["pagination"] = False
    explicit_last = re.search(r"\b(?:les|des|donne|a3tini)?\s*(\d{1,2})\s+(?:derni|e5er)", low)
    if explicit_last:
        n = max(1, min(int(explicit_last.group(1)), ctx["MAX_TELEGRAM_ROWS"]))
        plan["action"] = "list"
        plan["cardinality"] = "multiple"
        plan["limit"] = plan["page_size"] = n
        plan["pagination"] = False
    if _is_sav_message(low):
        add_filter(plan, "Article", "service_after_sale")
    if "incomplet" in low or "pas finis" in low or "pas termin" in low:
        add_filter(plan, "CartonsScannes", "column_lt", right_col="TotalCartons")
    if "en cours" in low and table == "Palettes":
        add_filter(plan, "Statut", "=", "En cours")
    if re.search(r"\btermin", low) and table == "Palettes":
        add_filter(plan, "Statut", "=", "Terminé")
    client = re.search(r"\bclient\s+(\d+)\b", low)
    if client and "CodeCostumer" in columns(ctx, table):
        add_filter(plan, "CodeCostumer", "=", client.group(1))
    command = ctx["ng_reference"](message)
    if command:
        add_filter(plan, "DocumentNumber" if table == "ASN_History" else "NumeroCommande", "contains" if table == "ASN_History" else "=", command)
    filename = ctx.get("extract_xml_filename", lambda _m: None)(message)
    if filename and table == "ASN_History":
        plan["filters"] = [item for item in plan.get("filters") or [] if (item.get("left") or {}).get("column") != "DocumentNumber"]
        add_filter(plan, "FileName", "=", filename)
    if table == "ASN_History" and not filename and re.search(r"\bce\s+fichier|cette\s+asn|ce\s+xml\b", low):
        last = ctx.get("get_last_context", lambda _c: {})(chat_id)
        context_file = str(last.get("file_name") or last.get("key_value") or "") if isinstance(last, dict) else ""
        if context_file:
            add_filter(plan, "FileName", "=", context_file)
    palette_no = ctx.get("palette_number_reference", lambda _m: None)(message)
    if palette_no and table == "Palettes":
        add_filter(plan, "NumeroPalette", "=", palette_no)
    part = ctx["partnumber_reference"](message)
    if part and "PartNumber" in columns(ctx, table):
        add_filter(plan, "PartNumber", "=", part)
    article = ctx["article_reference"](message)
    if article:
        add_filter(plan, "item" if table.startswith("historique_trensfert") else "Article", "=", article)
    if "mslavinski" in low and "UserName" in columns(ctx, table):
        add_filter(plan, "UserName", "=", "MSLAVINSKI")
    status = re.search(r"\bstatus\s*(?:=|:|est)?\s*([A-Za-z0-9_-]+)\b", message or "", re.I)
    if status and "Status" in columns(ctx, table):
        add_filter(plan, "Status", "=", status.group(1))
    status2 = re.search(r"\bstatus2\s*(?:=|:|est)?\s*([A-Za-z0-9_-]+)\b", low)
    if status2 and "Status2" in columns(ctx, table):
        add_filter(plan, "Status2", "=", status2.group(1))
    if table == "Label" and ("storagebin" in low or "emplacement" in low or "rang" in low) and re.search(r"\b(sans|vide|null|pas encore)\b", low):
        add_filter(plan, "StorageBin", "is_empty")
    if "cwh" in low and "cwar" in columns(ctx, table):
        add_filter(plan, "cwar", "=", "CWH")
    num_col = "QuantiteTotale" if table == "Palettes" else "Quantity" if table == "Label" else "qtyToMove" if table.startswith("historique_trensfert") else ""
    if num_col:
        between = re.search(r"\b(?:entre|comprise entre)\s+(\d+(?:[.,]\d+)?)\s+(?:et|w|a|à)\s+(\d+(?:[.,]\d+)?)", low)
        if between:
            add_filter(plan, num_col, "between", [between.group(1).replace(",", "."), between.group(2).replace(",", ".")])
        else:
            comp = re.search(r"\b(?:quantite\s*totale|quantitetotale|quantite|quantité|qtytomove)\D{0,40}(?:est\s+)?(superieur\s*(?:a|à)|>|inferieur\s*(?:a|à)|<|egal\s*(?:a|à)|=)\s*(\d+(?:[.,]\d+)?)", low)
            if not comp:
                comp = re.search(r"\b(superieur\s*(?:a|à)|>|inferieur\s*(?:a|à)|<|egal\s*(?:a|à)|=)\s*(\d+(?:[.,]\d+)?)", low)
            if comp:
                op_text, val = comp.group(1), comp.group(2).replace(",", ".")
                add_filter(plan, num_col, ">" if ">" in op_text or "superieur" in op_text else "<" if "<" in op_text or "inferieur" in op_text else "=", val)
            else:
                implicit_eq = re.search(r"\b(?:quantite\s*totale|quantitetotale|quantite|quantité|qtytomove)\D{0,20}(\d+(?:[.,]\d+)?)\b", low)
                if implicit_eq:
                    add_filter(plan, num_col, "=", implicit_eq.group(1).replace(",", "."))
    for col in columns(ctx, table):
        pat = re.search(rf"\b{re.escape(norm(ctx, col))}\s*(=|:|est)\s*([A-Za-z0-9_.-]+)", low, re.I)
        if pat and not any((f.get("left") or {}).get("column") == col for f in plan["filters"]):
            add_filter(plan, col, "=", pat.group(2))
    dr = parse_date_range(ctx, message, table)
    if dr:
        plan["time_filters"] = [dr]
    select = extract_select(ctx, message, table, plan["action"])
    if select:
        plan["select"] = select
    if plan["action"] == "sum":
        plan["aggregations"] = [{"function": "SUM", "column": "QuantiteTotale", "alias": "sum_QuantiteTotale"}]
    if plan["action"] == "count":
        plan["aggregations"] = [{"function": "COUNT", "column": "*", "alias": "count"}]
    if plan["action"] == "distinct":
        plan["distinct"] = True
        if not plan["select"] and table == "Palettes":
            plan["select"] = ["NumeroCommande"]
    if plan["action"] == "grouped_list":
        plan["group_by"] = ["NumeroCommande"]
        plan["select"] = ["NumeroCommande"]
        plan["aggregations"] = [{"function": "MAX", "column": "DateCreation", "alias": "DerniereDate"}]
        plan["order_by"] = [{"column": "DerniereDate", "direction": "DESC"}, {"column": "NumeroCommande", "direction": "DESC"}]
        plan["limit"] = plan["page_size"] = 1
        plan["pagination"] = False
    if not plan["order_by"] and (plan["cardinality"] == "single" or explicit_last):
        dcol = date_col(table, message, ctx)
        fallback = "Id" if "Id" in columns(ctx, table) else "IdEdi" if "IdEdi" in columns(ctx, table) else "id" if "id" in columns(ctx, table) else None
        plan["order_by"] = [{"column": dcol, "direction": "DESC"}] + ([{"column": fallback, "direction": "DESC"}] if fallback else [])
    return plan


def semantic_atoms(ctx: Dict[str, Any], message: str) -> List[str]:
    low = norm(ctx, message)
    atoms = []
    table = table_from_text(ctx, message)
    if table:
        atoms.append(f"table:{table}")
    if "derni" in low or "e5er" in low or "plus récent" in low:
        atoms.append("latest")
    if re.search(r"\b(superieur|>)\b", low):
        atoms.append("operator:>")
    if re.search(r"\b(inferieur|<)\b", low):
        atoms.append("operator:<")
    if re.search(r"\b(egal|=)\b", low):
        atoms.append("operator:=")
    if re.search(r"\b(entre|comprise)\b", low):
        atoms.append("operator:between")
    if parse_date_range(ctx, message, table) if table else False:
        atoms.append("date")
    if _is_sav_message(low):
        atoms.append("concept:sav")
    for num in re.findall(r"\b\d+(?:[.,]\d+)?\b", low):
        atoms.append(f"value:{num.replace(',', '.')}")
    return list(dict.fromkeys(atoms))


def critic(ctx: Dict[str, Any], message: str, plan: Dict[str, Any]) -> Dict[str, Any]:
    atoms = semantic_atoms(ctx, message)
    represented = set()
    if plan.get("table"):
        represented.add(f"table:{plan['table']}")
    if plan.get("order_by") or plan.get("cardinality") == "single":
        represented.add("latest")
    if plan.get("time_filters"):
        represented.add("date")
    for f in plan.get("filters") or []:
        op = f.get("operator")
        represented.add(f"operator:{op}")
        right = f.get("right") or {}
        if right.get("value") is not None:
            vals = right.get("value") if isinstance(right.get("value"), list) else [right.get("value")]
            for val in vals:
                represented.add(f"value:{val}")
        # Le filtre SAV utilise Article+service_after_sale (pas LigneCommande)
        col = (f.get("left") or {}).get("column")
        op = f.get("operator")
        if col == "LigneCommande" or (col == "Article" and op == "service_after_sale"):
            represented.add("concept:sav")
    missing = [a for a in atoms if a.startswith(("table:", "operator:", "date", "concept:")) and a not in represented]
    return {"valid": not missing, "semantic_atoms": atoms, "missing_atoms": missing, "incorrect_atoms": [], "repair_instructions": [f"Ajouter {m}" for m in missing]}


def validate_plan(ctx: Dict[str, Any], plan: Dict[str, Any]) -> Dict[str, Any]:
    table = plan.get("table")
    if table not in ALLOWED_TABLES or table == "DelforGM" or os.getenv("DELFOR_ENABLED", "false").lower() in {"1", "true", "yes"} and table == "DelforGM":
        raise ValueError("Table not allowed")
    hidden = set(plan.get("hidden_verification_columns") or [])
    for col in list(plan.get("select") or []) + list(plan.get("group_by") or []) + [o.get("column") for o in plan.get("order_by") or [] if isinstance(o, dict)]:
        col_info(ctx, table, col)
    for agg in plan.get("aggregations") or []:
        col = agg.get("column")
        if col and col != "*":
            col_info(ctx, table, col)
    for f in plan.get("filters") or []:
        left = (f.get("left") or {}).get("column")
        col_info(ctx, table, left)
        hidden.add(left)
        if (f.get("right") or {}).get("type") == "column":
            right = (f.get("right") or {}).get("column")
            col_info(ctx, table, right)
            hidden.add(right)
    for tf in plan.get("time_filters") or []:
        col_info(ctx, table, tf.get("column"))
        hidden.add(tf.get("column"))
    plan["hidden_verification_columns"] = [c for c in hidden if c]
    return plan


def filter_sql(ctx: Dict[str, Any], table: str, item: Dict[str, Any]) -> Tuple[str, List[Any]]:
    col = (item.get("left") or {}).get("column")
    op = item.get("operator")
    right = item.get("right") or {}
    val = right.get("value")
    if op == "service_after_sale":
        return build_service_after_sale_filter(), []
    if right.get("type") == "column":
        rcol = right.get("column")
        lsql = sql_numeric_expr(ctx, table, col) if is_numeric(ctx, table, col) else sql_value_expr(ctx, table, col)
        rsql = sql_numeric_expr(ctx, table, rcol) if is_numeric(ctx, table, rcol) else sql_value_expr(ctx, table, rcol)
        symbol = {"column_lt": "<", "column_lte": "<=", "column_gt": ">", "column_gte": ">="}[op]
        return f"{lsql} {symbol} {rsql}", []
    if op in {"=", "!=", ">", ">=", "<", "<="}:
        if is_numeric(ctx, table, col) and re.match(r"^-?\d+(?:\.\d+)?$", str(val)):
            return f"{sql_numeric_expr(ctx, table, col)} {op} ?", [val]
        return f"LTRIM(RTRIM(CAST({sql_value_expr(ctx, table, col)} AS NVARCHAR(4000)))) {'<>' if op == '!=' else op} ?", [val]
    if op == "contains":
        return f"CAST({sql_value_expr(ctx, table, col)} AS NVARCHAR(4000)) LIKE ?", [f"%{val}%"]
    if op == "starts_with":
        return f"CAST({sql_value_expr(ctx, table, col)} AS NVARCHAR(4000)) LIKE ?", [f"{val}%"]
    if op == "ends_with":
        return f"CAST({sql_value_expr(ctx, table, col)} AS NVARCHAR(4000)) LIKE ?", [f"%{val}"]
    if op == "is_empty":
        expr = sql_value_expr(ctx, table, col)
        return f"({expr} IS NULL OR LTRIM(RTRIM(CAST({expr} AS NVARCHAR(4000)))) = '')", []
    if op == "is_not_empty":
        expr = sql_value_expr(ctx, table, col)
        return f"({expr} IS NOT NULL AND LTRIM(RTRIM(CAST({expr} AS NVARCHAR(4000)))) <> '')", []
    if op == "between":
        vals = val if isinstance(val, list) else []
        expr = sql_numeric_expr(ctx, table, col) if is_numeric(ctx, table, col) else sql_value_expr(ctx, table, col)
        return f"{expr} >= ? AND {expr} <= ?", [vals[0], vals[1]]
    raise ValueError(f"Operator not allowed: {op}")


def compile_sql(ctx: Dict[str, Any], plan: Dict[str, Any], offset: int = 0) -> Dict[str, Any]:
    table = plan["table"]
    action = plan.get("action") or "list"
    select = list(plan.get("select") or [])
    if not select and action not in {"count", "count_distinct", "sum", "avg", "min", "max", "grouped", "grouped_list"}:
        select = default_select(ctx, table)
    visible_select = list(select)
    for hidden in plan.get("hidden_verification_columns") or []:
        if hidden in columns(ctx, table) and hidden not in select and not col_info(ctx, table, hidden).get("virtual"):
            select.append(hidden)
    if table == "ASN_History" and "XmlContent" in columns(ctx, table) and "XmlContent" not in select:
        select.append("XmlContent")
    where_parts, params = [], []
    for item in plan.get("filters") or []:
        part, p = filter_sql(ctx, table, item)
        where_parts.append(part)
        params.extend(p)
    for tf in plan.get("time_filters") or []:
        col = tf["column"]
        if tf.get("exact"):
            where_parts.append(f"{q(col)} = CONVERT(datetime2(7), ?)")
            params.append(tf.get("start"))
        elif tf.get("start") and tf.get("end"):
            where_parts.append(f"{q(col)} >= CONVERT(datetime2(7), ?) AND {q(col)} < CONVERT(datetime2(7), ?)")
            params.extend([tf.get("start"), tf.get("end")])
    where = " WHERE " + " AND ".join(where_parts) if where_parts else ""
    base = table_sql(table)
    page_size = max(1, min(int(plan.get("page_size") or plan.get("limit") or 5), ctx["MAX_TELEGRAM_ROWS"]))
    if exact_palette_number(plan):
        page_size = max(page_size, DEFAULT_PAGE_SIZE)
    order_parts = []
    for item in plan.get("order_by") or []:
        col = item.get("column")
        direction = "DESC" if str(item.get("direction") or "ASC").upper() == "DESC" else "ASC"
        order_parts.append(f"{sql_value_expr(ctx, table, col)} {direction}")
    if not order_parts and visible_select and action in {"list", "distinct"} and set(visible_select) != set(default_select(ctx, table)):
        first_orderable = next((c for c in visible_select if not col_info(ctx, table, c).get("virtual")), None)
        if first_orderable:
            order_parts.append(q(first_orderable))
        elif table == "ASN_History" and "CreatedAt" in columns(ctx, table):
            order_parts.append("[CreatedAt] DESC")
    if action == "count":
        page_sql = count_sql = f"SELECT COUNT(1) AS [count] FROM {base}{where}"
    elif action in {"sum", "avg", "min", "max", "count_distinct"}:
        agg = (plan.get("aggregations") or [{}])[0]
        col = agg.get("column") or "*"
        count_sql = f"SELECT COUNT(1) AS [total] FROM {base}{where}"
        if action == "count_distinct":
            expr = sql_value_expr(ctx, table, col)
            page_sql = f"SELECT COUNT(DISTINCT {expr}) AS [count_distinct_{col}] FROM {base}{where}"
        else:
            func = {"sum": "SUM", "avg": "AVG", "min": "MIN", "max": "MAX"}[action]
            expr = sql_numeric_expr(ctx, table, col) if action in {"sum", "avg"} or is_numeric(ctx, table, col) else sql_value_expr(ctx, table, col)
            page_sql = f"SELECT {func}({expr}) AS [{action}_{col}] FROM {base}{where}"
    elif action in {"grouped", "grouped_list"}:
        sub = f"SELECT [NumeroCommande], MAX([DateCreation]) AS [DerniereDate] FROM {base}{where} GROUP BY [NumeroCommande]"
        count_sql = f"SELECT COUNT(1) AS [total] FROM ({sub}) AS grouped"
        page_sql = f"{sub} ORDER BY [DerniereDate] DESC, [NumeroCommande] DESC OFFSET ? ROWS FETCH NEXT ? ROWS ONLY"
    else:
        if not select:
            select = default_select(ctx, table)
        select_sql = ", ".join(q(c) for c in select if not col_info(ctx, table, c).get("virtual"))
        distinct = "DISTINCT " if plan.get("distinct") else ""
        if plan.get("distinct") and visible_select:
            count_sql = f"SELECT COUNT(DISTINCT {q(visible_select[0])}) AS [total] FROM {base}{where}"
        else:
            count_sql = f"SELECT COUNT(1) AS [total] FROM {base}{where}"
        order = " ORDER BY " + ", ".join(order_parts) if order_parts else ""
        # OFFSET/FETCH exige un ORDER BY — on en ajoute un neutre si absent
        if offset != 0 and not order_parts:
            order = " ORDER BY (SELECT NULL)"
        page_sql = f"SELECT {distinct}TOP ({page_size}) {select_sql} FROM {base}{where}{order}" if offset == 0 else f"SELECT {distinct}{select_sql} FROM {base}{where}{order} OFFSET ? ROWS FETCH NEXT ? ROWS ONLY"
    count_params = list(params)
    page_params = list(params)
    if action in {"grouped", "grouped_list"} or (offset and action not in {"count", "sum", "avg", "min", "max", "count_distinct"}):
        page_params.extend([offset, page_size])
    ctx["assert_select_only"](count_sql)
    ctx["assert_select_only"](page_sql)
    return {"count_sql": count_sql, "page_sql": page_sql, "count_params": count_params, "page_params": page_params, "visible_select": visible_select, "page_size": page_size}


def compare_value(left: Any, op: str, right: Any) -> bool:
    if op in {"=", "!="}:
        ok = str(left or "").strip().lower() == str(right or "").strip().lower()
        return ok if op == "=" else not ok
    try:
        lnum = Decimal(str(left).strip())
        if op == "between":
            return Decimal(str(right[0])) <= lnum <= Decimal(str(right[1]))
        rnum = Decimal(str(right).strip())
    except Exception:
        return True
    return {">": lnum > rnum, ">=": lnum >= rnum, "<": lnum < rnum, "<=": lnum <= rnum}.get(op, True)


def validate_rows(plan: Dict[str, Any], rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    if plan.get("action") in {"count", "count_distinct", "sum", "avg", "min", "max", "grouped", "grouped_list"}:
        return {"valid": True, "failures": []}
    # ── Exact palette lookup: group rows by palette before validating ────────
    # A single palette may have multiple NumeroLot rows; treat them as one entity.
    is_palette_lookup = bool(exact_palette_number(plan))
    if is_palette_lookup:
        # Collect distinct NumeroPalette values across all rows
        distinct_palettes = {str(row.get("NumeroPalette") or "").strip() for row in (rows or [])}
        # If only one distinct palette is returned, validation is always valid
        # (multiple lots for the same palette are expected and correct)
        if len(distinct_palettes) <= 1:
            return {"valid": True, "failures": []}
        # Multiple different NumeroPalette values → validate normally (each palette is a separate entity)
        failures = []
        for index, row in enumerate(rows, 1):
            for item in plan.get("filters") or []:
                col = (item.get("left") or {}).get("column")
                op = item.get("operator")
                right = item.get("right") or {}
                val = row.get(col)
                if op in {"=", "!=", ">", ">=", "<", "<=", "between"} and not compare_value(val, op, right.get("value")):
                    failures.append(f"row {index}: {col} violates {op}")
        return {"valid": not failures, "failures": failures}
    # ── Normal (non-palette-lookup) validation ───────────────────────────────
    failures = []
    if len(rows or []) > int(plan.get("limit") or plan.get("page_size") or DEFAULT_PAGE_SIZE):
        failures.append("limit violated")
    for index, row in enumerate(rows, 1):
        for item in plan.get("filters") or []:
            col = (item.get("left") or {}).get("column")
            op = item.get("operator")
            right = item.get("right") or {}
            val = row.get(col)
            if op == "is_empty" and str(val or "").strip():
                failures.append(f"row {index}: {col} not empty")
            elif op == "service_after_sale":
                article = str(row.get("Article") or "").strip()
                if len(article) - len(article.replace(" ", "")) < 1:
                    failures.append(f"row {index}: Article not service_after_sale")
            elif op == "starts_with" and not str(val or "").strip().startswith(str(right.get("value") or "")):
                failures.append(f"row {index}: {col} not starts_with {right.get('value')}")
            elif op == "contains" and str(right.get("value") or "").lower() not in str(val or "").lower():
                failures.append(f"row {index}: {col} not contains {right.get('value')}")
            elif op in {"=", "!=", ">", ">=", "<", "<=", "between"} and not compare_value(val, op, right.get("value")):
                failures.append(f"row {index}: {col} violates {op}")
            elif op == "column_lt":
                other = (right or {}).get("column")
                if not compare_value(row.get(col), "<", row.get(other)):
                    failures.append(f"row {index}: {col} not < {other}")
            elif op == "column_gt":
                other = (right or {}).get("column")
                if not compare_value(row.get(col), ">", row.get(other)):
                    failures.append(f"row {index}: {col} not > {other}")
        for tf in plan.get("time_filters") or []:
            col = tf.get("column")
            value = str(row.get(col) or "")
            if value:
                if tf.get("exact") and tf.get("start") and value[:19] == str(tf.get("start"))[:19]:
                    continue
                if tf.get("start") and value < str(tf.get("start")):
                    failures.append(f"row {index}: {col} before start")
                if tf.get("end") and value >= str(tf.get("end")):
                    failures.append(f"row {index}: {col} after end")
    return {"valid": not failures, "failures": failures}


validate_result_rows = validate_rows


def allowed_sql_tables(ctx: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    data = live_schema(ctx)
    result: Dict[str, Dict[str, Any]] = {}
    for table, meta in ALLOWED_TABLES.items():
        if table == "DelforGM":
            continue
        entry = (data.get("tables") or {}).get(table) or {}
        cols = []
        for col in entry.get("columns") or []:
            name = str(col.get("name") or col.get("column") or "")
            if name:
                cols.append(name)
        if not cols:
            cols = columns(ctx, table)
        result[table] = {"database": entry.get("database") or meta["database"], "schema": entry.get("schema") or meta["schema"], "columns": set(cols)}
    return result


def normalize_sql_for_compare(sql: str) -> str:
    compact = re.sub(r"\s+", " ", str(sql or "")).strip()
    compact = re.sub(r"\[([^\]]+)\]", lambda m: m.group(1), compact)
    return compact.lower()


def sql_is_select_only(sql: str) -> bool:
    compact = str(sql or "").strip()
    upper = compact.upper()
    return bool(compact) and (upper.startswith("SELECT") or upper.startswith("WITH"))


def extract_sql_tables(sql: str) -> List[str]:
    found = []
    pattern = re.compile(r"\b(?:FROM|JOIN)\s+((?:\[[^\]]+\]|[A-Za-z0-9_]+)(?:\s*\.\s*(?:\[[^\]]+\]|[A-Za-z0-9_]+)){0,2})", re.I)
    for match in pattern.finditer(str(sql or "")):
        parts = [p.strip().strip("[]") for p in re.split(r"\s*\.\s*", match.group(1)) if p.strip()]
        if parts:
            found.append(parts[-1])
    return found


def extract_bracket_identifiers(sql: str) -> List[str]:
    without_literals = re.sub(r"'(?:[^']|'')*'", "''", str(sql or ""))
    return [m.group(1) for m in re.finditer(r"\[([^\]]+)\]", without_literals)]


def top_limit(sql: str) -> Optional[int]:
    match = re.search(r"\bTOP\s*\(?\s*(\d+)\s*\)?", str(sql or ""), re.I)
    return int(match.group(1)) if match else None


def where_clause(sql: str) -> str:
    normalized = normalize_sql_for_compare(sql)
    match = re.search(r"\bwhere\b\s+(.+)", normalized)
    if not match:
        return ""
    where = match.group(1)
    where = re.split(r"\b(group by|order by|offset|fetch)\b", where, maxsplit=1)[0]
    return re.sub(r"\s+", " ", where).strip()


def reject_sql(reason: str) -> None:
    raise ValueError(f"SQL Big Pickle refusé: {reason}")


def canonical_table_name(name: str) -> str:
    raw = str(name or "").strip().strip("[]")
    raw = raw.split(".")[-1].strip().strip("[]")
    aliases = {
        "palette": "Palettes",
        "palettes": "Palettes",
        "label": "Label",
        "labels": "Label",
        "asn_history": "ASN_History",
        "asn": "ASN_History",
        "historique_transfer": "historique_trensfert",
        "historique_transfert": "historique_trensfert",
        "historique_trensfert": "historique_trensfert",
        "roles": "Roles",
        "role": "Roles",
    }
    if raw.lower().startswith(("palett", "pallet", "palet", "pallt")):
        return "Palettes"
    return aliases.get(raw.lower(), raw)


def canonicalize_sql_tables(sql: Optional[str]) -> Optional[str]:
    if sql is None:
        return None
    result = str(sql)
    replacements = {
        "CWMS_MP.dbo.Palette": "CWMS_MP.dbo.Palettes",
        "[CWMS_MP].[dbo].[Palette]": "[CWMS_MP].[dbo].[Palettes]",
        "dbo.Palette": "dbo.Palettes",
        "[dbo].[Palette]": "[dbo].[Palettes]",
        "CWMS_MP.dbo.Labels": "CWMS_MP.dbo.Label",
        "[CWMS_MP].[dbo].[Labels]": "[CWMS_MP].[dbo].[Label]",
        "dbo.Labels": "dbo.Label",
        "[dbo].[Labels]": "[dbo].[Label]",
    }
    for old, new in replacements.items():
        result = result.replace(old, new)
    result = re.sub(r"(?i)(\b(?:FROM|JOIN)\s+(?:\[?CWMS_MP\]?\.\[?dbo\]?\.|\[?dbo\]?\.)\[?)Palett\w*(\]?)", r"\1Palettes\2", result)
    result = re.sub(r"(?i)(\b(?:FROM|JOIN)\s+\[?)Palett\w*(\]?)", r"\1Palettes\2", result)
    return result


def expand_select_star(sql: Optional[str], table: str, allowed: Dict[str, Dict[str, Any]]) -> Optional[str]:
    if sql is None or table not in allowed:
        return sql
    cols = [c for c in columns_for_sql_projection(table, allowed) if c != "XmlContent"]
    if not cols:
        return sql
    projection = ", ".join(f"[{c}]" for c in cols)
    result = str(sql)
    result = re.sub(r"(?i)^\s*SELECT\s+\*\s+FROM\b", f"SELECT {projection} FROM", result)
    result = re.sub(r"(?i)^\s*SELECT\s+DISTINCT\s+\*\s+FROM\b", f"SELECT DISTINCT {projection} FROM", result)
    result = re.sub(r"(?i)^\s*SELECT\s+TOP\s*\((\d+)\)\s+\*\s+FROM\b", lambda m: f"SELECT TOP ({m.group(1)}) {projection} FROM", result)
    result = re.sub(r"(?i)^\s*SELECT\s+TOP\s+(\d+)\s+\*\s+FROM\b", lambda m: f"SELECT TOP ({m.group(1)}) {projection} FROM", result)
    return result


def columns_for_sql_projection(table: str, allowed: Dict[str, Dict[str, Any]]) -> List[str]:
    preferred = {
        "Palettes": ["Id", "NumeroPalette", "NumeroLot", "NumeroCommande", "Article", "DescriptionArticle", "CartonsScannes", "TotalCartons", "PoidsTotal", "QuantiteTotale", "LigneCommande", "Status1", "Status2", "Status3", "Statut", "DateCreation", "DateModification", "DateScan", "TypePalette", "CodeCostumer", "LigneArticle"],
        "Label": ["IdEdi", "PartNumber", "Quantity", "PartDescription", "LicensePlateValue", "StorageLocation", "StorageBin", "CreatedDate", "ModifiedDate"],
        "ASN_History": ["Id", "FileName", "DocumentNumber", "Status", "UserName", "CreatedAt", "FileSize", "XmlContent"],
        "historique_trensfert": ["id", "cwar", "item", "locaFrom", "locaTo", "qtyToMove", "date_transfert"],
    }.get(table, [])
    actual = set(allowed.get(table, {}).get("columns") or [])
    selected = [c for c in preferred if c in actual]
    return selected or sorted(actual)[:25]


def validate_one_sql(ctx: Dict[str, Any], sql: str, ai_json: Dict[str, Any], allowed: Dict[str, Dict[str, Any]]) -> None:
    if not isinstance(sql, str) or not sql.strip():
        reject_sql("SQL vide")
    compact = sql.strip()
    if not sql_is_select_only(compact):
        reject_sql("instruction non SELECT")
    if COMMENT_SQL_RE.search(compact):
        reject_sql("commentaire SQL")
    if ";" in compact.rstrip(";") or compact.count(";") > 0:
        reject_sql("plusieurs instructions ou point-virgule")
    if FORBIDDEN_SQL_RE.search(compact):
        reject_sql("mot-clé interdit")
    for table in extract_sql_tables(compact):
        if table not in allowed:
            reject_sql(f"table non autorisée {table}")
    declared_table = str(ai_json.get("table") or "")
    allowed_names = {declared_table, str(ai_json.get("database") or ""), "dbo", "COUNT", "total"}
    if declared_table in allowed:
        allowed_names.update(allowed[declared_table]["columns"])
    for ident in extract_bracket_identifiers(compact):
        if ident not in allowed_names and ident not in allowed:
            reject_sql(f"identifiant absent du schéma {ident}")
    max_page = int(ctx.get("MAX_PAGE_SIZE") or MAX_PAGE_SIZE)
    top = top_limit(compact)
    if top is not None and top > max_page:
        reject_sql("TOP supérieur à la limite autorisée")
    if re.search(r"\bselect\s+(?:distinct\s+)?\*\b", compact, re.I) and ai_json.get("selected_fields"):
        reject_sql("SELECT * avec champs demandés")
    user_values = bool(ai_json.get("filters_summary"))
    if user_values and "?" not in compact:
        reject_sql("valeurs utilisateur sans paramètres")
    if re.search(r"'(?:[^']|'')+'", compact) and "?" not in compact:
        reject_sql("littéral SQL non paramétré")


def validate_ai_sql_response(ctx: Dict[str, Any], response: Any) -> Dict[str, Any]:
    if isinstance(response, str):
        ai_json = strict_json_object(response)
    elif isinstance(response, dict):
        ai_json = response
    else:
        raise ValueError("Big Pickle response is not valid JSON")
    missing = [key for key in AI_SQL_KEYS if key not in ai_json]
    if missing:
        raise ValueError("Big Pickle JSON incomplet: " + ", ".join(missing))
    if bool(ai_json.get("needs_clarification")):
        question = ai_json.get("clarification_question")
        if not question:
            raise ValueError("Clarification sans question précise")
        return ai_json
    allowed = allowed_sql_tables(ctx)
    ai_json["table"] = canonical_table_name(str(ai_json.get("table") or ""))
    ai_json["count_sql"] = canonicalize_sql_tables(ai_json.get("count_sql"))
    ai_json["data_sql"] = canonicalize_sql_tables(ai_json.get("data_sql"))
    table = str(ai_json.get("table") or "")
    if table not in allowed or table == "DelforGM":
        raise ValueError("Table non autorisée")
    database = str(ai_json.get("database") or allowed[table]["database"])
    if database != allowed[table]["database"]:
        raise ValueError("Base non autorisée")
    answer_type = str(ai_json.get("answer_type") or "").lower()
    if answer_type not in {"list", "single", "count", "sum", "avg", "min", "max", "distinct", "grouped"}:
        raise ValueError("answer_type invalide")
    params = ai_json.get("params")
    if not isinstance(params, list):
        raise ValueError("params doit être une liste")
    selected = ai_json.get("selected_fields")
    if not isinstance(selected, list):
        raise ValueError("selected_fields doit être une liste")
    if any(str(item).strip() == "*" for item in selected):
        selected = columns_for_sql_projection(table, allowed)
    ai_json["selected_fields"] = [str(item) for item in selected]
    filters_summary = ai_json.get("filters_summary")
    if not isinstance(filters_summary, list):
        raise ValueError("filters_summary doit être une liste d'objets")
    normalized_filters = []
    for item in filters_summary:
        if isinstance(item, dict):
            normalized_filters.append(item)
        elif isinstance(item, str):
            normalized_filters.append({"summary": item})
        else:
            raise ValueError("filters_summary doit être une liste d'objets")
    ai_json["filters_summary"] = normalized_filters
    for field in selected:
        if str(field) not in allowed[table]["columns"] and not (table == "ASN_History" and str(field) in ASN_VIRTUAL_COLUMNS):
            raise ValueError(f"Colonne demandée absente du schéma: {field}")
    limit = int(ai_json.get("limit") or DEFAULT_PAGE_SIZE)
    if limit < 1 or limit > int(ctx.get("MAX_PAGE_SIZE") or MAX_PAGE_SIZE):
        raise ValueError("limit invalide")
    ai_json["data_sql"] = expand_select_star(ai_json.get("data_sql"), table, allowed)
    count_sql = ai_json.get("count_sql")
    data_sql = ai_json.get("data_sql")
    validate_one_sql(ctx, count_sql, ai_json, allowed)
    if str(count_sql).count("?") != len(params):
        raise ValueError("count_sql et params ont un nombre de paramètres différent")
    if data_sql is not None:
        validate_one_sql(ctx, data_sql, ai_json, allowed)
        if str(data_sql).count("?") != len(params):
            raise ValueError("data_sql et params ont un nombre de paramètres différent")
    if answer_type in {"list", "single", "distinct", "grouped"}:
        if not data_sql:
            raise ValueError("data_sql obligatoire pour une liste")
        if where_clause(str(count_sql)) != where_clause(str(data_sql)):
            raise ValueError("count_sql et data_sql ont des WHERE différents")
    return ai_json


def format_dynamic_rows(ctx: Dict[str, Any], selected_fields: List[str], rows: List[Dict[str, Any]], start_index: int = 1) -> str:
    fields = [str(f) for f in selected_fields or []]
    if not fields and rows:
        fields = list(rows[0].keys())
    lines = []
    for index, row in enumerate(rows or [], start_index):
        lines.append(f"{index}.")
        for field in fields:
            if field in row:
                lines.append(f"- {field} : {ctx['format_database_value'](row.get(field))}")
        lines.append("")
    return "\n".join(lines).strip()


def noun_for_table(table: str) -> str:
    return {"Palettes": "palettes", "Label": "étiquettes", "ASN_History": "ASN", "historique_trensfert": "transferts", "historique_trensfert_archive_20260324_125244": "transferts archivés", "Roles": "rôles"}.get(table, "résultats")


def aggregation_value(rows: List[Dict[str, Any]]) -> Any:
    return next(iter(rows[0].values())) if rows else None


def exact_palette_number(plan: Dict[str, Any]) -> Optional[str]:
    if plan.get("table") != "Palettes" or plan.get("action") not in {"list", "single"}:
        return None
    for item in plan.get("filters") or []:
        if (item.get("left") or {}).get("column") == "NumeroPalette" and item.get("operator") == "=":
            value = (item.get("right") or {}).get("value")
            return str(value) if value is not None else None
    return None


def format_grouped_palette_lookup(ctx: Dict[str, Any], rows: List[Dict[str, Any]], total: int, offset: int = 0) -> str:
    if not rows:
        return "J’ai trouvé 0 résultat avec les filtres demandés."
    grouped: Dict[str, Dict[str, Any]] = {}
    compare_cols = ["NumeroCommande", "Article", "DescriptionArticle", "CodeCostumer", "TypePalette", "Status1", "Status2", "Status3", "Statut", "DateCreation", "DateModification", "DateScan"]
    for row in rows:
        palette = str(row.get("NumeroPalette") or "").strip()
        key = palette + "|" + "|".join(str(row.get(c) or "") for c in compare_cols)
        item = grouped.setdefault(key, {"row": row, "lots": []})
        lot = row.get("NumeroLot")
        if lot not in item["lots"]:
            item["lots"].append(lot)
    groups = list(grouped.values())
    if len(groups) == 1:
        row = groups[0]["row"]
        lots = groups[0]["lots"]
        lines = ["J’ai trouvé une palette.", f"Cette palette est répartie sur {total} lots."]
        lines.append(f"Voici les {min(5, len(lots))} premiers lots.")
        lines += ["", f"Palette : {ctx['format_database_value'](row.get('NumeroPalette'))}", f"Commande : {ctx['format_database_value'](row.get('NumeroCommande'))}", f"Article : {ctx['format_database_value'](row.get('Article'))}", f"Description : {ctx['format_database_value'](row.get('DescriptionArticle'))}", f"Client : {ctx['format_database_value'](row.get('CodeCostumer'))}", f"Statut : {ctx['format_database_value'](row.get('Statut'))}", f"Nombre de lots : {total}", "", "Lots :"]
        lines += [str(ctx['format_database_value'](lot)) for lot in lots[:5]]
        return "\n".join(lines).strip()
    palette_lots: Dict[str, List[Any]] = {}
    compare_cols_multi = ["NumeroCommande", "Article", "DescriptionArticle", "CodeCostumer", "TypePalette", "Status1", "Status2", "Status3", "Statut", "DateCreation", "DateModification", "DateScan"]
    palette_groups: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        palette = str(row.get("NumeroPalette") or "").strip()
        key = palette + "|" + "|".join(str(row.get(c) or "") for c in compare_cols_multi)
        item = palette_groups.setdefault(key, {"palette": palette, "lots": []})
        lot = row.get("NumeroLot")
        if lot not in item["lots"]:
            item["lots"].append(lot)
        palette_lots.setdefault(palette, [])
        if lot not in palette_lots[palette]:
            palette_lots[palette].append(lot)
    distinct_palette_names = list(dict.fromkeys(str(row.get("NumeroPalette") or "").strip() for row in rows))
    lines = [f"J'ai trouvé {len(distinct_palette_names)} palettes."]
    for palette in distinct_palette_names:
        count = len(palette_lots.get(palette, []))
        lines.append(f"La palette {palette} possède {count} lots.")
    return "\n".join(lines).strip()


def normalize_ai_query_plan(ctx: Dict[str, Any], raw: Dict[str, Any], message: str) -> Dict[str, Any]:
    missing = [key for key in AI_PLAN_KEYS if key not in raw]
    if missing:
        raise ValueError("QueryPlan JSON incomplet: " + ", ".join(missing))
    if bool(raw.get("needs_clarification")):
        return dict(raw)
    table = canonical_table_name(str(raw.get("table") or ""))
    if table not in ALLOWED_TABLES:
        fallback = table_from_text(ctx, message)
        table = fallback or table
    if table not in ALLOWED_TABLES or table == "DelforGM":
        raise ValueError(f"Table non autorisée ou inconnue: {table}")
    meta = ALLOWED_TABLES[table]
    action = str(raw.get("action") or "list").lower()
    if action not in {"list", "single", "count", "count_distinct", "sum", "avg", "min", "max", "distinct", "grouped"}:
        action = "list"
    limit = max(1, min(int(raw.get("limit") or DEFAULT_PAGE_SIZE), int(ctx.get("MAX_PAGE_SIZE") or MAX_PAGE_SIZE)))
    plan = plan_base(ctx, language=str(raw.get("language") or ctx["detect_language"](message)), action=action, database=meta["database"], table=table, entity=raw.get("entity") or meta["entity"], confidence=float(raw.get("confidence") or 0.0), limit=limit, page_size=limit)
    if action == "single":
        plan["cardinality"] = "single"
        plan["pagination"] = False
    select = []
    for col in raw.get("select") or []:
        col = resolve_plan_column(ctx, table, str(col))
        if col and col not in select:
            select.append(col)
    plan["select"] = select
    for item in raw.get("filters") or []:
        if not isinstance(item, dict):
            continue
        col = resolve_plan_column(ctx, table, str(item.get("column") or ""))
        if not col:
            continue
        op = str(item.get("operator") or "=").strip()
        if table == "Palettes" and col == "LigneCommande" and op in {"starts_with", "contains", "="} and str(item.get("value") or "").upper().startswith("T-"):
            col, op = "Article", "service_after_sale"
        if op == "not_empty":
            op = "is_not_empty"
        right_col = resolve_plan_column(ctx, table, str(item.get("right_column") or "")) if item.get("right_column") else None
        if op == "between":
            add_filter(plan, col, op, [item.get("value"), item.get("second_value")])
        elif op in {"column_lt", "column_gt"}:
            add_filter(plan, col, op, right_col=right_col)
        else:
            add_filter(plan, col, op, item.get("value"))
    for df in raw.get("date_filters") or []:
        if not isinstance(df, dict):
            continue
        col = resolve_plan_column(ctx, table, str(df.get("column") or ""))
        if col and (df.get("start") or df.get("end")):
            start = str(df.get("start") or "").replace("T", " ") or None
            end = str(df.get("end") or "").replace("T", " ") or None
            plan.setdefault("time_filters", []).append({"column": col, "start": start, "end": end, "inclusive_start": True, "inclusive_end": False, "raw_expression": "date_filter"})
    agg_col = resolve_plan_column(ctx, table, str(raw.get("aggregate_column") or "")) if raw.get("aggregate_column") else None
    if action in {"sum", "avg", "min", "max", "count_distinct"}:
        if action != "count_distinct" and not agg_col:
            raise ValueError("aggregate_column requis")
        plan["aggregations"] = [{"function": {"sum": "SUM", "avg": "AVG", "min": "MIN", "max": "MAX", "count_distinct": "COUNT_DISTINCT"}[action], "column": agg_col or (select[0] if select else "*"), "alias": f"{action}_{agg_col or (select[0] if select else 'all')}"}]
    if action == "count":
        plan["aggregations"] = [{"function": "COUNT", "column": "*", "alias": "count"}]
    if action == "distinct":
        plan["distinct"] = True
    plan["group_by"] = [c for c in (resolve_plan_column(ctx, table, str(x)) for x in raw.get("group_by") or []) if c]
    plan["order_by"] = []
    for item in raw.get("order_by") or []:
        if not isinstance(item, dict):
            continue
        col = resolve_plan_column(ctx, table, str(item.get("column") or ""))
        if col:
            plan["order_by"].append({"column": col, "direction": "DESC" if str(item.get("direction") or "ASC").upper() == "DESC" else "ASC"})
    if not plan["order_by"] and ("derni" in norm(ctx, message) or "آخر" in message or "e5er" in norm(ctx, message)):
        dcol = date_col(table, message, ctx)
        if dcol:
            plan["order_by"] = [{"column": dcol, "direction": "DESC"}]
    return validate_plan(ctx, plan)


def resolve_plan_column(ctx: Dict[str, Any], table: str, requested: str) -> Optional[str]:
    if not requested or requested == "None":
        return None
    if table == "ASN_History" and requested in ASN_VIRTUAL_COLUMNS:
        return requested
    wanted = norm(ctx, requested)
    aliases = {"quantityvalue": "QuantityValue", "averagequantityvalue": "QuantityValue", "storagelocation": "StorageLocation", "carriername": "CarrierName", "customername": "CustomerName", "deliveredquantity": "DeliveredQuantity"}
    if wanted.replace(" ", "") in aliases and aliases[wanted.replace(" ", "")] in columns(ctx, table):
        return aliases[wanted.replace(" ", "")]
    for col in columns(ctx, table):
        if wanted == norm(ctx, col) or wanted.replace(" ", "") == norm(ctx, col).replace(" ", ""):
            return col
    return None


def semantic_critic(ctx: Dict[str, Any], message: str, plan: Dict[str, Any]) -> Dict[str, Any]:
    review = critic(ctx, message, plan)
    low = norm(ctx, message)
    missing = list(review.get("missing_atoms") or [])
    incorrect = []
    if re.search(r"\b(moyenne|avg)\b", low) and plan.get("action") != "avg":
        missing.append("aggregation:avg")
    if re.search(r"\b(somme|quantite totale|quantité totale)\b", low) and plan.get("action") != "sum":
        missing.append("aggregation:sum")
    nums = re.findall(r"\b\d+(?:[.,]\d+)?\b", normalize_identifier_spacing(message))
    represented = json.dumps(plan, ensure_ascii=False)
    for num in nums:
        if num not in represented and num.replace(",", ".") not in represented:
            missing.append(f"value:{num}")
    valid = not missing and not incorrect
    return {"valid": valid, "missing_atoms": list(dict.fromkeys(missing)), "incorrect_atoms": incorrect, "repair_instructions": [f"Corriger {x}" for x in list(dict.fromkeys(missing + incorrect))]}


def merge_previous_context_plan(ctx: Dict[str, Any], chat_id: str, message: str, plan: Dict[str, Any]) -> Dict[str, Any]:
    if not CONTEXT_REFERENCES_RE.search(message or ""):
        return plan
    last = ctx.get("get_last_context", lambda _c: {})(chat_id)
    previous = last.get("canonical_plan") or last.get("last_ai_json") if isinstance(last, dict) else None
    if not isinstance(previous, dict) or previous.get("table") != plan.get("table"):
        return plan
    existing = {(f.get("left") or {}).get("column") for f in plan.get("filters") or []}
    for item in previous.get("filters") or []:
        col = (item.get("left") or {}).get("column")
        if col and col not in existing:
            plan.setdefault("filters", []).insert(0, item)
            existing.add(col)
    if not plan.get("time_filters") and previous.get("time_filters"):
        plan["time_filters"] = list(previous.get("time_filters") or [])
    return plan


def run_big_pickle_query_plan(ctx: Dict[str, Any], message: str, chat_id: str, role: str) -> Optional[Dict[str, Any]]:
    raw = call_big_pickle(ctx, message, chat_id, role, level=1)
    if not raw:
        return None
    ctx["logger"].info("[BIG_PICKLE_QUERY_PLAN] %s", ctx["json_safe_value"](raw))
    plan = normalize_ai_query_plan(ctx, raw, message)
    plan = merge_previous_context_plan(ctx, chat_id, message, plan) if not plan.get("needs_clarification") else plan
    if plan.get("needs_clarification"):
        repair = ["Ne clarifie pas si la valeur est écrite dans le message. Les lettres comme X sont des valeurs littérales possibles."]
        repaired_raw = call_big_pickle(ctx, message, chat_id, role, level=2, repair_instructions=repair, repaired_table=table_from_text(ctx, message))
        if repaired_raw:
            plan = normalize_ai_query_plan(ctx, repaired_raw, message)
            plan = merge_previous_context_plan(ctx, chat_id, message, plan) if not plan.get("needs_clarification") else plan
            if plan.get("needs_clarification"):
                return {"ok": True, "route": "clarification", "rows": [], "reply": str(plan.get("clarification_question") or "Pouvez-vous préciser ?"), "big_pickle_raw": raw, "repaired_raw": repaired_raw, "big_pickle_trace": ctx.get("_big_pickle_trace")}
    review = semantic_critic(ctx, message, plan)
    repaired_raw = None
    if not review.get("valid"):
        repaired_raw = call_big_pickle(ctx, message, chat_id, role, level=2, repair_instructions=review.get("repair_instructions") or [], repaired_table=plan.get("table"))
        if repaired_raw:
            plan = normalize_ai_query_plan(ctx, repaired_raw, message)
            plan = merge_previous_context_plan(ctx, chat_id, message, plan)
            review = semantic_critic(ctx, message, plan)
    if not review.get("valid"):
        return {"ok": True, "route": "big_pickle_error", "rows": [], "reply": "Le moteur IA est temporairement indisponible. Aucun SQL n’a été exécuté. Veuillez réessayer.", "critic_result": review, "big_pickle_raw": raw, "repaired_raw": repaired_raw, "big_pickle_trace": ctx.get("_big_pickle_trace")}
    result = execute(ctx, plan)
    if isinstance(result.get("context"), dict):
        result["context"]["last_original_message"] = message
        result["context"]["last_ai_json"] = ctx["json_safe_value"](plan)
        result["context"]["pending_clarification"] = None
    result["big_pickle_raw"] = ctx["json_safe_value"](raw)
    result["query_plan"] = ctx["json_safe_value"](plan)
    result["critic_result"] = review
    result["repaired_plan"] = ctx["json_safe_value"](repaired_raw) if repaired_raw else None
    result["big_pickle_trace"] = ctx.get("_big_pickle_trace")
    result["fallback_used"] = False
    result["mock_used"] = False
    return result


def execute_ai_json(ctx: Dict[str, Any], ai_json: Dict[str, Any], original_message: str, offset: int = 0) -> Dict[str, Any]:
    ai_json = validate_ai_sql_response(ctx, ai_json)
    if ai_json.get("needs_clarification"):
        return {"ok": True, "route": "clarification", "rows": [], "reply": str(ai_json.get("clarification_question") or "Pouvez-vous préciser ?"), "ai_json": ctx["json_safe_value"](ai_json)}
    params = tuple(ai_json.get("params") or [])
    answer_type = str(ai_json.get("answer_type") or "list").lower()
    table = str(ai_json.get("table") or "")
    count_rows = ctx["sql_query_raw"](str(ai_json.get("count_sql")), params, max_rows=1)
    if answer_type in {"count", "sum", "avg", "min", "max"}:
        value = aggregation_value(count_rows)
        label = {"count": "Nombre", "sum": "Somme", "avg": "Moyenne", "min": "Minimum", "max": "Maximum"}.get(answer_type, "Résultat")
        reply = f"{label} : {ctx['format_database_value'](value)}"
        rows = count_rows
        total = int(value or 0) if answer_type == "count" else 1
    else:
        total = int(aggregation_value(count_rows) or 0)
        page_size = max(1, min(int(ai_json.get("limit") or DEFAULT_PAGE_SIZE), int(ctx.get("MAX_PAGE_SIZE") or MAX_PAGE_SIZE)))
        rows = ctx["sql_query_raw"](str(ai_json.get("data_sql")), params, max_rows=page_size)
        if table == "ASN_History":
            rows = ctx["enrich_asn_rows"](rows)
        start, end = offset + 1, offset + len(rows)
        if total == 0:
            reply = "J’ai trouvé 0 résultat avec les filtres demandés."
        else:
            header = f"J’ai trouvé {total} {noun_for_table(table)}.\nVoici les {start} à {end}."
            body = format_dynamic_rows(ctx, list(ai_json.get("selected_fields") or []), rows, start_index=start)
            reply = f"{header}\n\n{body}" if body else header
    legacy_filter_summary = []
    for item in list(ai_json.get("filters_summary") or []):
        if not isinstance(item, dict):
            continue
        normalized_item = dict(item)
        if "column" not in normalized_item and "field" in normalized_item:
            normalized_item["column"] = normalized_item.get("field")
        legacy_filter_summary.append(normalized_item)
    normalized_plan = {
        "route": "generic_schema_query",
        "table": table,
        "select": list(ai_json.get("selected_fields") or []),
        "filters": legacy_filter_summary,
        "page_size": int(ai_json.get("limit") or DEFAULT_PAGE_SIZE),
        "entity": ALLOWED_TABLES.get(table, {}).get("entity"),
    }
    context = {
        "last_sql_kind": "big_pickle_sql",
        "last_original_message": original_message,
        "last_ai_json": ctx["json_safe_value"](ai_json),
        "pending_clarification": None,
        "table": table,
        "total_count": total,
        "offset": offset,
        "next_offset": offset + len(rows),
        "page_size": int(ai_json.get("limit") or DEFAULT_PAGE_SIZE),
    }
    return {
        "ok": True,
        "route": "generic_schema_query",
        "table": table,
        "rows": rows,
        "reply": reply,
        "ai_json": ctx["json_safe_value"](ai_json),
        "big_pickle_json": ctx["json_safe_value"](ai_json),
        "plan": normalized_plan,
        "generic_plan": normalized_plan,
        "normalized_plan": normalized_plan,
        "count_sql": ai_json.get("count_sql"),
        "page_sql": ai_json.get("data_sql"),
        "data_sql": ai_json.get("data_sql"),
        "sql": ai_json.get("data_sql") or ai_json.get("count_sql"),
        "sql_params": ctx["json_safe_value"](params),
        "count_params": ctx["json_safe_value"](params),
        "total_count": total,
        "context": context,
    }


def legacy_filters(plan: Dict[str, Any]) -> List[Dict[str, Any]]:
    items = []
    op_map = {"=": "equals", "!=": "not_equals", ">": "greater_than", ">=": "greater_or_equal", "<": "less_than", "<=": "less_or_equal", "starts_with": "starts_with", "contains": "contains", "is_empty": "is_empty", "between": "between", "column_lt": "less_than_column"}
    for item in plan.get("filters") or []:
        left = item.get("left") or {}
        right = item.get("right") or {}
        if item.get("operator") == "service_after_sale":
            items.append({"column": "LigneCommande", "operator": "starts_with", "value": "T-"})
            continue
        legacy = {"column": left.get("column"), "operator": op_map.get(str(item.get("operator")), item.get("operator"))}
        if right.get("type") == "column":
            legacy["other_column"] = right.get("column")
        else:
            legacy["value"] = right.get("value")
        items.append(legacy)
    for tf in plan.get("time_filters") or []:
        if tf.get("exact"):
            items.append({"column": tf.get("column"), "operator": "datetime_exact", "value": tf.get("start")})
        elif tf.get("start") and tf.get("end"):
            items.append({"column": tf.get("column"), "operator": "datetime_range", "value": [tf.get("start"), tf.get("end")]})
    return items


def format_response(ctx: Dict[str, Any], plan: Dict[str, Any], rows: List[Dict[str, Any]], total: int, visible_select: List[str], offset: int = 0) -> str:
    table = plan["table"]
    action = plan.get("action")
    if action == "count":
        noun = {"Palettes": "palettes", "Label": "étiquettes", "ASN_History": "ASN", "historique_trensfert": "transferts"}.get(table, "résultats")
        value = ctx['format_database_value'](rows[0].get('count') if rows else total)
        return f"Nombre de {noun} : {value}\ncount : {value}"
    if action in {"sum", "avg", "min", "max", "count_distinct"}:
        value = next(iter(rows[0].values())) if rows else None
        rendered = ctx['format_database_value'](value)
        agg_col = ((plan.get("aggregations") or [{}])[0].get("column") or "")
        label = {"sum": "Quantité totale", "avg": f"Moyenne {agg_col}", "min": f"Minimum {agg_col}", "max": f"Maximum {agg_col}", "count_distinct": f"Nombre distinct {agg_col}"}.get(action, "Résultat")
        alias = (plan.get("aggregations") or [{}])[0].get("alias")
        suffix = f"\n{alias} : {rendered}" if alias else ""
        return f"J’ai trouvé {total} enregistrements correspondant aux filtres.\n{label} : {rendered}{suffix}"
    if total == 0:
        suffix_zero = "\nهاو المعطيات" if plan.get("language") == "derja" else ""
        if plan.get("time_filters"):
            first = (plan.get("time_filters") or [{}])[0]
            suffix_zero += f"\nDate utilisée : {first.get('start') or first.get('raw_expression')}"
        return f"J’ai trouvé 0 résultat avec les filtres demandés.{suffix_zero}"
    if exact_palette_number(plan):
        return format_grouped_palette_lookup(ctx, rows, total, offset=offset)
    if action == "distinct" and table == "Palettes" and plan.get("select") == ["NumeroCommande"]:
        nouns = {"Palettes": "commandes distinctes"}
    elif action == "grouped_list":
        nouns = {"Palettes": "commandes distinctes"}
    else:
        nouns = {"Palettes": "palettes", "Label": "étiquettes", "ASN_History": "ASN", "historique_trensfert": "transferts", "Roles": "rôles"}
    start, end = offset + 1, offset + len(rows)
    header_total = len(rows) if plan.get("cardinality") == "single" else total
    header = f"J’ai trouvé {total} {nouns.get(table, 'résultats')}." if plan.get("cardinality") != "single" else f"J’ai trouvé {header_total} résultat."
    if plan.get("cardinality") != "single":
        header += f"\nVoici les {start} à {end}."
    if visible_select and set(visible_select) != set(default_select(ctx, table)):
        if table in {"Palettes", "Label", "ASN_History", "historique_trensfert"}:
            body = ctx["render_selected_rows"](table, [{k: v for k, v in r.items() if k in visible_select} for r in rows], visible_select, start_index=start)
        else:
            lines = []
            for idx, row in enumerate(rows, start):
                lines.append(f"{idx}.")
                for col in visible_select:
                    lines.append(f"- {col} : {ctx['format_database_value'](row.get(col))}")
                lines.append("")
            lines.append(f"Source : {table_sql(table)}")
            body = "\n".join(lines).strip()
    else:
        body = ctx["format_rows"](table, rows, start_index=start, detail_level="summary")
    extra_lines = ["هاو المعطيات"] if plan.get("language") == "derja" else []
    if plan.get("time_filters"):
        first = (plan.get("time_filters") or [{}])[0]
        extra_lines.append(f"Date utilisée : {first.get('start') or first.get('raw_expression')}")
    if table == "ASN_History" and any((item.get("left") or {}).get("column") == "FileName" for item in plan.get("filters") or []):
        extra_lines.append("Analyse XML ASN")
    extra = ("\n" + "\n".join(extra_lines)) if extra_lines else ""
    return f"{header}{extra}\n\n{body}"


def execute(ctx: Dict[str, Any], plan: Dict[str, Any], offset: int = 0) -> Dict[str, Any]:
    plan = validate_plan(ctx, plan)
    compiled = compile_sql(ctx, plan, offset=offset)
    if plan.get("action") == "count":
        rows = ctx["sql_query_raw"](compiled["page_sql"], tuple(compiled["page_params"]), max_rows=1)
        total = int(next(iter(rows[0].values())) if rows else 0)
    elif plan.get("action") in {"sum", "avg", "min", "max", "count_distinct"}:
        total = int(ctx["sql_scalar"](compiled["count_sql"], tuple(compiled["count_params"])) or 0)
        rows = ctx["sql_query_raw"](compiled["page_sql"], tuple(compiled["page_params"]), max_rows=1)
    else:
        total = int(ctx["sql_scalar"](compiled["count_sql"], tuple(compiled["count_params"])) or 0)
        rows = ctx["sql_query_raw"](compiled["page_sql"], tuple(compiled["page_params"]), max_rows=compiled["page_size"])
    if plan.get("table") == "ASN_History":
        rows = ctx["enrich_asn_rows"](rows)
    row_validation = validate_rows(plan, rows)
    if not row_validation["valid"]:
        return {"ok": True, "route": "generic_schema_query", "table": plan.get("table"), "rows": [], "reply": "La vérification des résultats a échoué. Aucune donnée n’a été envoyée.", "canonical_plan": plan, "row_contract_validation": row_validation, "count_sql": compiled["count_sql"], "page_sql": compiled["page_sql"], "sql_params": compiled["page_params"], "total_count": total}
    reply = format_response(ctx, plan, rows, total, compiled["visible_select"], offset=offset)
    normalized = ctx["normalized_query_plan"]("generic_schema_query", None, plan.get("database"), plan.get("table"), compiled["visible_select"], plan.get("filters"), [], [], plan.get("distinct"), plan.get("order_by"), compiled["page_size"], plan.get("language"), plan.get("entity"), plan.get("confidence"), False, None, None, None, plan.get("cardinality"), plan.get("limit"), plan.get("pagination")) if False else None
    context = {"last_sql_kind": "universal_semantic", "canonical_plan": ctx["json_safe_value"](plan), "table": plan.get("table"), "total_count": total, "offset": offset, "next_offset": offset + len(rows), "page_size": compiled["page_size"]}
    legacy = legacy_filters(plan)
    normalized_plan = {"route": "generic_schema_query", "table": plan.get("table"), "select": compiled["visible_select"], "filters": legacy, "aggregations": plan.get("aggregations") or [], "distinct": plan.get("distinct"), "order_by": plan.get("order_by"), "page_size": compiled["page_size"], "entity": plan.get("entity")}
    return {"ok": True, "route": "generic_schema_query", "table": plan.get("table"), "select": compiled["visible_select"], "filters": legacy, "rows": rows, "reply": reply, "canonical_plan": ctx["json_safe_value"](plan), "normalized_plan": normalized_plan, "generic_plan": normalized_plan, "plan": normalized_plan, "count_sql": compiled["count_sql"], "page_sql": compiled["page_sql"], "sql": compiled["page_sql"], "sql_params": ctx["json_safe_value"](compiled["page_params"]), "count_params": ctx["json_safe_value"](compiled["count_params"]), "total_count": total, "row_contract_validation": row_validation, "context": context}


def run(ctx: Dict[str, Any], message: str, chat_id: str = "", role: str = "Admin") -> Optional[Dict[str, Any]]:
    try:
        result = run_big_pickle_query_plan(ctx, message, chat_id, role)
        if result:
            return result
    except BigPickleAuthError as exc:
        ctx["logger"].warning("Big Pickle SQL engine auth failed: %s", exc)
        return {"ok": True, "route": "big_pickle_error", "rows": [], "reply": "Erreur Big Pickle : clé API invalide ou non autorisée. Aucun SQL n’a été exécuté.", "big_pickle_error": str(exc)}
    except BigPickleTemporaryError as exc:
        ctx["logger"].warning("Big Pickle SQL engine temporary failure: %s", exc)
        return {"ok": True, "route": "big_pickle_error", "rows": [], "reply": "Le moteur IA est temporairement indisponible. Aucun SQL n’a été exécuté. Veuillez réessayer.", "big_pickle_error": str(exc)}
    except Exception as exc:
        ctx["logger"].warning("Big Pickle SQL engine rejected or failed: %s", exc)
        if ctx.get("big_pickle_enabled") is not False and is_business_sql_candidate(ctx, message):
            return {"ok": True, "route": "big_pickle_error", "rows": [], "reply": "Le moteur IA est temporairement indisponible. Aucun SQL n’a été exécuté. Veuillez réessayer.", "big_pickle_error": str(exc)}
    plan = planner(ctx, message, chat_id)
    if not plan:
        return None
    review = critic(ctx, message, plan)
    ctx["logger"].info("[AI_RAW_PLAN] %s", ctx["json_safe_value"](plan))
    ctx["logger"].info("[CRITIC_RESULT] %s", ctx["json_safe_value"](review))
    if not review.get("valid"):
        plan["unresolved"] = review.get("missing_atoms") or []
        return {"ok": True, "route": "clarification", "rows": [], "reply": "Je dois préciser : " + ", ".join(plan["unresolved"]), "canonical_plan": plan, "critic_result": review}
    result = execute(ctx, plan)
    result["critic_result"] = review
    result["semantic_coverage"] = 100
    return result
