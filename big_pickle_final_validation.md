# Big Pickle Final Validation

Verdict: PASS
Passed: 9/9
Mode: deterministic Big Pickle JSON + real SQL execution

## palette_typo_number: PASS
message_original: DONNER DES INFORMATION SUR LA NUMERO DE PALLTTE260100001
message_normalized: DONNER DES INFORMATION SUR LA NUMERO DE PALLTTE 260100001
count_sql: SELECT COUNT(1) AS total FROM [CWMS_MP].[dbo].[Palettes] WHERE LTRIM(RTRIM(CAST([NumeroPalette] AS NVARCHAR(4000)))) = ?
data_sql: SELECT TOP (5) [NumeroPalette], [NumeroCommande], [Article], [QuantiteTotale], [Statut], [DateCreation] FROM [CWMS_MP].[dbo].[Palettes] WHERE LTRIM(RTRIM(CAST([NumeroPalette] AS NVARCHAR(4000)))) = ? ORDER BY [Id]
params: ["260100001"]
real_count: 18
telegram_response:
```text
J’ai trouvé 18 palettes.
Voici les 1 à 5.

1.
- NumeroPalette : 260100001
- NumeroCommande : NG0000266
- Article :          000049543A
- QuantiteTotale : 70
- Statut : Terminé
- DateCreation : 2026-01-29 18:17:30

2.
- NumeroPalette : 260100001
- NumeroCommande : NG0000266
- Article :          000049543A
- QuantiteTotale : 70
- Statut : Terminé
- DateCreation : 2026-01-29 18:17:30

3.
- NumeroPalette : 260100001
- NumeroCommande : NG0000266
- Article :          000049543A
- QuantiteTotale : 70
- Statut : Terminé
- DateCreation : 2026-01-29 18:17:30

4.
- NumeroPalette : 260100001
- NumeroCommande : NG0000266
- Article :          000049543A
- QuantiteTotale : 70
- Statut : Terminé
- DateCreation : 2026-01-29 18:17:30

5.
- NumeroPalette : 260100001
- NumeroCommande : NG0000266
- Article :          000049543A
- QuantiteTotale : 70
- Statut : Terminé
- DateCreation : 2026-01-29 18:17:30
```

## sav_en_cours_qte_gt_45: PASS
message_original: Donne les palettes SAV en cours dont QuantiteTotale dépasse 45
message_normalized: Donne les palettes SAV en cours dont QuantiteTotale dépasse 45
count_sql: SELECT COUNT(1) AS total FROM [CWMS_MP].[dbo].[Palettes] WHERE CAST([LigneCommande] AS NVARCHAR(4000)) LIKE ? AND LTRIM(RTRIM(CAST([Statut] AS NVARCHAR(4000)))) = ? AND CASE WHEN ISNUMERIC(NULLIF(LTRIM(RTRIM(CAST([QuantiteTotale] AS NVARCHAR(4000)))), '')) = 1 THEN CONVERT(decimal(38,10), NULLIF(LTRIM(RTRIM(CAST([QuantiteTotale] AS NVARCHAR(4000)))), '')) END > ?
data_sql: SELECT TOP (5) [NumeroPalette], [LigneCommande], [QuantiteTotale], [Statut], [DateCreation] FROM [CWMS_MP].[dbo].[Palettes] WHERE CAST([LigneCommande] AS NVARCHAR(4000)) LIKE ? AND LTRIM(RTRIM(CAST([Statut] AS NVARCHAR(4000)))) = ? AND CASE WHEN ISNUMERIC(NULLIF(LTRIM(RTRIM(CAST([QuantiteTotale] AS NVARCHAR(4000)))), '')) = 1 THEN CONVERT(decimal(38,10), NULLIF(LTRIM(RTRIM(CAST([QuantiteTotale] AS NVARCHAR(4000)))), '')) END > ? ORDER BY [DateCreation] DESC, [Id] DESC
params: ["T-%", "En cours", "45"]
real_count: 0
telegram_response:
```text
J’ai trouvé 0 résultat avec les filtres demandés.
```

## palette_fields_modified_march: PASS
message_original: Donne uniquement NumeroPalette et DateModification des palettes modifiées entre le 1er et le 31 mars 2026
message_normalized: Donne uniquement NumeroPalette et DateModification des palettes modifiées entre le 1er et le 31 mars 2026
count_sql: SELECT COUNT(1) AS total FROM [CWMS_MP].[dbo].[Palettes] WHERE [DateModification] >= CONVERT(datetime2(7), ?) AND [DateModification] < CONVERT(datetime2(7), ?)
data_sql: SELECT TOP (5) [NumeroPalette], [DateModification] FROM [CWMS_MP].[dbo].[Palettes] WHERE [DateModification] >= CONVERT(datetime2(7), ?) AND [DateModification] < CONVERT(datetime2(7), ?) ORDER BY [DateModification] DESC, [Id] DESC
params: ["2026-03-01 00:00:00", "2026-04-01 00:00:00"]
real_count: 5877
telegram_response:
```text
J’ai trouvé 5877 palettes.
Voici les 1 à 5.

1.
- NumeroPalette : 260302177
- DateModification : 2026-03-31 15:04:03

2.
- NumeroPalette : 260302176
- DateModification : 2026-03-31 15:03:46

3.
- NumeroPalette : 260302175
- DateModification : 2026-03-31 15:03:26

4.
- NumeroPalette : 260302174
- DateModification : 2026-03-31 14:21:25

5.
- NumeroPalette : 260302173
- DateModification : 2026-03-31 14:21:23
```

## derja_avg_label_storage_prefix: PASS
message_original: 9adech moyenne QuantityValue mta3 les labels ili StorageLocation tebda b X
message_normalized: 9adech moyenne QuantityValue mta3 les labels ili StorageLocation tebda b X
count_sql: SELECT AVG(CASE WHEN ISNUMERIC(NULLIF(LTRIM(RTRIM(CAST([QuantityValue] AS NVARCHAR(4000)))), '')) = 1 THEN CONVERT(decimal(38,10), NULLIF(LTRIM(RTRIM(CAST([QuantityValue] AS NVARCHAR(4000)))), '')) END) AS total FROM [CWMS_MP].[dbo].[Label] WHERE CAST([StorageLocation] AS NVARCHAR(4000)) LIKE ?
data_sql: None
params: ["X%"]
real_count: 1
telegram_response:
```text
Moyenne : 15.9588355988
```

## arabic_last_4_transfers_ng2_june: PASS
message_original: أعطني آخر 4 تحويلات من المخزن NG2 خلال شهر يونيو 2026
message_normalized: أعطني آخر 4 تحويلات من المخزن NG2 خلال شهر يونيو 2026
count_sql: SELECT COUNT(1) AS total FROM [CWMS_MP].[dbo].[historique_trensfert] WHERE LTRIM(RTRIM(CAST([cwar] AS NVARCHAR(4000)))) = ? AND [date_transfert] >= CONVERT(datetime2(7), ?) AND [date_transfert] < CONVERT(datetime2(7), ?)
data_sql: SELECT TOP (4) [id], [cwar], [item], [locaFrom], [locaTo], [qtyToMove], [date_transfert] FROM [CWMS_MP].[dbo].[historique_trensfert] WHERE LTRIM(RTRIM(CAST([cwar] AS NVARCHAR(4000)))) = ? AND [date_transfert] >= CONVERT(datetime2(7), ?) AND [date_transfert] < CONVERT(datetime2(7), ?) ORDER BY [date_transfert] DESC, [id] DESC
params: ["NG2", "2026-06-01 00:00:00", "2026-07-01 00:00:00"]
real_count: 7707
telegram_response:
```text
J’ai trouvé 7707 transferts.
Voici les 1 à 4.

1.
- id : 37076
- cwar : NG2   
- item : 308620
- locaFrom : 65000
- locaTo : AZREC3
- qtyToMove : 45000
- date_transfert : 2026-06-30 23:54:24

2.
- id : 37075
- cwar : NG2   
- item : 311356
- locaFrom : RL03B
- locaTo : WIP
- qtyToMove : 2000
- date_transfert : 2026-06-30 23:35:30

3.
- id : 37074
- cwar : NG2   
- item : 312276
- locaFrom : RG03B
- locaTo : AZREC3
- qtyToMove : 30000
- date_transfert : 2026-06-30 23:31:41

4.
- id : 37073
- cwar : NG2   
- item : 000311054
- locaFrom : RN05C
- locaTo : AZREC3
- qtyToMove : 40000
- date_transfert : 2026-06-30 23:28:08
```

## asn_distinct_carriers_april: PASS
message_original: Combien de transporteurs différents ont été utilisés dans les ASN créés en avril 2026 ?
message_normalized: Combien de transporteurs différents ont été utilisés dans les ASN créés en avril 2026 ?
count_sql: SELECT COUNT(DISTINCT NULLIF(LTRIM(RTRIM(CAST(REPLACE(REPLACE(CAST([XmlContent] AS NVARCHAR(MAX)), 'encoding="utf-8"', ''), 'encoding="UTF-8"', '') AS XML).value('(//CarrierName/text())[1]', 'nvarchar(4000)'))), '')) AS total FROM [EDI_CWH_NOG].[dbo].[ASN_History] WHERE [CreatedAt] >= CONVERT(datetime2(7), ?) AND [CreatedAt] < CONVERT(datetime2(7), ?)
data_sql: None
params: ["2026-04-01 00:00:00", "2026-05-01 00:00:00"]
real_count: 29
telegram_response:
```text
Nombre : 29
```

## asn_carrier_transportation_qty_gt_500: PASS
message_original: Donne les ASN dont CarrierName contient Transportation et DeliveredQuantity dépasse 500
message_normalized: Donne les ASN dont CarrierName contient Transportation et DeliveredQuantity dépasse 500
count_sql: SELECT COUNT(1) AS total FROM [EDI_CWH_NOG].[dbo].[ASN_History] WHERE CAST(REPLACE(REPLACE(CAST([XmlContent] AS NVARCHAR(MAX)), 'encoding="utf-8"', ''), 'encoding="UTF-8"', '') AS XML).value('(//CarrierName/text())[1]', 'nvarchar(4000)') LIKE ? AND CONVERT(decimal(38,10), NULLIF(LTRIM(RTRIM(CAST(REPLACE(REPLACE(CAST([XmlContent] AS NVARCHAR(MAX)), 'encoding="utf-8"', ''), 'encoding="UTF-8"', '') AS XML).value('(//DeliveredQuantity/text())[1]', 'nvarchar(100)'))), '')) > ?
data_sql: SELECT TOP (5) [Id], [FileName], [DocumentNumber], [Status], [UserName], [CreatedAt], [XmlContent] FROM [EDI_CWH_NOG].[dbo].[ASN_History] WHERE CAST(REPLACE(REPLACE(CAST([XmlContent] AS NVARCHAR(MAX)), 'encoding="utf-8"', ''), 'encoding="UTF-8"', '') AS XML).value('(//CarrierName/text())[1]', 'nvarchar(4000)') LIKE ? AND CONVERT(decimal(38,10), NULLIF(LTRIM(RTRIM(CAST(REPLACE(REPLACE(CAST([XmlContent] AS NVARCHAR(MAX)), 'encoding="utf-8"', ''), 'encoding="UTF-8"', '') AS XML).value('(//DeliveredQuantity/text())[1]', 'nvarchar(100)'))), '')) > ? ORDER BY [CreatedAt] DESC, [Id] DESC
params: ["%Transportation%", "500"]
real_count: 15
telegram_response:
```text
J’ai trouvé 15 ASN.
Voici les 1 à 5.

1.
- FileName : ASN GM FIN.xlsx2050.xml
- DocumentNumber : NG0002050
- CarrierName : VLA Transportation Co
- DeliveredQuantity : 1008
- CreatedAt : 2026-06-30 08:59:59

2.
- FileName : ASN NG0001894 PHOENIX.xml
- DocumentNumber : NG0001894
- CarrierName : AAA COOPER TRANSPORTATION
- DeliveredQuantity : 1560
- CreatedAt : 2026-06-18 09:55:37

3.
- FileName : ASN GM FIN.xlsx1911.xml
- DocumentNumber : NG0001911
- CarrierName : Bony Transportation Inc
- DeliveredQuantity : 1512
- CreatedAt : 2026-06-17 12:58:12

4.
- FileName : ASN GM FIN.xlsx1903.xml
- DocumentNumber : NG0001903
- CarrierName : Bony Transportation Inc
- DeliveredQuantity : 1764
- CreatedAt : 2026-06-16 11:56:33

5.
- FileName : ASN GM FIN.xlsx1854.xml
- DocumentNumber : NG0001854
- CarrierName : Bony Transportation Inc
- DeliveredQuantity : 1260
- CreatedAt : 2026-06-11 11:39:28
```

## asn_customer_context_then_user: PASS
message_original: Donne les ASN dont CustomerName contient GM Puis : Seulement ceux exportés par CSEDANO
message_normalized: Donne les ASN dont CustomerName contient GM Puis : Seulement ceux exportés par CSEDANO
count_sql: SELECT COUNT(1) AS total FROM [EDI_CWH_NOG].[dbo].[ASN_History] WHERE CAST(REPLACE(REPLACE(CAST([XmlContent] AS NVARCHAR(MAX)), 'encoding="utf-8"', ''), 'encoding="UTF-8"', '') AS XML).value('(//CustomerName/text())[1]', 'nvarchar(4000)') LIKE ? AND LTRIM(RTRIM(CAST([UserName] AS NVARCHAR(4000)))) = ?
data_sql: SELECT TOP (5) [Id], [FileName], [DocumentNumber], [UserName], [CreatedAt], [XmlContent] FROM [EDI_CWH_NOG].[dbo].[ASN_History] WHERE CAST(REPLACE(REPLACE(CAST([XmlContent] AS NVARCHAR(MAX)), 'encoding="utf-8"', ''), 'encoding="UTF-8"', '') AS XML).value('(//CustomerName/text())[1]', 'nvarchar(4000)') LIKE ? AND LTRIM(RTRIM(CAST([UserName] AS NVARCHAR(4000)))) = ? ORDER BY [CreatedAt] DESC, [Id] DESC
params: ["%GM%", "CSEDANO"]
real_count: 277
telegram_response:
```text
J’ai trouvé 277 ASN.
Voici les 1 à 5.

1.
- FileName : ASN GM BOWLING GREEN NG0002072.xml
- DocumentNumber : NG0002072
- CustomerName : GM PERFORMANCE BUILD CENT
- UserName : CSEDANO
- CreatedAt : 2026-07-02 14:33:20

2.
- FileName : ASN GM BOWLING GREEN NG0002072.xml
- DocumentNumber : NG0002072
- CustomerName : GM PERFORMANCE BUILD CENT
- UserName : CSEDANO
- CreatedAt : 2026-07-02 14:23:13

3.
- FileName : ASN GM SILAO NG0002087.xml
- DocumentNumber : NG0002087
- CustomerName : GM DM SILAO ENGINE
- UserName : CSEDANO
- CreatedAt : 2026-07-02 14:04:09

4.
- FileName : ASN GM SILAO NG0002075.xml
- DocumentNumber : NG0002075
- CustomerName : GM DM SILAO ENGINE
- UserName : CSEDANO
- CreatedAt : 2026-07-02 14:03:55

5.
- FileName : ASN GM SILAO NG0002074.xml
- DocumentNumber : NG0002074
- CustomerName : GM DM SILAO ENGINE
- UserName : CSEDANO
- CreatedAt : 2026-07-02 14:03:45
```

## procedure_licenseplate_empty: PASS
message_original: Quelle procédure suivre si LicensePlateValue est vide ?
message_normalized: Quelle procédure suivre si LicensePlateValue est vide ?
count_sql: None
data_sql: None
params: []
real_count: 0
telegram_response:
```text
📘 Procédure COFAT (cwh_linq.md)

# CWH-LINQ / API COFAT
Dans ce projet, la base SQL COFAT reste en lecture seule. Le bot ne doit pas écrire directement dans SQL Server.
La couche API sert à :
- lire les rôles depuis dbo.Roles ;
- vérifier les informations de palettes, labels, ASN et DELFOR ;
- calculer les statistiques ;
- détecter les anomalies ;
- envoyer des réponses simples dans Telegram.
En production, il suffit de changer les informations de connexion SQL ou l'URL API dans n8n INIT CONFIG.
```
