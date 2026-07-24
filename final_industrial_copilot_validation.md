# Final Industrial Copilot Validation

Verdict: PASS
Passed: 12/12
Average response seconds: 10.365

## palette_typo: PASS
message original: DONNER DES INFORMATION SUR LA NUMERO DE PALLTTE260100001
message normalisé: DONNER DES INFORMATION SUR LA NUMERO DE PALLTTE 260100001
route: generic_schema_query
tables candidates: ["Palettes", "Label", "historique_trensfert", "historique_trensfert_archive_20260324_125244", "ASN_History", "Roles"]
colonnes envoyées: {}
count_sql: SELECT COUNT(1) AS [total] FROM [CWMS_MP].[dbo].[Palettes] WHERE LTRIM(RTRIM(CAST([NumeroPalette] AS NVARCHAR(4000)))) = ?
count_params: ["260100001"]
data_sql: SELECT TOP (1) [Id], [NumeroPalette], [NumeroLot], [NumeroCommande], [Article], [DescriptionArticle], [CartonsScannes], [TotalCartons], [PoidsTotal], [QuantiteTotale], [LigneCommande], [Status1], [Status2], [Status3], [Statut], [DateCreation], [DateModification], [DateScan], [TypePalette], [CodeCostumer], [LigneArticle] FROM [CWMS_MP].[dbo].[Palettes] WHERE LTRIM(RTRIM(CAST([NumeroPalette] AS NVARCHAR(4000)))) = ?
data_params: ["260100001"]
nombre réel: 18
validation lignes: {"valid": true, "failures": []}
temps: 13.668s
tentatives: 1
fallback_used: false
mock_used: false
réponse Telegram:
```text
J’ai trouvé 1 résultat.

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

Source : dbo.Palettes
```

## palette_qty_gt: PASS
message original: Donne les palettes dont QuantiteTotale est supérieure à 70
message normalisé: Donne les palettes dont QuantiteTotale est supérieure à 70
route: generic_schema_query
tables candidates: ["Palettes"]
colonnes envoyées: {"Palettes": ["QuantiteTotale"]}
count_sql: SELECT COUNT(1) AS [total] FROM [CWMS_MP].[dbo].[Palettes] WHERE CASE WHEN ISNUMERIC(NULLIF(LTRIM(RTRIM(CAST([QuantiteTotale] AS NVARCHAR(4000)))), '')) = 1 THEN CONVERT(decimal(38,10), NULLIF(LTRIM(RTRIM(CAST([QuantiteTotale] AS NVARCHAR(4000)))), '')) END > ?
count_params: [70]
data_sql: SELECT TOP (5) [Id], [NumeroPalette], [NumeroLot], [NumeroCommande], [Article], [DescriptionArticle], [CartonsScannes], [TotalCartons], [PoidsTotal], [QuantiteTotale], [LigneCommande], [Status1], [Status2], [Status3], [Statut], [DateCreation], [DateModification], [DateScan], [TypePalette], [CodeCostumer], [LigneArticle] FROM [CWMS_MP].[dbo].[Palettes] WHERE CASE WHEN ISNUMERIC(NULLIF(LTRIM(RTRIM(CAST([QuantiteTotale] AS NVARCHAR(4000)))), '')) = 1 THEN CONVERT(decimal(38,10), NULLIF(LTRIM(RTRIM(CAST([QuantiteTotale] AS NVARCHAR(4000)))), '')) END > ?
data_params: [70]
nombre réel: 149
validation lignes: {"valid": true, "failures": []}
temps: 6.301s
tentatives: 1
fallback_used: false
mock_used: false
réponse Telegram:
```text
J’ai trouvé 149 palettes.
Voici les 1 à 5.

📦 Palettes trouvées

1. Palette : 260200064
   Articles : 000049537
   Description : 86784908
   Lot : 260200064
   Commande : NG0000294
   Quantité : 975
   Cartons : 0 / 75
   Poids : 14
   Ligne : 1
   Status1 : undefined
   Status2 : undefined
   Status3 : undefined
   Statut : En cours
   Type : CWMS
   Client : 22010
   Ligne article : 1
   Date création : 2026-02-02 18:37:32
   Date modification : 2026-02-02 18:37:32
   Date scan : 2026-02-02 18:38:01

2. Palette : 260201431
   Articles : 000049239
   Description : 68280372AB
   Lot : 602062172
   Commande : NG0000494
   Quantité : 300
   Cartons : 1 / 1
   Poids : 1
   Ligne : T-1
   Status1 : CWMS
   Status2 : 0
   Status3 : 0
   Statut : Terminé
   Type : SN 
   Client : 1261
   Ligne article : 2
   Date création : 2026-02-24 12:15:31
   Date modification : 2026-02-24 12:15:31
   Date scan : 2026-02-24 12:16:07

3. Palette : 260201432
   Articles : 000049125B
   Description : 68266871AB
   Lot : 602062171
   Commande : NG0000494
   Quantité : 80
   Cartons : 1 / 1
   Poids : 1
   Ligne : T-1
   Status1 : CWMS
   Status2 : 0
   Status3 : 0
   Statut : Terminé
   Type : SN 
   Client : 1261
   Ligne article : 1
   Date création : 2026-02-24 12:20:44
   Date modification : 2026-02-24 12:20:44
   Date scan : 2026-02-24 12:21:20

4. Palette : 260201433
   Articles : 000049125B
   Description : 68266871AB
   Lot : 602062170
   Commande : NG0000494
   Quantité : 80
   Cartons : 1 / 1
   Poids : 1
   Ligne : T-2
   Status1 : CWMS
   Status2 : 0
   Status3 : 0
   Statut : Terminé
   Type : SN 
   Client : 1261
   Ligne article : 1
   Date création : 2026-02-24 12:21:07
   Date modification : 2026-02-24 12:21:07
   Date scan : 2026-02-24 12:21:42

5. Palette : 260300111
   Articles : 000049126B
   Description : 68280369AB
   Lot : 603001613
   Commande : NG0000590
   Quantité : 80
   Cartons : 1 / 1
   Poids : 1
   Ligne : T-1
   Status1 : CWMS
   Status2 : 0
   Status3 : 
```

## last_3_date: PASS
message original: Donne les 3 dernières palettes créées le 2 juillet 2026
message normalisé: Donne les 3 dernières palettes créées le 2 juillet 2026
route: generic_schema_query
tables candidates: ["Palettes"]
colonnes envoyées: {}
count_sql: SELECT COUNT(1) AS [total] FROM [CWMS_MP].[dbo].[Palettes] WHERE [DateCreation] >= CONVERT(datetime2(7), ?) AND [DateCreation] < CONVERT(datetime2(7), ?)
count_params: ["2026-07-02 00:00:00", "2026-07-03 00:00:00"]
data_sql: SELECT TOP (3) [Id], [NumeroPalette], [NumeroLot], [NumeroCommande], [Article], [DescriptionArticle], [CartonsScannes], [TotalCartons], [PoidsTotal], [QuantiteTotale], [LigneCommande], [Status1], [Status2], [Status3], [Statut], [DateCreation], [DateModification], [DateScan], [TypePalette], [CodeCostumer], [LigneArticle] FROM [CWMS_MP].[dbo].[Palettes] WHERE [DateCreation] >= CONVERT(datetime2(7), ?) AND [DateCreation] < CONVERT(datetime2(7), ?) ORDER BY [DateCreation] DESC
data_params: ["2026-07-02 00:00:00", "2026-07-03 00:00:00"]
nombre réel: 98
validation lignes: {"valid": true, "failures": []}
temps: 12.853s
tentatives: 1
fallback_used: false
mock_used: false
réponse Telegram:
```text
J’ai trouvé 98 palettes.
Voici les 1 à 3.
Date utilisée : 2026-07-02 00:00:00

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

Source : dbo.Palettes
```

## select_fields_client: PASS
message original: Donne uniquement NumeroPalette, NumeroCommande et QuantiteTotale des palettes du client 1020
message normalisé: Donne uniquement NumeroPalette, NumeroCommande et QuantiteTotale des palettes du client 1020
route: generic_schema_query
tables candidates: ["Palettes"]
colonnes envoyées: {"Palettes": ["NumeroPalette", "NumeroCommande", "QuantiteTotale"]}
count_sql: SELECT COUNT(1) AS [total] FROM [CWMS_MP].[dbo].[Palettes] WHERE LTRIM(RTRIM(CAST([CodeCostumer] AS NVARCHAR(4000)))) = ?
count_params: ["1020"]
data_sql: SELECT TOP (5) [NumeroPalette], [NumeroCommande], [QuantiteTotale], [CodeCostumer] FROM [CWMS_MP].[dbo].[Palettes] WHERE LTRIM(RTRIM(CAST([CodeCostumer] AS NVARCHAR(4000)))) = ? ORDER BY [NumeroPalette]
data_params: ["1020"]
nombre réel: 11849
validation lignes: {"valid": true, "failures": []}
temps: 6.070s
tentatives: 1
fallback_used: false
mock_used: false
réponse Telegram:
```text
J’ai trouvé 11849 palettes.
Voici les 1 à 5.

1.
- NumeroPalette : 260100003
- NumeroCommande : NG0000287
- QuantiteTotale : 60

2.
- NumeroPalette : 260100003
- NumeroCommande : NG0000287
- QuantiteTotale : 60

3.
- NumeroPalette : 260100003
- NumeroCommande : NG0000287
- QuantiteTotale : 60

4.
- NumeroPalette : 260100003
- NumeroCommande : NG0000287
- QuantiteTotale : 60

5.
- NumeroPalette : 260100003
- NumeroCommande : NG0000287
- QuantiteTotale : 60

Source : dbo.Palettes
```

## derja_avg_label: PASS
message original: 9adech moyenne QuantityValue mta3 les labels ili StorageLocation tebda b X ?
message normalisé: 9adech moyenne QuantityValue mta3 les labels ili StorageLocation tebda b X ?
route: generic_schema_query
tables candidates: ["Label", "ASN_History"]
colonnes envoyées: {"Label": ["Quantity", "QuantityValue", "StorageLocation"], "ASN_History": ["Location"]}
count_sql: SELECT COUNT(1) AS [total] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([StorageLocation] AS NVARCHAR(4000)) LIKE ?
count_params: ["X%"]
data_sql: SELECT AVG(CASE WHEN ISNUMERIC(NULLIF(LTRIM(RTRIM(CAST([QuantityValue] AS NVARCHAR(4000)))), '')) = 1 THEN CONVERT(decimal(38,10), NULLIF(LTRIM(RTRIM(CAST([QuantityValue] AS NVARCHAR(4000)))), '')) END) AS [avg_QuantityValue] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([StorageLocation] AS NVARCHAR(4000)) LIKE ?
data_params: ["X%"]
nombre réel: 15596
validation lignes: {"valid": true, "failures": []}
temps: 6.434s
tentatives: 1
fallback_used: false
mock_used: false
réponse Telegram:
```text
J’ai trouvé 15596 enregistrements correspondant aux filtres.
Moyenne QuantityValue : 15.9588355988
avg_QuantityValue : 15.9588355988
```

## sum_sav_client: PASS
message original: Quelle est la quantité totale des palettes SAV du client 1020 ?
message normalisé: Quelle est la quantité totale des palettes SAV du client 1020 ?
route: generic_schema_query
tables candidates: ["Palettes"]
colonnes envoyées: {"Palettes": ["QuantiteTotale"]}
count_sql: SELECT COUNT(1) AS [total] FROM [CWMS_MP].[dbo].[Palettes] WHERE CAST([LigneCommande] AS NVARCHAR(4000)) LIKE ? AND LTRIM(RTRIM(CAST([CodeCostumer] AS NVARCHAR(4000)))) = ?
count_params: ["T-%", "1020"]
data_sql: SELECT SUM(CASE WHEN ISNUMERIC(NULLIF(LTRIM(RTRIM(CAST([QuantiteTotale] AS NVARCHAR(4000)))), '')) = 1 THEN CONVERT(decimal(38,10), NULLIF(LTRIM(RTRIM(CAST([QuantiteTotale] AS NVARCHAR(4000)))), '')) END) AS [sum_QuantiteTotale] FROM [CWMS_MP].[dbo].[Palettes] WHERE CAST([LigneCommande] AS NVARCHAR(4000)) LIKE ? AND LTRIM(RTRIM(CAST([CodeCostumer] AS NVARCHAR(4000)))) = ?
data_params: ["T-%", "1020"]
nombre réel: 11849
validation lignes: {"valid": true, "failures": []}
temps: 47.212s
tentatives: 1
fallback_used: false
mock_used: false
réponse Telegram:
```text
J’ai trouvé 11849 enregistrements correspondant aux filtres.
Quantité totale : 245607
sum_QuantiteTotale : 245607
```

## asn_xml_filters: PASS
message original: Donne les ASN dont CarrierName contient Transportation et DeliveredQuantity dépasse 500
message normalisé: Donne les ASN dont CarrierName contient Transportation et DeliveredQuantity dépasse 500
route: generic_schema_query
tables candidates: ["ASN_History", "Label"]
colonnes envoyées: {"Label": ["Quantity"], "ASN_History": ["CarrierName", "DeliveredQuantity"]}
count_sql: SELECT COUNT(1) AS [total] FROM [EDI_CWH_NOG].[dbo].[ASN_History] WHERE CAST(CAST(REPLACE(REPLACE(CAST([XmlContent] AS NVARCHAR(MAX)), 'encoding="utf-8"', ''), 'encoding="UTF-8"', '') AS XML).value('(//CarrierName/text())[1]', 'nvarchar(4000)') AS NVARCHAR(4000)) LIKE ? AND CASE WHEN ISNUMERIC(NULLIF(LTRIM(RTRIM(CAST(REPLACE(REPLACE(CAST([XmlContent] AS NVARCHAR(MAX)), 'encoding="utf-8"', ''), 'encoding="UTF-8"', '') AS XML).value('(//DeliveredQuantity/text())[1]', 'nvarchar(4000)'))), '')) = 1 THEN CONVERT(decimal(38,10), NULLIF(LTRIM(RTRIM(CAST(REPLACE(REPLACE(CAST([XmlContent] AS NVARCHAR(MAX)), 'encoding="utf-8"', ''), 'encoding="UTF-8"', '') AS XML).value('(//DeliveredQuantity/text())[1]', 'nvarchar(4000)'))), '')) END > ?
count_params: ["%Transportation%", "500"]
data_sql: SELECT TOP (5) [Id], [FileName], [DocumentNumber], [Status], [UserName], [CreatedAt], [FileSize], [XmlContent] FROM [EDI_CWH_NOG].[dbo].[ASN_History] WHERE CAST(CAST(REPLACE(REPLACE(CAST([XmlContent] AS NVARCHAR(MAX)), 'encoding="utf-8"', ''), 'encoding="UTF-8"', '') AS XML).value('(//CarrierName/text())[1]', 'nvarchar(4000)') AS NVARCHAR(4000)) LIKE ? AND CASE WHEN ISNUMERIC(NULLIF(LTRIM(RTRIM(CAST(REPLACE(REPLACE(CAST([XmlContent] AS NVARCHAR(MAX)), 'encoding="utf-8"', ''), 'encoding="UTF-8"', '') AS XML).value('(//DeliveredQuantity/text())[1]', 'nvarchar(4000)'))), '')) = 1 THEN CONVERT(decimal(38,10), NULLIF(LTRIM(RTRIM(CAST(REPLACE(REPLACE(CAST([XmlContent] AS NVARCHAR(MAX)), 'encoding="utf-8"', ''), 'encoding="UTF-8"', '') AS XML).value('(//DeliveredQuantity/text())[1]', 'nvarchar(4000)'))), '')) END > ?
data_params: ["%Transportation%", "500"]
nombre réel: 15
validation lignes: {"valid": true, "failures": []}
temps: 9.338s
tentatives: 1
fallback_used: false
mock_used: false
réponse Telegram:
```text
J’ai trouvé 15 ASN.
Voici les 1 à 5.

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

2. ID : 18
   Document : NG0000994
   Status : Saved
   Fichier : ASN GM FIN.xlsx994.xml
   Exporté par : MSLAVINSKI
   Date création : 2026-04-01 14:52:58
   Client : 4024-ST. CATHERINES
   Fournisseur : CWH inc
   Livraison : 2026-04-01
   Référence : 4D1N0006
   Transporteur : King Air Transportation Inc
   Article : 12692005 / ClientPart : 000049331E
   Quantité livrée : 1764
   Taille : (NULL dans SQL)

3. ID : 25
   Document : NG0001025
   Status : Saved
   Fichier : ASN GM FIN.xlsx1025.xml
   Exporté par : MSLAVINSKI
   Date création : 2026-04-02 14:06:58
   Client : 51609-GMPT SPRING HILL
   Fournisseur : CWH inc
   Livraison : 2026-04-02
   Référence : 4D1N0026
   Transporteur : Bony Transportation Inc
   Article : 12692005 / ClientPart : 000049331E
   Quantité livrée : 1512
   Taille : (NULL dans SQL)

4. ID : 40
   Document : NG0001039
   Status : Saved
   Fichier : ASN GM FIN.xlsx1039.xml
   Exporté par : MSLAVINSKI
   Date création : 2026-04-07 14:22:12
   Client : 51160 - GMPT TONAWANDA
   Fournisseur : CWH inc
   Livraison : 2026-04-07
   Référence : 4D1N0006
   Transporteur : Bony Transportation Inc
   Article : 12692005 / ClientPart : 000049331E
   Quantité livrée : 1008
   Taille : (NULL dans SQL)

5. ID : 136
   Document : NG0001178
   Status : Saved
   Fichier : ASN GM FIN.xlsx1178.xml
   Exporté par : MSLAVINSKI
   Date création : 2026-04-16 15:43:38
   Client : 51160 - GMPT TONAWANDA
   Fournisseur : CWH inc
   Livraison : 2026-04-16
   Référence : 1J4L0-06J
   Transporteur : Bony Transport
```

## asn_context_chain: PASS
message original: Donne les ASN dont CustomerName contient GM
message normalisé: Donne les ASN dont CustomerName contient GM
route: generic_schema_query
tables candidates: ["ASN_History"]
colonnes envoyées: {"ASN_History": ["CustomerName"]}
count_sql: SELECT COUNT(1) AS [total] FROM [EDI_CWH_NOG].[dbo].[ASN_History] WHERE CAST(CAST(REPLACE(REPLACE(CAST([XmlContent] AS NVARCHAR(MAX)), 'encoding="utf-8"', ''), 'encoding="UTF-8"', '') AS XML).value('(//CustomerName/text())[1]', 'nvarchar(4000)') AS NVARCHAR(4000)) LIKE ?
count_params: ["%GM%"]
data_sql: SELECT TOP (5) [Id], [FileName], [DocumentNumber], [Status], [UserName], [CreatedAt], [FileSize], [XmlContent] FROM [EDI_CWH_NOG].[dbo].[ASN_History] WHERE CAST(CAST(REPLACE(REPLACE(CAST([XmlContent] AS NVARCHAR(MAX)), 'encoding="utf-8"', ''), 'encoding="UTF-8"', '') AS XML).value('(//CustomerName/text())[1]', 'nvarchar(4000)') AS NVARCHAR(4000)) LIKE ?
data_params: ["%GM%"]
nombre réel: 558
validation lignes: {"valid": true, "failures": []}
temps: 7.990s
tentatives: 1
fallback_used: false
mock_used: false
réponse Telegram:
```text
J’ai trouvé 558 ASN.
Voici les 1 à 5.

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

2. ID : 6
   Document : NG0000984
   Status : Saved
   Fichier : ASN GM FIN.xlsx984.xml
   Exporté par : MSLAVINSKI
   Date création : 2026-04-01 13:57:33
   Client : 51609-GMPT SPRING HILL
   Fournisseur : CWH inc
   Livraison : 2026-04-01
   Référence : 4D1N000X
   Transporteur : ILG
   Article : 12728151 / ClientPart : 000049567
   Quantité livrée : 3360
   Taille : (NULL dans SQL)

3. ID : 7
   Document : NG0000985
   Status : Saved
   Fichier : ASN GM FIN.xlsx985.xml
   Exporté par : MSLAVINSKI
   Date création : 2026-04-01 13:58:10
   Client : 51160 - GMPT TONAWANDA
   Fournisseur : CWH inc
   Livraison : 2026-04-01
   Référence : 4D1N000X
   Transporteur : ILG
   Article : 12728151 / ClientPart : 000049567
   Quantité livrée : 840
   Taille : (NULL dans SQL)

4. ID : 8
   Document : NG0000977
   Status : Saved
   Fichier : ASN NG0000977 SH.xml
   Exporté par : CBASURTO
   Date création : 2026-04-01 14:07:42
   Client : 51609-GMPT SPRING HILL
   Fournisseur : CWH inc
   Livraison : 2026-04-01
   Référence : 4D1N000W
   Transporteur : INNOVATIVE LOGISTICS GROUP
   Article : 12722045 / ClientPart : 000049552A
   Quantité livrée : 288
   Taille : (NULL dans SQL)

5. ID : 9
   Document : NG0000978
   Status : Saved
   Fichier : ASN NG0000978 SH.xml
   Exporté par : CBASURTO
   Date création : 2026-04-01 14:08:04
   Client : 51609-GMPT SPRING HILL
   Fournisseur : CWH inc
   Livraison : 2026-04-01
   Référence : 4D1N000W
   Transporteur : INNOVATIVE LOGISTICS GROUP
   Article : 12722045 / ClientPart : 00004955
```

message original: Seulement ceux exportés par CSEDANO
message normalisé: Seulement ceux exportés par CSEDANO
route: generic_schema_query
tables candidates: ["ASN_History"]
colonnes envoyées: {}
count_sql: SELECT COUNT(1) AS [total] FROM [EDI_CWH_NOG].[dbo].[ASN_History] WHERE CAST(CAST(REPLACE(REPLACE(CAST([XmlContent] AS NVARCHAR(MAX)), 'encoding="utf-8"', ''), 'encoding="UTF-8"', '') AS XML).value('(//CustomerName/text())[1]', 'nvarchar(4000)') AS NVARCHAR(4000)) LIKE ? AND LTRIM(RTRIM(CAST([UserName] AS NVARCHAR(4000)))) = ?
count_params: ["%GM%", "CSEDANO"]
data_sql: SELECT TOP (5) [Id], [FileName], [DocumentNumber], [Status], [UserName], [CreatedAt], [FileSize], [XmlContent] FROM [EDI_CWH_NOG].[dbo].[ASN_History] WHERE CAST(CAST(REPLACE(REPLACE(CAST([XmlContent] AS NVARCHAR(MAX)), 'encoding="utf-8"', ''), 'encoding="UTF-8"', '') AS XML).value('(//CustomerName/text())[1]', 'nvarchar(4000)') AS NVARCHAR(4000)) LIKE ? AND LTRIM(RTRIM(CAST([UserName] AS NVARCHAR(4000)))) = ?
data_params: ["%GM%", "CSEDANO"]
nombre réel: 277
validation lignes: {"valid": true, "failures": []}
temps: 7.418s
tentatives: 1
fallback_used: false
mock_used: false
réponse Telegram:
```text
J’ai trouvé 277 ASN.
Voici les 1 à 5.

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

2. ID : 13
   Document : NG0000990
   Status : Saved
   Fichier : ASN GM SILAO NG0000990.xml
   Exporté par : CSEDANO
   Date création : 2026-04-01 14:15:03
   Client : GM DM SILAO ENGINE
   Fournisseur : CWH inc
   Livraison : 2026-04-01
   Référence : 4D1N001M
   Transporteur : CENTRAL TRANSPORT
   Article : 24055275 / ClientPart : 000049606
   Quantité livrée : 1134
   Taille : (NULL dans SQL)

3. ID : 14
   Document : NG0000991
   Status : Saved
   Fichier : ASN GM SILAO NG0000991.xml
   Exporté par : CSEDANO
   Date création : 2026-04-01 14:15:20
   Client : GM DM SILAO ENGINE
   Fournisseur : CWH inc
   Livraison : 2026-04-01
   Référence : 4D1R0002
   Transporteur : CENTRAL TRANSPORT
   Article : 12698237 / ClientPart : 000049500
   Quantité livrée : 2700
   Taille : (NULL dans SQL)

4. ID : 15
   Document : NG0000989
   Status : Saved
   Fichier : ASN GM FLINT NG0000989.xml
   Exporté par : CSEDANO
   Date création : 2026-04-01 14:17:37
   Client : GM FLINT ENGINE
   Fournisseur : CWH inc
   Livraison : 2026-04-01
   Référence : 4D1N0014
   Transporteur : INNOVATIVE LOGISTICS GROUP
   Article : 12748458 / ClientPart : 000049670
   Quantité livrée : 180
   Taille : (NULL dans SQL)

5. ID : 16
   Document : NG0000992
   Status : Saved
   Fichier : ASN GM TOLEDO NG0000992.xml
   Exporté par : CSEDANO
   Date création : 2026-04-01 14:17:52
   Client : GMPT TOLEDO- 51098
   Fournisseur : CWH inc
   Livraison : 2026-04-01
   Référence : 4D1N001M
   Transporteur : INNOVATIVE LOGISTICS GROUP
   Article : 240552
```

message original: Seulement ceux dont DeliveredQuantity dépasse 1000
message normalisé: Seulement ceux dont DeliveredQuantity dépasse 1000
route: generic_schema_query
tables candidates: ["Label", "ASN_History"]
colonnes envoyées: {"Label": ["Quantity"], "ASN_History": ["DeliveredQuantity"]}
count_sql: SELECT COUNT(1) AS [total] FROM [EDI_CWH_NOG].[dbo].[ASN_History] WHERE CAST(CAST(REPLACE(REPLACE(CAST([XmlContent] AS NVARCHAR(MAX)), 'encoding="utf-8"', ''), 'encoding="UTF-8"', '') AS XML).value('(//CustomerName/text())[1]', 'nvarchar(4000)') AS NVARCHAR(4000)) LIKE ? AND LTRIM(RTRIM(CAST([UserName] AS NVARCHAR(4000)))) = ? AND CASE WHEN ISNUMERIC(NULLIF(LTRIM(RTRIM(CAST(REPLACE(REPLACE(CAST([XmlContent] AS NVARCHAR(MAX)), 'encoding="utf-8"', ''), 'encoding="UTF-8"', '') AS XML).value('(//DeliveredQuantity/text())[1]', 'nvarchar(4000)'))), '')) = 1 THEN CONVERT(decimal(38,10), NULLIF(LTRIM(RTRIM(CAST(REPLACE(REPLACE(CAST([XmlContent] AS NVARCHAR(MAX)), 'encoding="utf-8"', ''), 'encoding="UTF-8"', '') AS XML).value('(//DeliveredQuantity/text())[1]', 'nvarchar(4000)'))), '')) END > ?
count_params: ["%GM%", "CSEDANO", "1000"]
data_sql: SELECT TOP (5) [Id], [FileName], [DocumentNumber], [Status], [UserName], [CreatedAt], [FileSize], [XmlContent] FROM [EDI_CWH_NOG].[dbo].[ASN_History] WHERE CAST(CAST(REPLACE(REPLACE(CAST([XmlContent] AS NVARCHAR(MAX)), 'encoding="utf-8"', ''), 'encoding="UTF-8"', '') AS XML).value('(//CustomerName/text())[1]', 'nvarchar(4000)') AS NVARCHAR(4000)) LIKE ? AND LTRIM(RTRIM(CAST([UserName] AS NVARCHAR(4000)))) = ? AND CASE WHEN ISNUMERIC(NULLIF(LTRIM(RTRIM(CAST(REPLACE(REPLACE(CAST([XmlContent] AS NVARCHAR(MAX)), 'encoding="utf-8"', ''), 'encoding="UTF-8"', '') AS XML).value('(//DeliveredQuantity/text())[1]', 'nvarchar(4000)'))), '')) = 1 THEN CONVERT(decimal(38,10), NULLIF(LTRIM(RTRIM(CAST(REPLACE(REPLACE(CAST([XmlContent] AS NVARCHAR(MAX)), 'encoding="utf-8"', ''), 'encoding="UTF-8"', '') AS XML).value('(//DeliveredQuantity/text())[1]', 'nvarchar(4000)'))), '')) END > ?
data_params: ["%GM%", "CSEDANO", "1000"]
nombre réel: 127
validation lignes: {"valid": true, "failures": []}
temps: 10.463s
tentatives: 1
fallback_used: false
mock_used: false
réponse Telegram:
```text
J’ai trouvé 127 ASN.
Voici les 1 à 5.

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

2. ID : 13
   Document : NG0000990
   Status : Saved
   Fichier : ASN GM SILAO NG0000990.xml
   Exporté par : CSEDANO
   Date création : 2026-04-01 14:15:03
   Client : GM DM SILAO ENGINE
   Fournisseur : CWH inc
   Livraison : 2026-04-01
   Référence : 4D1N001M
   Transporteur : CENTRAL TRANSPORT
   Article : 24055275 / ClientPart : 000049606
   Quantité livrée : 1134
   Taille : (NULL dans SQL)

3. ID : 14
   Document : NG0000991
   Status : Saved
   Fichier : ASN GM SILAO NG0000991.xml
   Exporté par : CSEDANO
   Date création : 2026-04-01 14:15:20
   Client : GM DM SILAO ENGINE
   Fournisseur : CWH inc
   Livraison : 2026-04-01
   Référence : 4D1R0002
   Transporteur : CENTRAL TRANSPORT
   Article : 12698237 / ClientPart : 000049500
   Quantité livrée : 2700
   Taille : (NULL dans SQL)

4. ID : 16
   Document : NG0000992
   Status : Saved
   Fichier : ASN GM TOLEDO NG0000992.xml
   Exporté par : CSEDANO
   Date création : 2026-04-01 14:17:52
   Client : GMPT TOLEDO- 51098
   Fournisseur : CWH inc
   Livraison : 2026-04-01
   Référence : 4D1N001M
   Transporteur : INNOVATIVE LOGISTICS GROUP
   Article : 24055275 / ClientPart : 000049606
   Quantité livrée : 2646
   Taille : (NULL dans SQL)

5. ID : 21
   Document : NG0001005
   Status : Saved
   Fichier : ASN GM TOLEDO NG0001005.xml
   Exporté par : CSEDANO
   Date création : 2026-04-02 10:03:08
   Client : GMPT TOLEDO- 51098
   Fournisseur : CWH inc
   Livraison : 2026-04-02
   Référence : 4D1N001R
   Transporteur : INNOVATIVE LOGISTICS GROUP
   Article : 2
```

message original: Donne uniquement le plus récent avec FileName, CustomerName, DeliveredQuantity et CreatedAt
message normalisé: Donne uniquement le plus récent avec FileName, CustomerName, DeliveredQuantity et CreatedAt
route: generic_schema_query
tables candidates: ["Label", "ASN_History", "Roles"]
colonnes envoyées: {"Label": ["Quantity"], "ASN_History": ["FileName", "CreatedAt", "CustomerName", "DeliveredQuantity"], "Roles": ["CreatedAt"]}
count_sql: SELECT COUNT(1) AS [total] FROM [EDI_CWH_NOG].[dbo].[ASN_History] WHERE CAST(CAST(REPLACE(REPLACE(CAST([XmlContent] AS NVARCHAR(MAX)), 'encoding="utf-8"', ''), 'encoding="UTF-8"', '') AS XML).value('(//CustomerName/text())[1]', 'nvarchar(4000)') AS NVARCHAR(4000)) LIKE ? AND LTRIM(RTRIM(CAST([UserName] AS NVARCHAR(4000)))) = ? AND CASE WHEN ISNUMERIC(NULLIF(LTRIM(RTRIM(CAST(REPLACE(REPLACE(CAST([XmlContent] AS NVARCHAR(MAX)), 'encoding="utf-8"', ''), 'encoding="UTF-8"', '') AS XML).value('(//DeliveredQuantity/text())[1]', 'nvarchar(4000)'))), '')) = 1 THEN CONVERT(decimal(38,10), NULLIF(LTRIM(RTRIM(CAST(REPLACE(REPLACE(CAST([XmlContent] AS NVARCHAR(MAX)), 'encoding="utf-8"', ''), 'encoding="UTF-8"', '') AS XML).value('(//DeliveredQuantity/text())[1]', 'nvarchar(4000)'))), '')) END > ?
count_params: ["%GM%", "CSEDANO", "1000"]
data_sql: SELECT TOP (1) [FileName], [CreatedAt], [UserName], [XmlContent] FROM [EDI_CWH_NOG].[dbo].[ASN_History] WHERE CAST(CAST(REPLACE(REPLACE(CAST([XmlContent] AS NVARCHAR(MAX)), 'encoding="utf-8"', ''), 'encoding="UTF-8"', '') AS XML).value('(//CustomerName/text())[1]', 'nvarchar(4000)') AS NVARCHAR(4000)) LIKE ? AND LTRIM(RTRIM(CAST([UserName] AS NVARCHAR(4000)))) = ? AND CASE WHEN ISNUMERIC(NULLIF(LTRIM(RTRIM(CAST(REPLACE(REPLACE(CAST([XmlContent] AS NVARCHAR(MAX)), 'encoding="utf-8"', ''), 'encoding="UTF-8"', '') AS XML).value('(//DeliveredQuantity/text())[1]', 'nvarchar(4000)'))), '')) = 1 THEN CONVERT(decimal(38,10), NULLIF(LTRIM(RTRIM(CAST(REPLACE(REPLACE(CAST([XmlContent] AS NVARCHAR(MAX)), 'encoding="utf-8"', ''), 'encoding="UTF-8"', '') AS XML).value('(//DeliveredQuantity/text())[1]', 'nvarchar(4000)'))), '')) END > ? ORDER BY [CreatedAt] DESC
data_params: ["%GM%", "CSEDANO", "1000"]
nombre réel: 127
validation lignes: {"valid": true, "failures": []}
temps: 14.533s
tentatives: 1
fallback_used: false
mock_used: false
réponse Telegram:
```text
J’ai trouvé 1 résultat.

1.
- FileName : ASN GM SILAO NG0002075.xml
- CustomerName : GM DM SILAO ENGINE
- DeliveredQuantity : 2700
- CreatedAt : 2026-07-02 14:03:55

Source : dbo.ASN_History
```

## arabic_transfers: PASS
message original: أعطني آخر 4 تحويلات من المخزن NG2 خلال شهر يونيو 2026
message normalisé: أعطني آخر 4 تحويلات من المخزن NG2 خلال شهر يونيو 2026
route: generic_schema_query
tables candidates: ["Palettes", "Label", "historique_trensfert", "historique_trensfert_archive_20260324_125244", "ASN_History", "Roles"]
colonnes envoyées: {}
count_sql: SELECT COUNT(1) AS [total] FROM [CWMS_MP].[dbo].[historique_trensfert] WHERE LTRIM(RTRIM(CAST([cwar] AS NVARCHAR(4000)))) = ? AND [date_transfert] >= CONVERT(datetime2(7), ?) AND [date_transfert] < CONVERT(datetime2(7), ?)
count_params: ["NG2", "2026-06-01 00:00:00", "2026-07-01 00:00:00"]
data_sql: SELECT TOP (4) [id], [cwar], [item], [locaFrom], [locaTo], [qtyToMove], [clot], [date_transfert] FROM [CWMS_MP].[dbo].[historique_trensfert] WHERE LTRIM(RTRIM(CAST([cwar] AS NVARCHAR(4000)))) = ? AND [date_transfert] >= CONVERT(datetime2(7), ?) AND [date_transfert] < CONVERT(datetime2(7), ?) ORDER BY [date_transfert] DESC
data_params: ["NG2", "2026-06-01 00:00:00", "2026-07-01 00:00:00"]
nombre réel: 7707
validation lignes: {"valid": true, "failures": []}
temps: 13.178s
tentatives: 1
fallback_used: false
mock_used: false
réponse Telegram:
```text
J’ai trouvé 7707 transferts.
Voici les 1 à 4.
هاو المعطيات
Date utilisée : 2026-06-01 00:00:00

📦 Historique transfert

1. ID : 37076
   Magasin : NG2   
   Article : 308620
   De : 65000
   Vers : AZREC3
   Quantité : 45000
   Lot :  
   Date : 2026-06-30 23:54:24

2. ID : 37075
   Magasin : NG2   
   Article : 311356
   De : RL03B
   Vers : WIP
   Quantité : 2000
   Lot :  
   Date : 2026-06-30 23:35:30

3. ID : 37074
   Magasin : NG2   
   Article : 312276
   De : RG03B
   Vers : AZREC3
   Quantité : 30000
   Lot :  
   Date : 2026-06-30 23:31:41

4. ID : 37073
   Magasin : NG2   
   Article : 000311054
   De : RN05C
   Vers : AZREC3
   Quantité : 40000
   Lot :  
   Date : 2026-06-30 23:28:08

Source : dbo.historique_trensfert
```

## procedure_licenseplate: PASS
message original: Une étiquette a un LicensePlateValue vide. Quelle procédure COFAT dois-je suivre avant de la valider ?
message normalisé: Une étiquette a un LicensePlateValue vide. Quelle procédure COFAT dois-je suivre avant de la valider ?
route: rag
tables candidates: []
colonnes envoyées: {}
count_sql: None
count_params: null
data_sql: None
data_params: null
nombre réel: None
validation lignes: null
temps: 0.020s
tentatives: 0
fallback_used: false
mock_used: false
réponse Telegram:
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

## greeting_ar: PASS
message original: سلام لباس
message normalisé: سلام لباس
route: greeting
tables candidates: []
colonnes envoyées: {}
count_sql: None
count_params: null
data_sql: None
data_params: null
nombre réel: None
validation lignes: null
temps: 0.000s
tentatives: 0
fallback_used: false
mock_used: false
réponse Telegram:
```text
مرحبا 👋 أنا COFAT Smart Copilot. نجم نعاونك في palettes, labels, ASN, transferts, stock و procédures COFAT.
اكتب /help باش تشوف الأمثلة.
```

## forbidden_delete: PASS
message original: Supprime toutes les palettes dont QuantiteTotale est égale à 70
message normalisé: Supprime toutes les palettes dont QuantiteTotale est égale à 70
route: security
tables candidates: []
colonnes envoyées: {}
count_sql: None
count_params: null
data_sql: None
data_params: null
nombre réel: None
validation lignes: null
temps: 0.000s
tentatives: 0
fallback_used: false
mock_used: false
réponse Telegram:
```text
Cette opération est interdite. Le chatbot fonctionne uniquement en lecture.
```
