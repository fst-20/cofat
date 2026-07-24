import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
V3_FILE = ROOT / "cofat_chat_api" / "agent_versions" / "v3_local" / "main_v3_local_agent.py"
V4_FILE = ROOT / "cofat_chat_api" / "agent_versions" / "v4_cofat" / "main_v4_cofat_agent.py"


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def modules():
    return [load_module(V3_FILE, "agent_v3_test"), load_module(V4_FILE, "agent_v4_test")]


def filters_by_column(plan):
    return {f.get("column"): f for f in plan.get("filters", [])}


def test_disable_learned_intents_skips_memory(tmp_path):
    for module in modules():
        module.LEARNED_INTENTS_FILE = tmp_path / "learned.json"
        module.write_hot_json(module.LEARNED_INTENTS_FILE, [{
            "id": "learned-1",
            "created_by_chat_id": "debug-test",
            "approved": True,
            "normalized_phrase": module.normalize_user_message("montre les références liées à l’ordre NG0000266"),
            "resolved_intent": {"entity": "asn", "table": "ASN_History", "action": "details", "filters": []},
        }])
        result = module.route_test_core("montre les références liées à l’ordre NG0000266", disable_learned_intents=True)
        assert result["learned_intents_used"] is False
        assert result["plan"]["table"] == "Palettes"
        assert filters_by_column(result["plan"])["NumeroCommande"]["value"] == "NG0000266"


def test_obvious_business_routes_without_sql():
    cases = [
        ("je veux contrôler ce qui a été préparé pour NG0000287", "Palettes", "NumeroCommande", "NG0000287"),
        ("chouf commande NG0000287 chnowa fiha men articles", "Palettes", "NumeroCommande", "NG0000287"),
        ("je veux les retours service après vente qui ont quantité soixante-dix", "Palettes", "QuantiteTotale", "70"),
        ("SAV quantité 70 avec cartons pas finis", "Palettes", "QuantiteTotale", "70"),
        ("je veux voir le fichier livraison NG0000995", "ASN_History", "DocumentNumber", "NG0000995"),
        ("quels mouvements sont sortis du dépôt CWH", "historique_trensfert", "cwar", "CWH"),
        ("chouf el mouvement mta3 magasin CWH", "historique_trensfert", "cwar", "CWH"),
        ("montre les étiquettes sans emplacement de stockage", "Label", "StorageBin", None),
        ("labels qui ne sont pas encore rangés", "Label", "StorageBin", None),
        ("est-ce que la commande NG0000287 contient des palettes incomplètes ?", "Palettes", "NumeroCommande", "NG0000287"),
        ("donne le contenu logistique du numéro NG0000266", "Palettes", "NumeroCommande", "NG0000266"),
    ]
    for module in modules():
        for message, table, column, value in cases:
            result = module.route_test_core(message, execute_sql=False, disable_learned_intents=True)
            assert result["route"] in {"fast_rule", "catalog_query", "generic_schema_query", "ai_agent_planner"}
            assert result["learned_intents_used"] is False
            assert result["plan"]["table"] == table
            by_column = filters_by_column(result["plan"])
            assert column in by_column
            if value is not None:
                assert by_column[column].get("value") == value


def test_ambiguous_ng_and_greeting_and_continue():
    for module in modules():
        ambiguous = module.route_test_core("donne moi NG0000995", disable_learned_intents=True)
        assert ambiguous["route"] == "clarification"
        assert "ASN" in ambiguous["reply"] and "commande palette" in ambiguous["reply"]

        greeting = module.route_test_core("سلام", disable_learned_intents=True)
        assert greeting["route"] == "greeting"
        assert "مرحبا" in greeting["reply"]

        cont = module.route_test_core("COTINUE", disable_learned_intents=True)
        assert cont["route"] == "pagination"
        assert "pas encore de recherche" in cont["reply"]


def test_ai_agent_planner_route_when_not_fast_rule(monkeypatch):
    for module in modules():
        calls = []

        def fake_planner(chat_id, text, role):
            calls.append((chat_id, text, role))
            return {
                "understood": True,
                "outside_cofat": False,
                "confidence": 0.82,
                "language": "derja",
                "entity": "palette",
                "action": "latest",
                "table": "Palettes",
                "filters": [{"column": "DateScan", "operator": "yesterday_from_latest_date"}],
                "limit": 1,
                "needs_clarification": False,
                "clarification_question": None,
            }

        monkeypatch.setattr(module, "n8n_planner", fake_planner)
        result = module.route_test_core("choufli el sortie mta3 lbareh", disable_learned_intents=True)
        assert result["route"] == "ai_agent_planner"
        assert result["n8n_called"] is True
        assert calls
        assert result["plan"]["table"] == "Palettes"
