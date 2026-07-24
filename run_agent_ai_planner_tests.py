import argparse
import importlib.util
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
RUNTIME_DIR = ROOT / "runtime"
REPORT_JSON = RUNTIME_DIR / "ai_planner_test_report.json"
REPORT_MD = RUNTIME_DIR / "ai_planner_test_report.md"
V3_AGENT = ROOT / "agent_versions" / "v3_local" / "main_v3_local_agent.py"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


TESTS = [
    {"message": "je veux contrôler ce qui a été préparé pour NG0000287", "table": "Palettes", "required": [{"column": "NumeroCommande", "value": "NG0000287"}], "forbidden": []},
    {"message": "montre les références liées à l’ordre NG0000266", "table": "Palettes", "required": [{"column": "NumeroCommande", "value": "NG0000266"}], "forbidden": []},
    {"message": "chouf commande NG0000287 chnowa fiha men articles", "table": "Palettes", "required": [{"column": "NumeroCommande", "value": "NG0000287"}], "forbidden": []},
    {"message": "je veux les retours service après vente qui ont quantité soixante-dix", "table": "Palettes", "required": [{"column": "LigneCommande", "value": "T-", "operators": {"startswith", "contains"}}, {"column": "QuantiteTotale", "value": "70"}], "forbidden": ["Quantite", "Quantité", "quantity", "Qty"]},
    {"message": "SAV quantité 70 avec cartons pas finis", "table": "Palettes", "required": [{"column": "LigneCommande", "value": "T-", "operators": {"startswith", "contains"}}, {"column": "QuantiteTotale", "value": "70"}, {"column": "CartonsScannes", "operator": "less_than_column", "other_column": "TotalCartons"}], "forbidden": ["Quantite", "StatutPreparation"]},
    {"message": "qui a exporté le document NG0000995", "table": "ASN_History", "required": [{"column": "DocumentNumber", "value": "NG0000995", "operators": {"contains", "="}}], "forbidden": ["ASN_FileName"]},
    {"message": "quels mouvements sont sortis du dépôt CWH", "table": "historique_trensfert", "required": [{"column": "cwar", "operator": "=", "value": "CWH"}], "forbidden": ["locaFrom"]},
    {"message": "montre les étiquettes sans emplacement de stockage", "table": "Label", "required": [{"column": "StorageBin", "operator": "is_empty"}], "forbidden": []},
    {"message": "je veux vérifier les palettes dont la préparation n’est pas terminée pour une quantité de 70", "table": "Palettes", "required": [{"column": "QuantiteTotale", "value": "70"}, {"column": "CartonsScannes", "operator": "less_than_column", "other_column": "TotalCartons"}], "forbidden": ["Quantite", "StatutPreparation"]},
    {"message": "est-ce que la commande NG0000287 contient des palettes incomplètes ?", "table": "Palettes", "required": [{"column": "NumeroCommande", "value": "NG0000287", "operators": {"=", "contains"}}, {"column": "CartonsScannes", "operator": "less_than_column", "other_column": "TotalCartons"}], "forbidden": ["StatutPreparation"]},
]


def post_json(api: str, payload: dict) -> dict:
    req = Request(api.rstrip("/") + "/debug/route-test", data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST")
    with urlopen(req, timeout=45) as response:
        return json.loads(response.read().decode("utf-8"))


def load_local_agent():
    spec = importlib.util.spec_from_file_location("cofat_ai_planner_test_v3", V3_AGENT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def normalize_report_plan(result: dict, message: str) -> dict:
    module = load_local_agent()
    plan = result.get("plan") or {}
    if isinstance(plan, dict) and plan:
        result["raw_plan"] = plan
        result["plan"] = module.normalize_ai_plan_for_cofat_schema(plan, message)
    return result


def local_route_test(payload: dict) -> dict:
    module = load_local_agent()
    return module.route_test_core(
        message=str(payload.get("message") or ""),
        role=str(payload.get("role") or "Admin"),
        chat_id=str(payload.get("chat_id") or "debug-ai-planner-test"),
        execute_sql=bool(payload.get("execute_sql", False)),
        disable_learned_intents=True,
        force_ai_planner_mode=True,
    )


def filters_by_column(plan: dict) -> dict:
    return {item.get("column"): item for item in plan.get("filters", []) if isinstance(item, dict)}


def filter_matches(filt: dict, expected: dict) -> bool:
    if filt.get("column") != expected.get("column"):
        return False
    operators = expected.get("operators") or ({expected["operator"]} if expected.get("operator") else None)
    if operators and filt.get("operator") not in operators:
        return False
    if "value" in expected and str(filt.get("value")) != str(expected.get("value")):
        return False
    if "other_column" in expected and filt.get("other_column") != expected.get("other_column"):
        return False
    return True


def check_result(result: dict, expected: dict) -> tuple[bool, str]:
    if result.get("route") != "ai_agent_planner":
        return False, f"route {result.get('route')} != ai_agent_planner"
    if result.get("learned_intents_used"):
        return False, "learned_intents_used=true"
    plan = result.get("plan") or {}
    if plan.get("table") != expected["table"]:
        return False, f"table {plan.get('table')} != {expected['table']}"
    filters = plan.get("filters") or []
    forbidden = set(expected.get("forbidden") or [])
    used_forbidden = [f.get("column") for f in filters if f.get("column") in forbidden]
    if used_forbidden:
        return False, f"forbidden columns used: {used_forbidden}"
    for required in expected.get("required", []):
        if not any(filter_matches(f, required) for f in filters):
            return False, f"missing required filter {required}"
    return True, ""


def write_reports(results: list[dict]) -> None:
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    total = len(results)
    passed = sum(1 for row in results if row["passed"])
    failed = total - passed
    verdict = passed / max(total, 1) >= 0.80
    report = {"date": datetime.now(timezone.utc).isoformat(), "summary": {"total": total, "passed": passed, "failed": failed}, "tests": results, "verdict": {"ai_agent_planner_understands_alone": verdict}}
    REPORT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=list), encoding="utf-8")
    lines = ["# AI Planner Test Report", "", f"Date : {report['date']}", "", f"Total tests : {total}", f"Passed : {passed}", f"Failed : {failed}", "", "| Test | Message | Route | Table | Filtres | Résultat |", "|---|---|---|---|---|---|"]
    for index, item in enumerate(results, 1):
        plan = item.get("plan") or {}
        status = "PASS" if item["passed"] else "FAIL: " + item.get("reason", "")
        lines.append(f"| {index} | {item['message']} | {item.get('route')} | {plan.get('table')} | {json.dumps(plan.get('filters', []), ensure_ascii=False)} | {status} |")
    lines += ["", "## Verdict", f"AI Agent Planner comprend seul : {'YES' if verdict else 'NO'}"]
    REPORT_MD.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", default="http://127.0.0.1:8000")
    parser.add_argument("--force-ai-planner", action="store_true")
    args = parser.parse_args()
    results = []
    for expected in TESTS:
        message = expected["message"]
        payload = {"message": message, "role": "Admin", "chat_id": "debug-ai-planner-test", "execute_sql": False, "disable_learned_intents": True, "force_ai_planner": bool(args.force_ai_planner)}
        try:
            result = post_json(args.api, payload)
        except (URLError, HTTPError, TimeoutError, OSError) as exc:
            try:
                result = local_route_test(payload)
                result["api_fallback"] = True
                result["api_error"] = str(exc)
            except Exception as local_exc:
                result = {"route": "api_error", "plan": {}, "learned_intents_used": False, "api_error": f"{exc}; local fallback failed: {local_exc}"}
        result = normalize_report_plan(result, message)
        passed, reason = check_result(result, expected)
        row = {"message": message, "expected": expected, "passed": passed, "reason": reason, **result}
        results.append(row)
        print(f"{'PASS' if passed else 'FAIL'} | {message} | route={row.get('route')} | {reason}")
    write_reports(results)
    print(f"Report JSON: {REPORT_JSON}")
    print(f"Report MD: {REPORT_MD}")
    return 0 if sum(1 for row in results if row["passed"]) / max(len(results), 1) >= 0.80 else 1


if __name__ == "__main__":
    sys.exit(main())
