# COFAT Smart Copilot — Agent Brain Test Report

Date : 2026-07-10T01:06:29.741744+00:00

## Résumé
Total tests : 19
Passed : 19
Failed : 0

## Tests sans mémoire
| Test | Message | Route | Table | Filtres | Résultat |
|---|---|---|---|---|---|
| 1 | je veux contrôler ce qui a été préparé pour NG0000287 | fast_rule | Palettes | [{"column": "NumeroCommande", "operator": "=", "value": "NG0000287"}] | PASS |
| 2 | montre les références liées à l’ordre NG0000266 | fast_rule | Palettes | [{"column": "NumeroCommande", "operator": "=", "value": "NG0000266"}] | PASS |
| 3 | chouf commande NG0000287 chnowa fiha men articles | fast_rule | Palettes | [{"column": "NumeroCommande", "operator": "=", "value": "NG0000287"}] | PASS |
| 4 | je veux les retours service après vente qui ont quantité soixante-dix | ai_agent_planner | Palettes | [{"column": "LigneCommande", "operator": "contains", "value": "T-"}, {"column": "QuantiteTotale", "operator": "=", "value": "70"}] | PASS |
| 5 | SAV quantité 70 avec cartons pas finis | fast_rule | Palettes | [{"column": "LigneCommande", "operator": "startswith", "value": "T-"}, {"column": "QuantiteTotale", "operator": "=", "value": "70"}, {"column": "CartonsScannes", "operator": "less_than_column", "other_column": "TotalCartons"}] | PASS |
| 6 | je veux voir le fichier livraison NG0000995 | fast_rule | ASN_History | [{"column": "DocumentNumber", "operator": "contains", "value": "NG0000995"}] | PASS |
| 7 | qui a exporté le document NG0000995 | fast_rule | ASN_History | [{"column": "DocumentNumber", "operator": "contains", "value": "NG0000995"}] | PASS |
| 8 | quels mouvements sont sortis du dépôt CWH | fast_rule | historique_trensfert | [{"column": "cwar", "operator": "=", "value": "CWH"}] | PASS |
| 9 | chouf el mouvement mta3 magasin CWH | fast_rule | historique_trensfert | [{"column": "cwar", "operator": "=", "value": "CWH"}] | PASS |
| 10 | montre les étiquettes sans emplacement de stockage | fast_rule | Label | [{"column": "StorageBin", "operator": "is_empty"}] | PASS |
| 11 | labels qui ne sont pas encore rangés | fast_rule | Label | [{"column": "StorageBin", "operator": "is_empty"}] | PASS |
| 12 | je veux vérifier les palettes dont la préparation n’est pas terminée pour une quantité de 70 | fast_rule | Palettes | [{"column": "QuantiteTotale", "operator": "=", "value": "70"}, {"column": "CartonsScannes", "operator": "less_than_column", "other_column": "TotalCartons"}] | PASS |
| 13 | est-ce que la commande NG0000287 contient des palettes incomplètes ? | fast_rule | Palettes | [{"column": "NumeroCommande", "operator": "=", "value": "NG0000287"}, {"column": "CartonsScannes", "operator": "less_than_column", "other_column": "TotalCartons"}] | PASS |
| 14 | donne le contenu logistique du numéro NG0000266 | fast_rule | Palettes | [{"column": "NumeroCommande", "operator": "=", "value": "NG0000266"}] | PASS |
| 15 | donne moi NG0000995 | clarification | None | [] | PASS |
| 16 | donne moi ASN NG0000995 | fast_rule | ASN_History | [{"column": "DocumentNumber", "operator": "contains", "value": "NG0000995"}] | PASS |
| 17 | explique moi Facebook Ads | security | None | [] | PASS |
| 18 | سلام | greeting | None | [] | PASS |
| 19 | COTINUE | pagination | None | [] | PASS |

## Tests avec mémoire
| Test | Message | Route | Résultat |
|---|---|---|---|
| learning | Non exécuté par ce script HTTP sans conversation Telegram | - | Voir tests manuels/pytest |

## Verdict
- AI Agent cerveau : YES
- Mémoire seulement : NO
- Clarification trop agressive : NO
- Règles FastAPI OK : YES

## Échecs à corriger
Aucun échec.