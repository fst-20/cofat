"""
Tests ciblés pour les trois corrections :
1. build_service_after_sale_filter – SQL sans crochets
2. validate_rows – palette avec plusieurs lots → valid=True
3. format_grouped_palette_lookup – résumé correct des lots
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from services.universal_semantic_engine import (
    build_service_after_sale_filter,
    validate_rows,
    format_grouped_palette_lookup,
)

# ── Contexte minimal pour format_grouped_palette_lookup ──────────────────────
CTX = {"format_database_value": lambda v: v if v is not None else "N/A"}

PALETTE_PLAN = {
    "action": "list",
    "limit": 5,
    "page_size": 5,
    "table": "Palettes",
    "filters": [
        {
            "left": {"column": "NumeroPalette"},
            "operator": "=",
            "right": {"type": "value", "value": "260100001"},
        }
    ],
    "time_filters": [],
}


def make_lot_rows(palette_id: str, n: int):
    """Génère n lignes avec le même NumeroPalette mais un NumeroLot différent."""
    return [
        {
            "NumeroPalette": palette_id,
            "NumeroLot": str(i),
            "NumeroCommande": "NG001",
            "Article": "ART1",
            "DescriptionArticle": "Description",
            "CodeCostumer": "C001",
            "TypePalette": "T1",
            "Status1": "OK",
            "Status2": "",
            "Status3": "",
            "Statut": "Terminé",
            "DateCreation": "2024-01-01",
            "DateModification": "2024-01-02",
            "DateScan": "2024-01-03",
        }
        for i in range(1, n + 1)
    ]


# ════════════════════════════════════════════════════════════════════════════
# 1. SERVICE APRÈS VENTE – SQL correct
# ════════════════════════════════════════════════════════════════════════════
def test_sav_filter_sql():
    """build_service_after_sale_filter doit utiliser Article sans crochets."""
    sql = build_service_after_sale_filter()
    # Le critère métier : présence d'au moins un espace dans Article
    assert "LTRIM(RTRIM(Article))" in sql, f"Article sans crochets attendu : {sql}"
    assert ">= 1" in sql, f"Opérateur >= 1 attendu : {sql}"
    assert "[Article]" not in sql, f"Crochets non attendus : {sql}"
    # SQL exact
    expected = (
        "LEN(LTRIM(RTRIM(Article))) - LEN(REPLACE(LTRIM(RTRIM(Article)), ' ', '')) >= 1"
    )
    assert sql == expected, f"SQL différent du spec :\n  Obtenu   : {sql}\n  Attendu  : {expected}"


# ════════════════════════════════════════════════════════════════════════════
# 2. VALIDATOR – une palette avec plusieurs lots → valid = True
# ════════════════════════════════════════════════════════════════════════════
def test_validator_single_palette_many_lots():
    """18 lignes avec le même NumeroPalette ne doivent PAS échouer la validation."""
    rows = make_lot_rows("260100001", 18)
    result = validate_rows(PALETTE_PLAN, rows)
    assert result["valid"] is True, (
        f"FAIL – validator doit retourner valid=True pour une palette avec 18 lots\n"
        f"Échecs : {result['failures']}"
    )
    assert result["failures"] == []


def test_validator_no_limit_violated_for_palette_lookup():
    """Le 'limit violated' ne doit jamais apparaître pour une palette exacte."""
    rows = make_lot_rows("260100001", 50)  # bien au-delà du page_size=5
    result = validate_rows(PALETTE_PLAN, rows)
    assert "limit violated" not in result["failures"]
    assert result["valid"] is True


def test_validator_multiple_palettes_fails():
    """Si deux NumeroPalette différents sont retournés, la validation doit échouer."""
    rows = [
        {"NumeroPalette": "260100001", "NumeroLot": "1"},
        {"NumeroPalette": "260100002", "NumeroLot": "2"},  # différente palette !
    ]
    result = validate_rows(PALETTE_PLAN, rows)
    assert result["valid"] is False, "Deux palettes différentes → invalid attendu"


def test_validator_normal_list_still_checks_limit():
    """Pour une requête liste ordinaire, le limit violated doit toujours fonctionner."""
    plan = {
        "action": "list",
        "limit": 5,
        "page_size": 5,
        "table": "Palettes",
        "filters": [
            {
                "left": {"column": "Statut"},
                "operator": "=",
                "right": {"type": "value", "value": "Terminé"},
            }
        ],
        "time_filters": [],
    }
    rows = [{"Statut": "Terminé"} for _ in range(10)]  # 10 > limit 5
    result = validate_rows(plan, rows)
    assert "limit violated" in result["failures"]
    assert result["valid"] is False


# ════════════════════════════════════════════════════════════════════════════
# 3. REGROUPEMENT & RÉSUMÉ
# ════════════════════════════════════════════════════════════════════════════
def test_format_grouped_palette_single():
    """Une seule palette avec 18 lots -> affichage 'une palette, repartie sur 18 lots'."""
    rows = make_lot_rows("260100001", 18)
    reply = format_grouped_palette_lookup(CTX, rows, total=18)
    # Check key substrings (encoding-safe approach)
    assert "une palette" in reply
    assert "18 lots" in reply
    assert "Palette : 260100001" in reply
    assert "Nombre de lots : 18" in reply
    assert "Lots :" in reply
    # Le bloc palette ne doit apparaitre qu'une seule fois
    assert reply.count("Palette : 260100001") == 1


def test_format_grouped_palette_multiple():
    """Plusieurs palettes → résumé avec nombre de lots par palette."""
    rows = []
    for pid in ["260100001", "260100002"]:
        for i in range(1, 4):
            rows.append({
                "NumeroPalette": pid,
                "NumeroLot": str(i),
                "NumeroCommande": "NG00" + pid[-1],
                "Article": "ART",
                "DescriptionArticle": "D",
                "CodeCostumer": "C",
                "TypePalette": "T",
                "Status1": "",
                "Status2": "",
                "Status3": "",
                "Statut": "OK",
                "DateCreation": "",
                "DateModification": "",
                "DateScan": "",
            })
    reply = format_grouped_palette_lookup(CTX, rows, total=6)
    assert "J'ai trouvé 2 palettes." in reply
    assert "260100001 possède 3 lots" in reply
    assert "260100002 possède 3 lots" in reply


def test_format_grouped_no_duplicate_palette_block():
    """Une palette avec N lots ne doit apparaître qu'une seule fois dans la réponse."""
    rows = make_lot_rows("260100001", 5)
    reply = format_grouped_palette_lookup(CTX, rows, total=5)
    # Le numéro de palette ne doit figurer qu'une fois en entête
    assert reply.count("Palette : 260100001") == 1
