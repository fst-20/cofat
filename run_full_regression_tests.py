import json
import sys
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from cofat_chat_api.agent_versions.v3_local.main_v3_local_agent import BASE_DIR, asn_by_reference, format_database_value, handle_pending_clarification, route_test_core, set_last_context


def check(name: str, message: str, expected: Dict[str, Any], execute_sql: bool = False, chat_id: str = "regression") -> Dict[str, Any]:
    result = route_test_core(message, role="Admin", chat_id=chat_id, execute_sql=execute_sql, disable_learned_intents=True)
    reply = str(result.get("reply") or "")
    plan = result.get("plan") or {}
    failures: List[str] = []
    if expected.get("route") and result.get("route") != expected["route"]:
        failures.append(f"route expected {expected['route']} got {result.get('route')}")
    if expected.get("table") and (plan.get("table") or result.get("source_table")) not in {expected["table"], f"dbo.{expected['table']}"}:
        failures.append(f"table expected {expected['table']} got {plan.get('table') or result.get('source_table')}")
    for text in expected.get("contains", []):
        if text not in reply and text not in json.dumps(plan, ensure_ascii=False):
            failures.append(f"missing {text}")
    for text in expected.get("not_contains", []):
        if text in reply:
            failures.append(f"forbidden {text}")
    for filt in expected.get("filters", []):
        filters = plan.get("filters") or []
        if not any(all(str(f.get(k)) == str(v) for k, v in filt.items()) for f in filters):
            failures.append(f"missing filter {filt}")
    return {"name": name, "message": message, "ok": not failures, "failures": failures, "route": result.get("route"), "plan": plan, "reply_preview": reply[:1000]}


def main() -> None:
    xml = """<?xml version="1.0"?><ASN><Header><DocumentNumber>NG0000993</DocumentNumber></Header><Supplier><SupplierName>CWH inc</SupplierName></Supplier><Customer><CustomerName>GM DM SILAO ENGINE</CustomerName></Customer><Shipment><DeliveryDate>2026-04-01</DeliveryDate><Transport><CarrierName>Bony Transportation Inc</CarrierName></Transport><Package><Items><Item><PartNumber>12749978</PartNumber><CustomerPart>000049672</CustomerPart><DeliveredQuantity>3888</DeliveredQuantity></Item></Items></Package></Shipment></ASN>"""
    tests = [
        ("greeting_pt", "Bom dia", {"route": "greeting"}, False),
        ("thanks_jp", "arigatou", {"route": "greeting", "not_contains": ["hors COFAT"]}, False),
        ("derja_palettes_hier", "chnowa 5raj ilbere7 mel palettes", {"table": "Palettes", "contains": ["Date utilisée"]}, True),
        ("palette_full", "Donner toutes les informations sur la palette 260100012", {"table": "Palettes", "filters": [{"column": "NumeroPalette", "value": "260100012"}], "contains": ["Status2 : 0", "Statut"]}, True),
        ("ng_commande_sql", "donner des informations sur le numéro de commande NG0000266", {"table": "Palettes", "not_contains": ["Procédure COFAT"]}, False),
        ("transfer_cwh", "Donner toutes les informations sur les mouvements du dépôt CWH", {"table": "historique_trensfert", "filters": [{"column": "cwar", "value": "CWH"}]}, True),
        ("asn_xml_file", "Donner toutes les informations sur ASN GM SILAO NG0000993.xml", {"table": "ASN_History", "contains": ["Analyse XML ASN"]}, True),
        ("xml_direct", xml, {"route": "xml_direct_parse", "contains": ["DocumentNumber", "12749978", "3888"]}, False),
        ("ng_clarify", "donne moi NG0000995", {"route": "clarification", "contains": ["commande palette", "ASN"]}, False),
        ("palettes_hier_no_context", "les palettes qui sortent hier", {"table": "Palettes", "contains": ["Date utilisée"]}, True),
        ("help_usage", "je comprends pas comment utiliser ce chat", {"route": "help_usage", "contains": ["Guide"]}, False),
        ("partnumber_pagination", "Donner toutes les informations sur partnumber 12728151", {"table": "Label", "contains": ["Voici les 1 à 5"]}, True),
    ]
    results = [check(name, message, expected, execute_sql) for name, message, expected, execute_sql in tests]
    route_test_core("donne moi NG0000995", role="Admin", chat_id="reg-ng-pal", execute_sql=False, disable_learned_intents=True)
    pal = handle_pending_clarification("reg-ng-pal", "Admin", "PALETTE") or {}
    results.append({"name": "ng_then_palette", "message": "donne moi NG0000995 -> PALETTE", "ok": pal.get("table") == "Palettes", "failures": [] if pal.get("table") == "Palettes" else [f"got {pal.get('table')}"], "route": "clarification", "plan": {}, "reply_preview": str(pal.get("reply") or "")[:1000]})
    route_test_core("donne moi NG0000995", role="Admin", chat_id="reg-ng-asn", execute_sql=False, disable_learned_intents=True)
    asn = handle_pending_clarification("reg-ng-asn", "Admin", "ASN") or {}
    results.append({"name": "ng_then_asn", "message": "donne moi NG0000995 -> ASN", "ok": asn.get("table") == "ASN_History", "failures": [] if asn.get("table") == "ASN_History" else [f"got {asn.get('table')}"], "route": "clarification", "plan": {}, "reply_preview": str(asn.get("reply") or "")[:1000]})
    ctx_result = asn_by_reference("Donner toutes les informations sur ASN GM SILAO NG0000993.xml") or {}
    if ctx_result.get("table"):
        set_last_context("reg-xml-context", "Donner toutes les informations sur ASN GM SILAO NG0000993.xml", ctx_result, "fr")
    ctx = check("xml_context_reuse", "donner les informations sur ce fichier XML", {"table": "ASN_History", "contains": ["Analyse XML ASN"]}, True, chat_id="reg-xml-context")
    results.append(ctx)
    ok_empty = format_database_value("") == "(vide dans SQL)" and format_database_value(0) == "0"
    results.append({"name": "sql_empty_and_zero_format", "message": "format SQL values", "ok": ok_empty, "failures": [] if ok_empty else ["empty/zero formatting failed"], "route": "formatter", "plan": {}, "reply_preview": ""})
    dynamic_cases = [
        ("dynamic_asn_file", "ASN GM SILAO NG0000993.xml", "ASN GM FIN.xlsx984.xml", "FileName", "ASN GM FIN.xlsx984.xml"),
        ("dynamic_command", "commande NG0000266", "commande NG0000995", "NumeroCommande", "NG0000995"),
        ("dynamic_palette", "palette 260100012", "palette 260700023", "NumeroPalette", "260700023"),
        ("dynamic_partnumber", "partnumber 12728151", "partnumber 12692005", "PartNumber", "12692005"),
    ]
    for name, first, second, column, value in dynamic_cases:
        route_test_core(first, role="Admin", chat_id=f"reg-{name}", execute_sql=False, disable_learned_intents=True)
        result = route_test_core(second, role="Admin", chat_id=f"reg-{name}", execute_sql=False, disable_learned_intents=True)
        filters = (result.get("plan") or {}).get("filters") or []
        ok = any(f.get("column") == column and str(f.get("value")) == value for f in filters)
        results.append({"name": name, "message": f"{first} -> {second}", "ok": ok, "failures": [] if ok else [f"missing {column}={value}; got {filters}"], "route": result.get("route"), "plan": result.get("plan"), "reply_preview": str(result.get("reply") or "")[:1000]})
    passed = sum(1 for r in results if r["ok"])
    report = {"ok": passed == len(results), "passed": passed, "total": len(results), "results": results}
    runtime = BASE_DIR / "runtime"
    runtime.mkdir(parents=True, exist_ok=True)
    (runtime / "full_regression_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# Full Regression Report", "", f"Verdict: {'PASS' if report['ok'] else 'FAIL'}", f"Passed: {passed}/{len(results)}", ""]
    for r in results:
        lines += [f"## {r['name']}: {'PASS' if r['ok'] else 'FAIL'}", f"Message: {r['message']}", f"Route: {r.get('route')}"]
        if r["failures"]:
            lines += ["Failures:"] + [f"- {f}" for f in r["failures"]]
        lines.append("")
    (runtime / "full_regression_report.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Verdict: {'PASS' if report['ok'] else 'FAIL'} ({passed}/{len(results)})")


if __name__ == "__main__":
    main()
