# Generic Latest Validation

Verdict: PASS

## 1. latest_generated_palette_all: PASS

message original: Donne moi le dernière palette genere avec les tout information
AI appelee: true
plan AI brut:
```json
{
  "route": "generic_schema_query",
  "query_id": null,
  "database": null,
  "table": null,
  "select": [],
  "filters": [],
  "requested_fields": [
    "all"
  ],
  "group_by": [],
  "aggregations": [],
  "distinct": false,
  "order_by": [],
  "page_size": 1,
  "language": "fr",
  "entity": "palette",
  "confidence": 0.95,
  "needs_clarification": false,
  "clarification_question": null,
  "temporal_scope": "latest",
  "temporal_basis": "generated",
  "cardinality": "single",
  "requested_limit": 1,
  "pagination_enabled": false
}
```
entite: palette
singular_or_plural: single
temporal_basis: generated
table: Palettes
order_by: [{"column": "DateCreation", "direction": "DESC"}, {"column": "Id", "direction": "DESC"}]
limit: 1
returned_rows: 1
pagination_enabled: false
reponse Telegram:
```text
📦 Informations Palette

1. Enregistrement
- Id : 30414
- NumeroPalette : 260700121
- NumeroLot : 260700121
- NumeroCommande : NG0002088
- Article :          000049331E
- DescriptionArticle : 12692005
- CartonsScannes : 0
- TotalCartons : 6
- PoidsTotal : 4
- QuantiteTotale : 42
- LigneCommande : 1
- Status1 : undefined
- Status2 : undefined
- Status3 : undefined
- Statut : En cours
- DateCreation : 2026-07-02 12:15:42
- DateModification : 2026-07-02 12:15:42
- DateScan : 2026-07-02 12:15:42
- TypePalette : CWMS
- CodeCostumer : 51160
- LigneArticle : 1

Source : dbo.Palettes
```
PASS/FAIL: PASS

## 2. latest_label_singular_typo: PASS

message original: Donne moi le dernière étiquettes
AI appelee: true
plan AI brut:
```json
{
  "route": "generic_schema_query",
  "query_id": null,
  "database": null,
  "table": null,
  "select": [],
  "filters": [],
  "requested_fields": [],
  "group_by": [],
  "aggregations": [],
  "distinct": false,
  "order_by": [],
  "page_size": 1,
  "language": "fr",
  "entity": "label",
  "confidence": 0.95,
  "needs_clarification": false,
  "clarification_question": null,
  "temporal_scope": "latest",
  "temporal_basis": "default",
  "cardinality": "single",
  "requested_limit": 1,
  "pagination_enabled": false
}
```
entite: label
singular_or_plural: single
temporal_basis: default
table: Label
order_by: [{"column": "CreatedDate", "direction": "DESC"}, {"column": "IdEdi", "direction": "DESC"}]
limit: 1
returned_rows: 1
pagination_enabled: false
reponse Telegram:
```text
🏷️ Étiquettes trouvées

1. PartNumber : 12692005
   SupplierPN : 049331E
   SerialNumber : 12692005
   Description : 12692005.001 L84/L87 W&S CHMLN
   Quantité : 6
   LicensePlate : UN000782857
   StorageBin : A5-00-0210
   Date : 2026-07-03 02:15:40

Source : dbo.Label
```
PASS/FAIL: PASS

## 3. latest_asn: PASS

message original: Donne le dernier ASN
AI appelee: true
plan AI brut:
```json
{
  "route": "generic_schema_query",
  "query_id": null,
  "database": null,
  "table": null,
  "select": [],
  "filters": [],
  "requested_fields": [],
  "group_by": [],
  "aggregations": [],
  "distinct": false,
  "order_by": [],
  "page_size": 1,
  "language": "fr",
  "entity": "asn",
  "confidence": 0.95,
  "needs_clarification": false,
  "clarification_question": null,
  "temporal_scope": "latest",
  "temporal_basis": "default",
  "cardinality": "single",
  "requested_limit": 1,
  "pagination_enabled": false
}
```
entite: asn
singular_or_plural: single
temporal_basis: default
table: ASN_History
order_by: [{"column": "CreatedAt", "direction": "DESC"}, {"column": "Id", "direction": "DESC"}]
limit: 1
returned_rows: 1
pagination_enabled: false
reponse Telegram:
```text
🚚 ASN / Livraison

1. ID : 843
   Document : NG0002072
   Status : Saved
   Fichier : ASN GM BOWLING GREEN NG0002072.xml
   Exporté par : CSEDANO
   Date création : 2026-07-02 14:33:20
   Client : GM PERFORMANCE BUILD CENT
   Fournisseur : CWH inc
   Livraison : 2026-07-02
   Référence : 4D1N000J
   Transporteur : INNOVATIVE LOGISTICS GROUP
   Article : 12711824 / ClientPart : 000049474
   Quantité livrée : 60
   Taille : (NULL dans SQL)

Source : dbo.ASN_History
```
PASS/FAIL: PASS

## 4. latest_transfer: PASS

message original: Donne le dernier transfert
AI appelee: true
plan AI brut:
```json
{
  "route": "generic_schema_query",
  "query_id": null,
  "database": null,
  "table": null,
  "select": [],
  "filters": [],
  "requested_fields": [],
  "group_by": [],
  "aggregations": [],
  "distinct": false,
  "order_by": [],
  "page_size": 1,
  "language": "fr",
  "entity": "transfer",
  "confidence": 0.95,
  "needs_clarification": false,
  "clarification_question": null,
  "temporal_scope": "latest",
  "temporal_basis": "default",
  "cardinality": "single",
  "requested_limit": 1,
  "pagination_enabled": false
}
```
entite: transfer
singular_or_plural: single
temporal_basis: default
table: historique_trensfert
order_by: [{"column": "date_transfert", "direction": "DESC"}, {"column": "id", "direction": "DESC"}]
limit: 1
returned_rows: 1
pagination_enabled: false
reponse Telegram:
```text
📦 Historique transfert

1. ID : 37756
   Magasin : NG2   
   Article : 313107A
   De : WIREYAZ
   Vers : AZREC1
   Quantité : 3025
   Lot :  
   Date : 2026-07-03 03:06:30

Source : dbo.historique_trensfert
```
PASS/FAIL: PASS

## 5. latest_palettes_plural: PASS

message original: Donne les dernières palettes
AI appelee: true
plan AI brut:
```json
{
  "route": "generic_schema_query",
  "query_id": null,
  "database": null,
  "table": null,
  "select": [],
  "filters": [],
  "requested_fields": [],
  "group_by": [],
  "aggregations": [],
  "distinct": false,
  "order_by": [],
  "page_size": 5,
  "language": "fr",
  "entity": "palette",
  "confidence": 0.95,
  "needs_clarification": false,
  "clarification_question": null,
  "temporal_scope": "latest",
  "temporal_basis": "default",
  "cardinality": "multiple",
  "requested_limit": 5,
  "pagination_enabled": false
}
```
entite: palette
singular_or_plural: multiple
temporal_basis: default
table: Palettes
order_by: [{"column": "DateCreation", "direction": "DESC"}, {"column": "Id", "direction": "DESC"}]
limit: 5
returned_rows: 5
pagination_enabled: false
reponse Telegram:
```text
📦 Palettes trouvées

1. Palette : 260700121
   Articles : 000049331E
   Description : 12692005
   Lot : 260700121
   Commande : NG0002088
   Quantité : 42
   Cartons : 0 / 6
   Poids : 4
   Ligne : 1
   Status1 : undefined
   Status2 : undefined
   Status3 : undefined
   Statut : En cours
   Type : CWMS
   Client : 51160
   Ligne article : 1
   Date création : 2026-07-02 12:15:42
   Date modification : 2026-07-02 12:15:42
   Date scan : 2026-07-02 12:15:42

2. Palette : 260700120
   Articles : 000049331E
   Description : 12692005
   Lot : 260700120
   Commande : NG0002088
   Quantité : 42
   Cartons : 0 / 6
   Poids : 4
   Ligne : 1
   Status1 : undefined
   Status2 : undefined
   Status3 : undefined
   Statut : En cours
   Type : CWMS
   Client : 51160
   Ligne article : 1
   Date création : 2026-07-02 12:15:40
   Date modification : 2026-07-02 12:15:40
   Date scan : 2026-07-02 12:15:40

3. Palette : 260700119
   Articles : 000049331E
   Description : 12692005
   Lot : 260700119
   Commande : NG0002088
   Quantité : 42
   Cartons : 0 / 6
   Poids : 4
   Ligne : 1
   Status1 : undefined
   Status2 : undefined
   Status3 : undefined
   Statut : En cours
   Type : CWMS
   Client : 51160
   Ligne article : 1
   Date création : 2026-07-02 12:15:40
   Date modification : 2026-07-02 12:15:40
   Date scan : 2026-07-02 12:15:40

4. Palette : 260700118
   Articles : 000049603E
   Description : F0014763402
   Lot : 606072422
   Commande : ng0002083
   Quantité : 24
   Cartons : 1 / 1
   Poids : 2
   Ligne : T-61
   Status1 : CWMS
   Status2 : 0
   Status3 : 0
   Statut : Terminé
   
```
PASS/FAIL: PASS

## 6. latest_3_labels: PASS

message original: Donne les 3 dernières étiquettes
AI appelee: true
plan AI brut:
```json
{
  "route": "generic_schema_query",
  "query_id": null,
  "database": null,
  "table": null,
  "select": [],
  "filters": [],
  "requested_fields": [],
  "group_by": [],
  "aggregations": [],
  "distinct": false,
  "order_by": [],
  "page_size": 3,
  "language": "fr",
  "entity": "label",
  "confidence": 0.95,
  "needs_clarification": false,
  "clarification_question": null,
  "temporal_scope": "latest",
  "temporal_basis": "default",
  "cardinality": "multiple",
  "requested_limit": 3,
  "pagination_enabled": false
}
```
entite: label
singular_or_plural: multiple
temporal_basis: default
table: Label
order_by: [{"column": "CreatedDate", "direction": "DESC"}, {"column": "IdEdi", "direction": "DESC"}]
limit: 3
returned_rows: 3
pagination_enabled: false
reponse Telegram:
```text
🏷️ Étiquettes trouvées

1. PartNumber : 12692005
   SupplierPN : 049331E
   SerialNumber : 12692005
   Description : 12692005.001 L84/L87 W&S CHMLN
   Quantité : 6
   LicensePlate : UN000782857
   StorageBin : A5-00-0210
   Date : 2026-07-03 02:15:40

2. PartNumber : 12692005
   SupplierPN : 049331E
   SerialNumber : 12692005
   Description : 12692005.001 L84/L87 W&S CHMLN
   Quantité : 6
   LicensePlate : UN000782857
   StorageBin : A5-00-0210
   Date : 2026-07-03 02:15:40

3. PartNumber : 12692005
   SupplierPN : 049331E
   SerialNumber : 12692005
   Description : 12692005.001 L84/L87 W&S CHMLN
   Quantité : 6
   LicensePlate : UN000782857
   StorageBin : A5-00-0210
   Date : 2026-07-03 02:15:40

Source : dbo.Label
```
PASS/FAIL: PASS

## 7. latest_palette_scanned: PASS

message original: Donne la dernière palette scannée
AI appelee: true
plan AI brut:
```json
{
  "route": "generic_schema_query",
  "query_id": null,
  "database": null,
  "table": null,
  "select": [],
  "filters": [],
  "requested_fields": [],
  "group_by": [],
  "aggregations": [],
  "distinct": false,
  "order_by": [],
  "page_size": 1,
  "language": "fr",
  "entity": "palette",
  "confidence": 0.95,
  "needs_clarification": false,
  "clarification_question": null,
  "temporal_scope": "latest",
  "temporal_basis": "scanned",
  "cardinality": "single",
  "requested_limit": 1,
  "pagination_enabled": false
}
```
entite: palette
singular_or_plural: single
temporal_basis: scanned
table: Palettes
order_by: [{"column": "DateScan", "direction": "DESC"}, {"column": "Id", "direction": "DESC"}]
limit: 1
returned_rows: 1
pagination_enabled: false
reponse Telegram:
```text
📦 Palettes trouvées

1. Palette : 260700121
   Articles : 000049331E
   Description : 12692005
   Lot : 260700121
   Commande : NG0002088
   Quantité : 42
   Cartons : 0 / 6
   Poids : 4
   Ligne : 1
   Status1 : undefined
   Status2 : undefined
   Status3 : undefined
   Statut : En cours
   Type : CWMS
   Client : 51160
   Ligne article : 1
   Date création : 2026-07-02 12:15:42
   Date modification : 2026-07-02 12:15:42
   Date scan : 2026-07-02 12:15:42

Source : dbo.Palettes
```
PASS/FAIL: PASS

## 8. latest_palette_modified: PASS

message original: Donne la dernière palette modifiée
AI appelee: true
plan AI brut:
```json
{
  "route": "generic_schema_query",
  "query_id": null,
  "database": null,
  "table": null,
  "select": [],
  "filters": [],
  "requested_fields": [],
  "group_by": [],
  "aggregations": [],
  "distinct": false,
  "order_by": [],
  "page_size": 1,
  "language": "fr",
  "entity": "palette",
  "confidence": 0.95,
  "needs_clarification": false,
  "clarification_question": null,
  "temporal_scope": "latest",
  "temporal_basis": "modified",
  "cardinality": "single",
  "requested_limit": 1,
  "pagination_enabled": false
}
```
entite: palette
singular_or_plural: single
temporal_basis: modified
table: Palettes
order_by: [{"column": "DateModification", "direction": "DESC"}, {"column": "Id", "direction": "DESC"}]
limit: 1
returned_rows: 1
pagination_enabled: false
reponse Telegram:
```text
📦 Palettes trouvées

1. Palette : 260700121
   Articles : 000049331E
   Description : 12692005
   Lot : 260700121
   Commande : NG0002088
   Quantité : 42
   Cartons : 0 / 6
   Poids : 4
   Ligne : 1
   Status1 : undefined
   Status2 : undefined
   Status3 : undefined
   Statut : En cours
   Type : CWMS
   Client : 51160
   Ligne article : 1
   Date création : 2026-07-02 12:15:42
   Date modification : 2026-07-02 12:15:42
   Date scan : 2026-07-02 12:15:42

Source : dbo.Palettes
```
PASS/FAIL: PASS

## 9. latest_command: PASS

message original: Donne la dernière commande
AI appelee: true
plan AI brut:
```json
{
  "route": "generic_schema_query",
  "query_id": null,
  "database": null,
  "table": null,
  "select": [],
  "filters": [],
  "requested_fields": [],
  "group_by": [],
  "aggregations": [],
  "distinct": false,
  "order_by": [],
  "page_size": 1,
  "language": "fr",
  "entity": "commande",
  "confidence": 0.95,
  "needs_clarification": false,
  "clarification_question": null,
  "temporal_scope": "latest",
  "temporal_basis": "default",
  "cardinality": "single",
  "requested_limit": 1,
  "pagination_enabled": false
}
```
entite: commande
singular_or_plural: single
temporal_basis: default
table: Palettes
order_by: [{"column": "MAX(DateCreation)", "direction": "DESC"}]
limit: 1
returned_rows: 1
pagination_enabled: false
reponse Telegram:
```text
📦 Dernière commande

1. Commande : NG0002088
   Dernière date : 2026-07-02 12:15:42

Source : dbo.Palettes
```
PASS/FAIL: PASS

## 10. latest_ambiguous_no_context: PASS

message original: Donne la dernière
AI appelee: true
plan AI brut:
```json
{
  "route": "clarification",
  "query_id": null,
  "database": null,
  "table": null,
  "select": [],
  "filters": [],
  "requested_fields": [],
  "group_by": [],
  "aggregations": [],
  "distinct": false,
  "order_by": [],
  "page_size": 5,
  "language": "fr",
  "entity": null,
  "confidence": 0.4,
  "needs_clarification": true,
  "clarification_question": "Vous voulez la dernière palette, la dernière étiquette, le dernier ASN ou le dernier transfert ?",
  "temporal_scope": "latest",
  "temporal_basis": "default",
  "cardinality": "multiple",
  "requested_limit": 5,
  "pagination_enabled": true
}
```
entite: None
singular_or_plural: multiple
temporal_basis: default
table: None
order_by: []
limit: 5
returned_rows: 0
pagination_enabled: true
reponse Telegram:
```text
Vous voulez la dernière palette, la dernière étiquette, le dernier ASN ou le dernier transfert ?
```
PASS/FAIL: PASS
