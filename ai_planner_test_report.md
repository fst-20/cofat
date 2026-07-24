# AI Planner Test Report

Date : 2026-07-10T01:44:49.270351+00:00

Total tests : 10
Passed : 10
Failed : 0

| Test | Message | Route | Table | Filtres | Résultat |
|---|---|---|---|---|---|
| 1 | je veux contrôler ce qui a été préparé pour NG0000287 | ai_agent_planner | Palettes | [{"column": "NumeroCommande", "operator": "contains", "value": "NG0000287"}] | PASS |
| 2 | montre les références liées à l’ordre NG0000266 | ai_agent_planner | Palettes | [{"column": "NumeroCommande", "operator": "contains", "value": "NG0000266"}] | PASS |
| 3 | chouf commande NG0000287 chnowa fiha men articles | ai_agent_planner | Palettes | [{"column": "NumeroCommande", "operator": "contains", "value": "NG0000287"}] | PASS |
| 4 | je veux les retours service après vente qui ont quantité soixante-dix | ai_agent_planner | Palettes | [{"column": "LigneCommande", "operator": "startswith", "value": "T-"}, {"column": "QuantiteTotale", "operator": "=", "value": "70"}] | PASS |
| 5 | SAV quantité 70 avec cartons pas finis | ai_agent_planner | Palettes | [{"column": "LigneCommande", "operator": "startswith", "value": "T-"}, {"column": "QuantiteTotale", "operator": "=", "value": "70"}, {"column": "CartonsScannes", "operator": "less_than_column", "other_column": "TotalCartons"}] | PASS |
| 6 | qui a exporté le document NG0000995 | ai_agent_planner | ASN_History | [{"column": "DocumentNumber", "operator": "contains", "value": "NG0000995"}] | PASS |
| 7 | quels mouvements sont sortis du dépôt CWH | ai_agent_planner | historique_trensfert | [{"column": "cwar", "operator": "=", "value": "CWH"}] | PASS |
| 8 | montre les étiquettes sans emplacement de stockage | ai_agent_planner | Label | [{"column": "StorageBin", "operator": "is_empty"}] | PASS |
| 9 | je veux vérifier les palettes dont la préparation n’est pas terminée pour une quantité de 70 | ai_agent_planner | Palettes | [{"column": "LigneCommande", "operator": "startswith", "value": "T-"}, {"column": "QuantiteTotale", "operator": "=", "value": "70"}, {"column": "CartonsScannes", "operator": "less_than_column", "other_column": "TotalCartons"}] | PASS |
| 10 | est-ce que la commande NG0000287 contient des palettes incomplètes ? | ai_agent_planner | Palettes | [{"column": "NumeroCommande", "operator": "contains", "value": "NG0000287"}, {"column": "CartonsScannes", "operator": "less_than_column", "other_column": "TotalCartons"}] | PASS |

## Verdict
AI Agent Planner comprend seul : YES