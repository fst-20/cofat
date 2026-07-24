import argparse
import importlib.util
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import URLError, HTTPError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
RUNTIME_DIR = ROOT / "runtime"
LEARNED_FILE = RUNTIME_DIR / "learned_intents.json"
REPORT_JSON = RUNTIME_DIR / "agent_self_test_report.json"
REPORT_MD = RUNTIME_DIR / "agent_self_test_report.md"
V3_AGENT = ROOT / "agent_versions" / "v3_local" / "main_v3_local_agent.py"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


TESTS_NO_MEMORY = [
    ("je veux contrôler ce qui a été préparé pour NG0000287", "Palettes", "NumeroCommande", "NG0000287", {"fast_rule", "ai_agent_planner"}),
    ("montre les références liées à l’ordre NG0000266", "Palettes", "NumeroCommande", "NG0000266", {"fast_rule", "ai_agent_planner"}),
    ("chouf commande NG0000287 chnowa fiha men articles", "Palettes", "NumeroCommande", "NG0000287", {"fast_rule", "ai_agent_planner"}),
    ("je veux les retours service après vente qui ont quantité soixante-dix", "Palettes", "QuantiteTotale", "70", {"fast_rule", "ai_agent_planner"}),
    ("SAV quantité 70 avec cartons pas finis", "Palettes", "QuantiteTotale", "70", {"fast_rule", "ai_agent_planner"}),
    ("je veux voir le fichier livraison NG0000995", "ASN_History", "DocumentNumber", "NG0000995", {"fast_rule", "ai_agent_planner"}),
    ("qui a exporté le document NG0000995", "ASN_History", "DocumentNumber", "NG0000995", {"fast_rule", "ai_agent_planner"}),
    ("quels mouvements sont sortis du dépôt CWH", "historique_trensfert", "cwar", "CWH", {"fast_rule", "ai_agent_planner"}),
    ("chouf el mouvement mta3 magasin CWH", "historique_trensfert", "cwar", "CWH", {"fast_rule", "ai_agent_planner"}),
    ("montre les étiquettes sans emplacement de stockage", "Label", "StorageBin", None, {"fast_rule", "ai_agent_planner"}),
    ("labels qui ne sont pas encore rangés", "Label", "StorageBin", None, {"fast_rule", "ai_agent_planner"}),
    ("je veux vérifier les palettes dont la préparation n’est pas terminée pour une quantité de 70", "Palettes", "QuantiteTotale", "70", {"fast_rule", "ai_agent_planner", "clarification"}),
    ("est-ce que la commande NG0000287 contient des palettes incomplètes ?", "Palettes", "NumeroCommande", "NG0000287", {"fast_rule", "ai_agent_planner"}),
    ("donne le contenu logistique du numéro NG0000266", "Palettes", "NumeroCommande", "NG0000266", {"fast_rule", "ai_agent_planner"}),
    ("donne moi NG0000995", None, None, None, {"clarification"}),
    ("donne moi ASN NG0000995", "ASN_History", "DocumentNumber", "NG0000995", {"fast_rule", "ai_agent_planner"}),
    ("explique moi Facebook Ads", None, None, None, {"security"}),
    ("سلام", None, None, None, {"greeting"}),
    ("COTINUE", None, None, None, {"pagination"}),
]


def post_json(api: str, payload: dict) -> dict:
    req = Request(api.rstrip("/") + "/debug/route-test", data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST")
    with urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def local_route_test(payload: dict) -> dict:
    spec = importlib.util.spec_from_file_location("cofat_self_test_v3", V3_AGENT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.route_test_core(
        message=str(payload.get("message") or ""),
        role=str(payload.get("role") or "Admin"),
        chat_id=str(payload.get("chat_id") or "debug-test"),
        execute_sql=bool(payload.get("execute_sql", False)),
        disable_learned_intents=bool(payload.get("disable_learned_intents", True)),
    )


def filters_by_column(plan: dict) -> dict:
    return {item.get("column"): item for item in plan.get("filters", []) if isinstance(item, dict)}


def check_result(result: dict, expected_table, expected_column, expected_value, expected_routes) -> tuple[bool, str]:
    if result.get("route") not in expected_routes:
        return False, f"route {result.get('route')} not in {sorted(expected_routes)}"
    if expected_table and (result.get("plan") or {}).get("table") != expected_table:
        return False, f"table {(result.get('plan') or {}).get('table')} != {expected_table}"
    if expected_column:
        filt = filters_by_column(result.get("plan") or {}).get(expected_column)
        if not filt:
            return False, f"missing filter {expected_column}"
        if expected_value is not None and str(filt.get("value")) != str(expected_value):
            return False, f"filter {expected_column} value {filt.get('value')} != {expected_value}"
    if result.get("learned_intents_used"):
        return False, "learned_intents_used=true while disabled"
    if "Je veux être sûr : vous cherchez" in str(result.get("reply") or ""):
        return False, "generic clarification"
    return True, ""


def write_reports(results: list[dict]) -> None:
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    total = len(results)
    passed = sum(1 for item in results if item["passed"])
    failed = total - passed
    ai_or_fast = sum(1 for item in results if item.get("route") in {"ai_agent_planner", "fast_rule"})
    learned_used = any(item.get("learned_intents_used") for item in results)
    generic = any("generic clarification" in item.get("reason", "") for item in results)
    report = {
        "date": datetime.now(timezone.utc).isoformat(),
        "summary": {"total": total, "passed": passed, "failed": failed},
        "tests": results,
        "verdict": {
            "ai_agent_brain": ai_or_fast / max(total, 1) >= 0.70 and not learned_used and not generic and failed == 0,
            "memory_only": learned_used or ai_or_fast / max(total, 1) < 0.70,
            "clarification_too_aggressive": generic,
            "fastapi_rules_ok": failed == 0,
        },
    }
    REPORT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# COFAT Smart Copilot — Agent Brain Test Report", "", f"Date : {report['date']}", "", "## Résumé", f"Total tests : {total}", f"Passed : {passed}", f"Failed : {failed}", "", "## Tests sans mémoire", "| Test | Message | Route | Table | Filtres | Résultat |", "|---|---|---|---|---|---|"]
    for index, item in enumerate(results, 1):
        plan = item.get("plan") or {}
        lines.append(f"| {index} | {item['message']} | {item.get('route')} | {plan.get('table')} | {json.dumps(plan.get('filters', []), ensure_ascii=False)} | {'PASS' if item['passed'] else 'FAIL: ' + item.get('reason', '')} |")
    lines += ["", "## Tests avec mémoire", "| Test | Message | Route | Résultat |", "|---|---|---|---|", "| learning | Non exécuté par ce script HTTP sans conversation Telegram | - | Voir tests manuels/pytest |", "", "## Verdict", f"- AI Agent cerveau : {'YES' if report['verdict']['ai_agent_brain'] else 'NO'}", f"- Mémoire seulement : {'YES' if report['verdict']['memory_only'] else 'NO'}", f"- Clarification trop agressive : {'YES' if report['verdict']['clarification_too_aggressive'] else 'NO'}", f"- Règles FastAPI OK : {'YES' if report['verdict']['fastapi_rules_ok'] else 'NO'}", "", "## Échecs à corriger"]
    failures = [item for item in results if not item["passed"]]
    if failures:
        for item in failures:
            lines += [f"- message: {item['message']}", f"  attendu: {item.get('expected')}", f"  obtenu: route={item.get('route')} plan={item.get('plan')}", "  fichier à corriger: cofat_chat_api/agent_versions/v3_local/main_v3_local_agent.py ou workflow n8n", f"  cause probable: {item.get('reason')}"]
    else:
        lines.append("Aucun échec.")
    REPORT_MD.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", default="http://127.0.0.1:8000")
    parser.add_argument("--disable-learned", action="store_true")
    args = parser.parse_args()
    backup = LEARNED_FILE.with_suffix(".json.selftest.bak")
    if LEARNED_FILE.exists():
        shutil.copy2(LEARNED_FILE, backup)
    results = []
    try:
        for message, table, column, value, routes in TESTS_NO_MEMORY:
            payload = {"message": message, "role": "Admin", "chat_id": "debug-test", "execute_sql": False, "disable_learned_intents": bool(args.disable_learned)}
            try:
                result = post_json(args.api, payload)
                passed, reason = check_result(result, table, column, value, routes)
            except (URLError, HTTPError, TimeoutError, OSError) as exc:
                try:
                    result = local_route_test(payload)
                    passed, reason = check_result(result, table, column, value, routes)
                    result["api_fallback"] = True
                    if passed:
                        reason = f"HTTP endpoint unavailable, local fallback used: {exc}"
                except Exception as local_exc:
                    result, passed, reason = {"route": "api_error", "plan": {}, "learned_intents_used": False}, False, f"API unavailable: {exc}; local fallback failed: {local_exc}"
            row = {"message": message, "expected": {"table": table, "column": column, "value": value, "routes": sorted(routes)}, "passed": passed, "reason": reason, **result}
            results.append(row)
            print(f"{'PASS' if passed else 'FAIL'} | {message} | route={row.get('route')} | {reason}")
    finally:
        if backup.exists():
            shutil.copy2(backup, LEARNED_FILE)
    write_reports(results)
    print(f"Report JSON: {REPORT_JSON}")
    print(f"Report MD: {REPORT_MD}")
    return 0 if all(item["passed"] for item in results) else 1


if __name__ == "__main__":
    sys.exit(main())
