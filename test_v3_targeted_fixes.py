"""
Tests V3 – correctifs ciblés pour :
1. group_palette_lots_v3        : regroupement correct des lots
2. format_grouped_palette_reply_v3 : messages corrects (une palette / N lots)
3. palette_by_number (logique)  : utilise bien le regroupement
4. SAV filter (via use)         : build_service_after_sale_filter() sans crochets
"""
import sys
import os
import importlib.util
from pathlib import Path

# ── Chargement du module V3 ───────────────────────────────────────────────────
V3_FILE = Path(__file__).resolve().parents[2] / "cofat_chat_api" / "agent_versions" / "v3_local" / "main_v3_local_agent.py"
spec = importlib.util.spec_from_file_location("agent_v3_test", V3_FILE)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

# ── Helpers ───────────────────────────────────────────────────────────────────
COMPARE_COLS = [
    "NumeroCommande", "Article", "DescriptionArticle", "CodeCostumer",
    "TypePalette", "Status1", "Status2", "Status3", "Statut",
    "DateCreation", "DateModification", "DateScan",
]


def make_rows_v3(palette_id: str, n_lots: int) -> list:
    """Genere n lignes avec meme NumeroPalette mais NumeroLot differents."""
    return [
        {
            "NumeroPalette": palette_id,
            "NumeroLot": str(i),
            "NumeroCommande": "NG001",
            "Article": "ART1",
            "DescriptionArticle": "Description",
            "CodeCostumer": "C001",
            "TypePalette": "T1",
            "Status1": "OK", "Status2": "", "Status3": "",
            "Statut": "Termine",
            "DateCreation": "2024-01-01",
            "DateModification": "2024-01-02",
            "DateScan": "2024-01-03",
        }
        for i in range(1, n_lots + 1)
    ]


# ════════════════════════════════════════════════════════════════════════════
# 1. group_palette_lots_v3
# ════════════════════════════════════════════════════════════════════════════
def test_group_palette_lots_single_palette():
    """18 lignes avec le meme NumeroPalette -> 1 groupe, 18 lots."""
    rows = make_rows_v3("260100001", 18)
    groups = m.group_palette_lots_v3(rows)
    assert len(groups) == 1, f"Attendu 1 groupe, obtenu {len(groups)}"
    assert len(groups[0]["lots"]) == 18, f"Attendu 18 lots, obtenu {len(groups[0]['lots'])}"


def test_group_palette_lots_multiple_palettes():
    """Deux palettes distinctes -> 2 groupes."""
    rows = make_rows_v3("260100001", 3) + make_rows_v3("260100002", 5)
    groups = m.group_palette_lots_v3(rows)
    assert len(groups) == 2
    palettes = {str(g["row"].get("NumeroPalette")) for g in groups}
    assert "260100001" in palettes
    assert "260100002" in palettes


def test_group_palette_lots_empty():
    """Aucune ligne -> aucun groupe."""
    groups = m.group_palette_lots_v3([])
    assert groups == []


def test_group_palette_lots_single_lot():
    """Une seule ligne -> 1 groupe, 1 lot."""
    rows = make_rows_v3("260100001", 1)
    groups = m.group_palette_lots_v3(rows)
    assert len(groups) == 1
    assert len(groups[0]["lots"]) == 1


# ════════════════════════════════════════════════════════════════════════════
# 2. format_grouped_palette_reply_v3
# ════════════════════════════════════════════════════════════════════════════
def test_format_reply_single_palette_many_lots():
    """Une palette, 18 lots -> message 'une palette, repartie sur 18 lots'."""
    rows = make_rows_v3("260100001", 18)
    groups = m.group_palette_lots_v3(rows)
    reply = m.format_grouped_palette_reply_v3(groups, total_lots=18, number="260100001")
    assert "une palette" in reply
    assert "18 lots" in reply
    assert "Palette : 260100001" in reply
    assert "Nombre de lots : 18" in reply
    assert "Lots :" in reply
    # Le bloc ne doit pas se repeter
    assert reply.count("Palette : 260100001") == 1


def test_format_reply_no_duplicate_palette_block():
    """Le numero de palette n'apparait qu'une seule fois en entete."""
    rows = make_rows_v3("260100001", 5)
    groups = m.group_palette_lots_v3(rows)
    reply = m.format_grouped_palette_reply_v3(groups, total_lots=5, number="260100001")
    assert reply.count("Palette : 260100001") == 1


def test_format_reply_multiple_palettes():
    """Deux palettes distinctes -> summary correct."""
    rows = make_rows_v3("260100001", 3) + make_rows_v3("260100002", 7)
    groups = m.group_palette_lots_v3(rows)
    reply = m.format_grouped_palette_reply_v3(groups, total_lots=10, number="260100001")
    assert "2 palettes" in reply
    assert "260100001" in reply
    assert "260100002" in reply
    assert "3 lots" in reply
    assert "7 lots" in reply


def test_format_reply_empty():
    """Aucun groupe -> message vide."""
    reply = m.format_grouped_palette_reply_v3([], total_lots=0, number="260100001")
    assert "Aucune palette" in reply


# ════════════════════════════════════════════════════════════════════════════
# 3. Verification de cohérence : group + format = aucune repetition de palette
# ════════════════════════════════════════════════════════════════════════════
def test_no_palette_repetition_18_lots():
    """Simulation de palette 260100001 avec 18 lots : pas de 'Palette 260100001' repete."""
    rows = make_rows_v3("260100001", 18)
    groups = m.group_palette_lots_v3(rows)
    reply = m.format_grouped_palette_reply_v3(groups, total_lots=18, number="260100001")
    # La phrase "Palette : 260100001" ne doit apparaitre qu'une seule fois
    assert reply.count("Palette : 260100001") == 1
    # Pas de "18 resultats" -> le bon message
    assert "18 r" not in reply or "lots" in reply


# ════════════════════════════════════════════════════════════════════════════
# 4. SAV filter (via universal_semantic_engine importé dans V3)
# ════════════════════════════════════════════════════════════════════════════
def test_sav_filter_used_in_v3():
    """V3 utilise universal_semantic_engine.build_service_after_sale_filter()."""
    from cofat_chat_api.services import universal_semantic_engine as use
    sql = use.build_service_after_sale_filter()
    # Pas de crochets (critere metier)
    assert "[Article]" not in sql, f"Crochets non attendus : {sql}"
    assert "LTRIM(RTRIM(Article))" in sql
    assert ">= 1" in sql
