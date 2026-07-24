import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from cofat_chat_api.agent_versions.v3_local import main_v3_local_agent as agent  # noqa: E402
from cofat_chat_api.services import universal_semantic_engine as engine  # noqa: E402


RUNTIME = agent.BASE_DIR / "runtime"


def n(col: str) -> str:
    return f"[{col}]"


def table(name: str) -> str:
    return agent.table_sql_name(name)


def num(col: str) -> str:
    return engine.numeric_expr(col)


def ai_json(message: str, database: str, table_name: str, answer_type: str, count_sql: str, data_sql: Optional[str], params: List[Any], selected: List[str], filters: List[Dict[str, Any]], limit: int = 5) -> Dict[str, Any]:
    return {
        "understood_request": message,
        "database": database,
        "table": table_name,
        "answer_type": answer_type,
        "count_sql": count_sql,
        "data_sql": data_sql,
        "params": params,
        "selected_fields": selected,
        "filters_summary": filters,
        "limit": limit,
        "needs_clarification": False,
        "clarification_question": None,
    }


def cases() -> List[Dict[str, Any]]:
    pal = table("Palettes")
    lab = table("Label")
    tr = table("historique_trensfert")
    asn = table("ASN_History")
    xml_text = "REPLACE(REPLACE(CAST([XmlContent] AS NVARCHAR(MAX)), 'encoding=\"utf-8\"', ''), 'encoding=\"UTF-8\"', '')"
    xml = f"CAST({xml_text} AS XML)"
    carrier = f"{xml}.value('(//CarrierName/text())[1]', 'nvarchar(4000)')"
    customer = f"{xml}.value('(//CustomerName/text())[1]', 'nvarchar(4000)')"
    delivered = f"CONVERT(decimal(38,10), NULLIF(LTRIM(RTRIM({xml}.value('(//DeliveredQuantity/text())[1]', 'nvarchar(100)'))), ''))"
    return [
        {
            "name": "palette_typo_number",
            "message": "DONNER DES INFORMATION SUR LA NUMERO DE PALLTTE260100001",
            "json": ai_json(
                "DONNER DES INFORMATION SUR LA NUMERO DE PALLTTE260100001", "CWMS_MP", "Palettes", "list",
                f"SELECT COUNT(1) AS total FROM {pal} WHERE LTRIM(RTRIM(CAST([NumeroPalette] AS NVARCHAR(4000)))) = ?",
                f"SELECT TOP (5) [NumeroPalette], [NumeroCommande], [Article], [QuantiteTotale], [Statut], [DateCreation] FROM {pal} WHERE LTRIM(RTRIM(CAST([NumeroPalette] AS NVARCHAR(4000)))) = ? ORDER BY [Id]",
                ["260100001"], ["NumeroPalette", "NumeroCommande", "Article", "QuantiteTotale", "Statut", "DateCreation"], [{"column": "NumeroPalette", "operator": "=", "value": "260100001"}], 5),
        },
        {
            "name": "sav_en_cours_qte_gt_45",
            "message": "Donne les palettes SAV en cours dont QuantiteTotale dépasse 45",
            "json": ai_json(
                "Donne les palettes SAV en cours dont QuantiteTotale dépasse 45", "CWMS_MP", "Palettes", "list",
                f"SELECT COUNT(1) AS total FROM {pal} WHERE CAST([LigneCommande] AS NVARCHAR(4000)) LIKE ? AND LTRIM(RTRIM(CAST([Statut] AS NVARCHAR(4000)))) = ? AND {num('QuantiteTotale')} > ?",
                f"SELECT TOP (5) [NumeroPalette], [LigneCommande], [QuantiteTotale], [Statut], [DateCreation] FROM {pal} WHERE CAST([LigneCommande] AS NVARCHAR(4000)) LIKE ? AND LTRIM(RTRIM(CAST([Statut] AS NVARCHAR(4000)))) = ? AND {num('QuantiteTotale')} > ? ORDER BY [DateCreation] DESC, [Id] DESC",
                ["T-%", "En cours", "45"], ["NumeroPalette", "LigneCommande", "QuantiteTotale", "Statut", "DateCreation"], [{"column": "LigneCommande", "operator": "starts_with", "value": "T-"}, {"column": "Statut", "operator": "=", "value": "En cours"}, {"column": "QuantiteTotale", "operator": ">", "value": "45"}], 5),
        },
        {
            "name": "palette_fields_modified_march",
            "message": "Donne uniquement NumeroPalette et DateModification des palettes modifiées entre le 1er et le 31 mars 2026",
            "json": ai_json(
                "Donne uniquement NumeroPalette et DateModification des palettes modifiées entre le 1er et le 31 mars 2026", "CWMS_MP", "Palettes", "list",
                f"SELECT COUNT(1) AS total FROM {pal} WHERE [DateModification] >= CONVERT(datetime2(7), ?) AND [DateModification] < CONVERT(datetime2(7), ?)",
                f"SELECT TOP (5) [NumeroPalette], [DateModification] FROM {pal} WHERE [DateModification] >= CONVERT(datetime2(7), ?) AND [DateModification] < CONVERT(datetime2(7), ?) ORDER BY [DateModification] DESC, [Id] DESC",
                ["2026-03-01 00:00:00", "2026-04-01 00:00:00"], ["NumeroPalette", "DateModification"], [{"column": "DateModification", "operator": "between_dates", "value": ["2026-03-01", "2026-03-31"]}], 5),
        },
        {
            "name": "derja_avg_label_storage_prefix",
            "message": "9adech moyenne QuantityValue mta3 les labels ili StorageLocation tebda b X",
            "json": ai_json(
                "9adech moyenne QuantityValue mta3 les labels ili StorageLocation tebda b X", "CWMS_MP", "Label", "avg",
                f"SELECT AVG({num('QuantityValue')}) AS total FROM {lab} WHERE CAST([StorageLocation] AS NVARCHAR(4000)) LIKE ?",
                None, ["X%"], ["QuantityValue"], [{"column": "StorageLocation", "operator": "starts_with", "value": "X"}], 5),
        },
        {
            "name": "arabic_last_4_transfers_ng2_june",
            "message": "أعطني آخر 4 تحويلات من المخزن NG2 خلال شهر يونيو 2026",
            "json": ai_json(
                "أعطني آخر 4 تحويلات من المخزن NG2 خلال شهر يونيو 2026", "CWMS_MP", "historique_trensfert", "list",
                f"SELECT COUNT(1) AS total FROM {tr} WHERE LTRIM(RTRIM(CAST([cwar] AS NVARCHAR(4000)))) = ? AND [date_transfert] >= CONVERT(datetime2(7), ?) AND [date_transfert] < CONVERT(datetime2(7), ?)",
                f"SELECT TOP (4) [id], [cwar], [item], [locaFrom], [locaTo], [qtyToMove], [date_transfert] FROM {tr} WHERE LTRIM(RTRIM(CAST([cwar] AS NVARCHAR(4000)))) = ? AND [date_transfert] >= CONVERT(datetime2(7), ?) AND [date_transfert] < CONVERT(datetime2(7), ?) ORDER BY [date_transfert] DESC, [id] DESC",
                ["NG2", "2026-06-01 00:00:00", "2026-07-01 00:00:00"], ["id", "cwar", "item", "locaFrom", "locaTo", "qtyToMove", "date_transfert"], [{"column": "cwar", "operator": "=", "value": "NG2"}, {"column": "date_transfert", "operator": "month", "value": "2026-06"}], 4),
        },
        {
            "name": "asn_distinct_carriers_april",
            "message": "Combien de transporteurs différents ont été utilisés dans les ASN créés en avril 2026 ?",
            "json": ai_json(
                "Combien de transporteurs différents ont été utilisés dans les ASN créés en avril 2026 ?", "EDI_CWH_NOG", "ASN_History", "count",
                f"SELECT COUNT(DISTINCT NULLIF(LTRIM(RTRIM({carrier})), '')) AS total FROM {asn} WHERE [CreatedAt] >= CONVERT(datetime2(7), ?) AND [CreatedAt] < CONVERT(datetime2(7), ?)",
                None, ["2026-04-01 00:00:00", "2026-05-01 00:00:00"], ["CarrierName"], [{"column": "CreatedAt", "operator": "month", "value": "2026-04"}], 5),
        },
        {
            "name": "asn_carrier_transportation_qty_gt_500",
            "message": "Donne les ASN dont CarrierName contient Transportation et DeliveredQuantity dépasse 500",
            "json": ai_json(
                "Donne les ASN dont CarrierName contient Transportation et DeliveredQuantity dépasse 500", "EDI_CWH_NOG", "ASN_History", "list",
                f"SELECT COUNT(1) AS total FROM {asn} WHERE {carrier} LIKE ? AND {delivered} > ?",
                f"SELECT TOP (5) [Id], [FileName], [DocumentNumber], [Status], [UserName], [CreatedAt], [XmlContent] FROM {asn} WHERE {carrier} LIKE ? AND {delivered} > ? ORDER BY [CreatedAt] DESC, [Id] DESC",
                ["%Transportation%", "500"], ["FileName", "DocumentNumber", "CarrierName", "DeliveredQuantity", "CreatedAt"], [{"column": "CarrierName", "operator": "contains", "value": "Transportation"}, {"column": "DeliveredQuantity", "operator": ">", "value": "500"}], 5),
        },
        {
            "name": "asn_customer_context_then_user",
            "message": "Donne les ASN dont CustomerName contient GM Puis : Seulement ceux exportés par CSEDANO",
            "json": ai_json(
                "Donne les ASN dont CustomerName contient GM Puis : Seulement ceux exportés par CSEDANO", "EDI_CWH_NOG", "ASN_History", "list",
                f"SELECT COUNT(1) AS total FROM {asn} WHERE {customer} LIKE ? AND LTRIM(RTRIM(CAST([UserName] AS NVARCHAR(4000)))) = ?",
                f"SELECT TOP (5) [Id], [FileName], [DocumentNumber], [UserName], [CreatedAt], [XmlContent] FROM {asn} WHERE {customer} LIKE ? AND LTRIM(RTRIM(CAST([UserName] AS NVARCHAR(4000)))) = ? ORDER BY [CreatedAt] DESC, [Id] DESC",
                ["%GM%", "CSEDANO"], ["FileName", "DocumentNumber", "CustomerName", "UserName", "CreatedAt"], [{"column": "CustomerName", "operator": "contains", "value": "GM"}, {"column": "UserName", "operator": "=", "value": "CSEDANO"}], 5),
        },
    ]


def run() -> Dict[str, Any]:
    ctx = agent.universal_engine_context()
    results = []
    for case in cases():
        message = case["message"]
        normalized = engine.normalize_identifier_spacing(message)
        item = {"name": case["name"], "message_original": message, "message_normalized": normalized, "big_pickle_json": case["json"]}
        try:
            result = engine.execute_ai_json(ctx, case["json"], message)
            item.update({
                "ok": bool(result.get("ok")),
                "count_sql": result.get("count_sql"),
                "data_sql": result.get("data_sql"),
                "params": result.get("sql_params"),
                "real_count": result.get("total_count"),
                "returned_rows": result.get("rows"),
                "telegram_response": result.get("reply"),
            })
        except Exception as exc:
            item.update({"ok": False, "error": str(exc), "count_sql": case["json"].get("count_sql"), "data_sql": case["json"].get("data_sql"), "params": case["json"].get("params"), "real_count": None, "returned_rows": [], "telegram_response": ""})
        results.append(item)
    proc_message = "Quelle procédure suivre si LicensePlateValue est vide ?"
    proc_result = agent.analyze_message_fast(proc_message, "big-pickle-final-procedure", "Admin") or {}
    results.append({
        "name": "procedure_licenseplate_empty",
        "message_original": proc_message,
        "message_normalized": engine.normalize_identifier_spacing(proc_message),
        "big_pickle_json": None,
        "count_sql": None,
        "data_sql": None,
        "params": [],
        "real_count": 0,
        "returned_rows": [],
        "telegram_response": proc_result.get("reply"),
        "ok": proc_result.get("route") == "rag" and bool(proc_result.get("reply")),
        "route": proc_result.get("route"),
    })
    passed = sum(1 for item in results if item.get("ok"))
    report = {"ok": passed == len(results), "passed": passed, "total": len(results), "mode": "deterministic_big_pickle_json_with_real_sql", "results": results}
    RUNTIME.mkdir(parents=True, exist_ok=True)
    (RUNTIME / "big_pickle_final_validation.json").write_text(json.dumps(agent.json_safe_value(report), ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# Big Pickle Final Validation", "", f"Verdict: {'PASS' if report['ok'] else 'FAIL'}", f"Passed: {passed}/{len(results)}", "Mode: deterministic Big Pickle JSON + real SQL execution", ""]
    for item in results:
        lines += [f"## {item['name']}: {'PASS' if item.get('ok') else 'FAIL'}", f"message_original: {item['message_original']}", f"message_normalized: {item['message_normalized']}", f"count_sql: {item.get('count_sql')}", f"data_sql: {item.get('data_sql')}", f"params: {json.dumps(item.get('params'), ensure_ascii=False)}", f"real_count: {item.get('real_count')}", "telegram_response:", "```text", str(item.get("telegram_response") or item.get("error") or "")[:2000], "```", ""]
    (RUNTIME / "big_pickle_final_validation.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Verdict: {'PASS' if report['ok'] else 'FAIL'} ({passed}/{len(results)})")
    return report


if __name__ == "__main__":
    run()
