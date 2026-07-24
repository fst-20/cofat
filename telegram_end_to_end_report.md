# Telegram End To End Report

Verdict: PASS

## update_id 1001 - queue_order 1
message: DONNER USERNAME DE ASN GM FIN.xlsx1249.xml
route: generic_schema_query
table: ASN_History
expected_render_columns: []
selected_columns: []
missing_columns: []
null_columns: []
empty_columns: []
rendered_dash_fields: []
renderer_sql_parity: True
generated_sql: 
sql_parameters: []
returned_rows: 1
sql_response_parity: True
forbidden_extra_fields: []
stale_slots: []
final_telegram_response:
```text
Analyse XML ASN
J’ai trouvé 1 ASN.
Voici les 1 à 1.

1.
- UserName : MSLAVINSKI

Source : dbo.ASN_History
```

## update_id 1002 - queue_order 2
message: Quel est le transporteur de ce fichier XML ?
route: generic_schema_query
table: ASN_History
expected_render_columns: ["CarrierName"]
selected_columns: ["CarrierName"]
missing_columns: []
null_columns: []
empty_columns: []
rendered_dash_fields: []
renderer_sql_parity: True
generated_sql: 
sql_parameters: []
returned_rows: 1
sql_response_parity: True
forbidden_extra_fields: []
stale_slots: []
final_telegram_response:
```text
Analyse XML ASN
J’ai trouvé 1 ASN.
Voici les 1 à 1.

1.
- CarrierName : ILG

Source : dbo.ASN_History
```

## update_id 2001 - queue_order 3
message: commande NG0000266
route: generic_schema_query
table: Palettes
expected_render_columns: []
selected_columns: []
missing_columns: []
null_columns: []
empty_columns: []
rendered_dash_fields: []
renderer_sql_parity: True
generated_sql: 
sql_parameters: []
returned_rows: 5
sql_response_parity: True
forbidden_extra_fields: []
stale_slots: []
final_telegram_response:
```text
J’ai trouvé 37 palettes.
Voici les 1 à 5.

📦 Palettes trouvées

1. Palette : 260100001
   Articles : 000049543A
   Description : 12722039
   Lot : 601000960
   Commande : NG0000266
   Quantité : 70
   Cartons : 1 / 18
   Poids : 3
   Ligne : T-1
   Status1 : CWMS
   Status2 : 0
   Status3 : 0
   Statut : Terminé
   Type : SN 
   Client : 51160
   Ligne article : 4
   Date création : 2026-01-29 18:17:30
   Date modification : 2026-01-29 18:17:30
   Date scan : 2026-01-29 18:18:00

2. Palette : 260100001
   Articles : 000049543A
   Description : 12722039
   Lot : 601000959
   Commande : NG0000266
   Quantité : 70
   Cartons : 1 / 18
   Poids : 3
   Ligne : T-1
   Status1 : CWMS
   Status2 : 0
   Status3 : 0
   Statut : Terminé
   Type : SN 
   Client : 51160
   Ligne article : 4
   Date création : 2026-01-29 18:17:30
   Date modification : 2026-01-29 18:17:30
   Date scan : 2026-01-29 18:18:00

3. Palette : 260100001
   Articles : 000049543A
   Description : 12722039
   Lot : 601000958
   Commande : NG0000266
   Quantité : 70
   Cartons : 1 / 18
   Poids : 3
   Ligne : T-1
   Status1 : CWMS
   Status2 : 0
   Status3 : 0
   Statut : Terminé
   Type : SN 
   Client : 51160
   Ligne art
```

## update_id 2002 - queue_order 4
message: commande NG0000995
route: generic_schema_query
table: Palettes
expected_render_columns: []
selected_columns: []
missing_columns: []
null_columns: []
empty_columns: []
rendered_dash_fields: []
renderer_sql_parity: True
generated_sql: 
sql_parameters: []
returned_rows: 5
sql_response_parity: True
forbidden_extra_fields: []
stale_slots: []
final_telegram_response:
```text
J’ai trouvé 14 palettes.
Voici les 1 à 5.

📦 Palettes trouvées

1. Palette : 260400054
   Articles : 000049331E
   Description : 12692005
   Lot : 260400054
   Commande : NG0000995
   Quantité : 42
   Cartons : 0 / 6
   Poids : 2
   Ligne : 1
   Status1 : undefined
   Status2 : undefined
   Status3 : undefined
   Statut : En cours
   Type : CWMS
   Client : 51609
   Ligne article : 1
   Date création : 2026-04-01 13:25:11
   Date modification : 2026-04-01 13:25:11
   Date scan : 2026-04-01 13:25:11

2. Palette : 260400055
   Articles : 000049331E
   Description : 12692005
   Lot : 260400055
   Commande : NG0000995
   Quantité : 42
   Cartons : 0 / 6
   Poids : 2
   Ligne : 1
   Status1 : undefined
   Status2 : undefined
   Status3 : undefined
   Statut : En cours
   Type : CWMS
   Client : 51609
   Ligne article : 1
   Date création : 2026-04-01 13:25:16
   Date modification : 2026-04-01 13:25:16
   Date scan : 2026-04-01 13:25:16

3. Palette : 260400056
   Articles : 000049331E
   Description : 12692005
   Lot : 260400056
   Commande : NG0000995
   Quantité : 42
   Cartons : 0 / 6
   Poids : 2
   Ligne : 1
   Status1 : undefined
   Status2 : undefined
   Status3 : undefined
   Sta
```

## update_id 3001 - queue_order 5
message: palette 260100012
route: generic_schema_query
table: Palettes
expected_render_columns: []
selected_columns: []
missing_columns: []
null_columns: []
empty_columns: []
rendered_dash_fields: []
renderer_sql_parity: True
generated_sql: 
sql_parameters: []
returned_rows: 5
sql_response_parity: True
forbidden_extra_fields: []
stale_slots: []
final_telegram_response:
```text
J’ai trouvé 18 palettes.
Voici les 1 à 5.

📦 Palettes trouvées

1. Palette : 260100012
   Articles : 000049544F
   Description : 1098096003
   Lot : 601004244
   Commande : NG0000282
   Quantité : 20
   Cartons : 1 / 18
   Poids : 1
   Ligne : T-7
   Status1 : CWMS
   Status2 : 0
   Status3 : 0
   Statut : Terminé
   Type : SN 
   Client : 068
   Ligne article : 1
   Date création : 2026-01-31 15:55:33
   Date modification : 2026-01-31 15:55:33
   Date scan : 2026-01-31 15:56:02

2. Palette : 260100012
   Articles : 000049544F
   Description : 1098096003
   Lot : 601004243
   Commande : NG0000282
   Quantité : 20
   Cartons : 1 / 18
   Poids : 1
   Ligne : T-7
   Status1 : CWMS
   Status2 : 0
   Status3 : 0
   Statut : Terminé
   Type : SN 
   Client : 068
   Ligne article : 1
   Date création : 2026-01-31 15:55:33
   Date modification : 2026-01-31 15:55:33
   Date scan : 2026-01-31 15:56:02

3. Palette : 260100012
   Articles : 000049544F
   Description : 1098096003
   Lot : 601004242
   Commande : NG0000282
   Quantité : 20
   Cartons : 1 / 18
   Poids : 1
   Ligne : T-7
   Status1 : CWMS
   Status2 : 0
   Status3 : 0
   Statut : Terminé
   Type : SN 
   Client : 068
   Ligne art
```

## update_id 3002 - queue_order 6
message: ASN GM SILAO NG0000993.xml
route: generic_schema_query
table: ASN_History
expected_render_columns: []
selected_columns: []
missing_columns: []
null_columns: []
empty_columns: []
rendered_dash_fields: []
renderer_sql_parity: True
generated_sql: 
sql_parameters: []
returned_rows: 1
sql_response_parity: True
forbidden_extra_fields: []
stale_slots: []
final_telegram_response:
```text
Analyse XML ASN
J’ai trouvé 1 ASN.
Voici les 1 à 1.

🚚 ASN / Livraison

1. ID : 5
   Document : NG0000993
   Status : Saved
   Fichier : ASN GM SILAO NG0000993.xml
   Exporté par : CSEDANO
   Date création : 2026-04-01 13:46:34
   Client : GM DM SILAO ENGINE
   Fournisseur : CWH inc
   Livraison : 2026-04-01
   Référence : 4D1R000F
   Transporteur : Bony Transportation Inc
   Article : 12749978 / ClientPart : 000049672
   Quantité livrée : 3888
   Taille : (NULL dans SQL)

Source : dbo.ASN_History
```
