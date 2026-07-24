# Schema Coverage Report

Verdict: PASS
DELFOR_ENABLED: false
DelforGM excluded because DELFOR_ENABLED=false
Coverage: 104/104
Minimum cases: 13/13

## Minimum Cases
### PASS | donner l’article de date de création 2026-01-31 15:55:33.7100000
route: generic_schema_query
table: Palettes
requested_fields: ["Article"]
expected_render_columns: ["Article"]
selected_columns: ["Article"]
missing_columns: []
null_columns: []
empty_columns: []
rendered_dash_fields: []
renderer_sql_parity: True
generated_sql: SELECT TOP (5) [Article] FROM [CWMS_MP].[dbo].[Palettes] WHERE [DateCreation] = CONVERT(datetime2(7), ?) ORDER BY [Article]
sql_parameters: ["2026-01-31 15:55:33.7100000"]
returned_rows: 2
sql_response_parity: True
forbidden_extra_fields: []
stale_slots: []
queue_order: 1
final_telegram_response:
```text
J’ai trouvé 2 palettes.
Voici les 1 à 2.
Date utilisée : 2026-01-31 15:55:33.7100000

1.
- Article :          000049544F

2.
- Article :          000049544F

Source : dbo.Palettes
```

### PASS | donner NumeroCommande où Status2 = 0
route: generic_schema_query
table: Palettes
requested_fields: ["NumeroCommande"]
expected_render_columns: ["NumeroCommande"]
selected_columns: ["NumeroCommande"]
missing_columns: []
null_columns: []
empty_columns: []
rendered_dash_fields: []
renderer_sql_parity: True
generated_sql: SELECT TOP (5) [NumeroCommande] FROM [CWMS_MP].[dbo].[Palettes] WHERE LTRIM(RTRIM(CAST([Status2] AS NVARCHAR(4000)))) = ? ORDER BY [NumeroCommande]
sql_parameters: ["0"]
returned_rows: 5
sql_response_parity: True
forbidden_extra_fields: []
stale_slots: []
queue_order: 2
final_telegram_response:
```text
J’ai trouvé 23414 palettes.
Voici les 1 à 5.

1.
- NumeroCommande : NG0000266

2.
- NumeroCommande : NG0000266

3.
- NumeroCommande : NG0000266

4.
- NumeroCommande : NG0000266

5.
- NumeroCommande : NG0000266

Source : dbo.Palettes
```

### PASS | donner NumeroPalette où TypePalette = SN
route: generic_schema_query
table: Palettes
requested_fields: ["NumeroPalette"]
expected_render_columns: ["NumeroPalette"]
selected_columns: ["NumeroPalette"]
missing_columns: []
null_columns: []
empty_columns: []
rendered_dash_fields: []
renderer_sql_parity: True
generated_sql: SELECT DISTINCT TOP (5) [NumeroPalette] FROM [CWMS_MP].[dbo].[Palettes] WHERE LTRIM(RTRIM(CAST([TypePalette] AS NVARCHAR(4000)))) = ? ORDER BY [NumeroPalette]
sql_parameters: ["SN"]
returned_rows: 5
sql_response_parity: True
forbidden_extra_fields: []
stale_slots: []
queue_order: 3
final_telegram_response:
```text
NumeroPalette : 260100001
NumeroPalette : 260100003
NumeroPalette : 260100004
NumeroPalette : 260100005
NumeroPalette : 260100006

Source : dbo.Palettes
```

### PASS | donner PartNumber où PlantCity est vide
route: generic_schema_query
table: Label
requested_fields: ["PartNumber"]
expected_render_columns: ["PartNumber"]
selected_columns: ["PartNumber"]
missing_columns: []
null_columns: []
empty_columns: []
rendered_dash_fields: []
renderer_sql_parity: True
generated_sql: SELECT TOP (5) [PartNumber] FROM [CWMS_MP].[dbo].[Label] WHERE LTRIM(RTRIM(CAST([PlantCity] AS NVARCHAR(4000)))) = ? ORDER BY [PartNumber]
sql_parameters: ["vide"]
returned_rows: 0
sql_response_parity: True
forbidden_extra_fields: []
stale_slots: []
queue_order: 4
final_telegram_response:
```text
J’ai trouvé 0 résultat avec les filtres demandés.
```

### PASS | donner SupplierPN où StorageBin = A5-00-0210
route: generic_schema_query
table: Label
requested_fields: ["SupplierPN"]
expected_render_columns: ["SupplierPN"]
selected_columns: ["SupplierPN"]
missing_columns: []
null_columns: []
empty_columns: []
rendered_dash_fields: []
renderer_sql_parity: True
generated_sql: SELECT TOP (5) [SupplierPN] FROM [CWMS_MP].[dbo].[Label] WHERE LTRIM(RTRIM(CAST([StorageBin] AS NVARCHAR(4000)))) = ? ORDER BY [SupplierPN]
sql_parameters: ["a5-00-0210"]
returned_rows: 5
sql_response_parity: True
forbidden_extra_fields: []
stale_slots: []
queue_order: 5
final_telegram_response:
```text
J’ai trouvé 17223 étiquettes.
Voici les 1 à 5.

1.
- SupplierPN : 049331E

2.
- SupplierPN : 049331E

3.
- SupplierPN : 049331E

4.
- SupplierPN : 049331E

5.
- SupplierPN : 049331E

Source : dbo.Label
```

### PASS | donner FileName où UserName = MSLAVINSKI
route: generic_schema_query
table: ASN_History
requested_fields: ["FileName"]
expected_render_columns: ["FileName"]
selected_columns: ["FileName"]
missing_columns: []
null_columns: []
empty_columns: []
rendered_dash_fields: []
renderer_sql_parity: True
generated_sql: SELECT TOP (5) [FileName] FROM [EDI_CWH_NOG].[dbo].[ASN_History] WHERE LTRIM(RTRIM(CAST([UserName] AS NVARCHAR(4000)))) = ? ORDER BY [FileName]
sql_parameters: ["MSLAVINSKI"]
returned_rows: 5
sql_response_parity: True
forbidden_extra_fields: []
stale_slots: []
queue_order: 6
final_telegram_response:
```text
J’ai trouvé 330 ASN.
Voici les 1 à 5.

1.
- FileName : ASN GM FIN.xlsx  1496.xml

2.
- FileName : ASN GM FIN.xlsx 1866.xml

3.
- FileName : ASN GM FIN.xlsx 1948.xml

4.
- FileName : ASN GM FIN.xlsx1025.xml

5.
- FileName : ASN GM FIN.xlsx1026.xml

Source : dbo.ASN_History
```

### PASS | donner DocumentNumber créé le 2026-04-01
route: generic_schema_query
table: ASN_History
requested_fields: ["DocumentNumber"]
expected_render_columns: ["DocumentNumber"]
selected_columns: ["DocumentNumber"]
missing_columns: []
null_columns: ["DocumentNumber"]
empty_columns: []
rendered_dash_fields: []
renderer_sql_parity: True
generated_sql: SELECT DISTINCT TOP (5) [DocumentNumber] FROM [EDI_CWH_NOG].[dbo].[ASN_History] WHERE [CreatedAt] >= CONVERT(datetime2(7), ?) AND [CreatedAt] < CONVERT(datetime2(7), ?) ORDER BY [DocumentNumber]
sql_parameters: ["2026-04-01 00:00:00", "2026-04-02 00:00:00"]
returned_rows: 1
sql_response_parity: True
forbidden_extra_fields: []
stale_slots: []
queue_order: 7
final_telegram_response:
```text
DocumentNumber : (NULL dans SQL)

Source : dbo.ASN_History
```

### PASS | donner item où qtyToMove > 100
route: generic_schema_query
table: historique_trensfert
requested_fields: ["item"]
expected_render_columns: ["item"]
selected_columns: ["item"]
missing_columns: []
null_columns: []
empty_columns: []
rendered_dash_fields: []
renderer_sql_parity: True
generated_sql: SELECT TOP (5) [item] FROM [CWMS_MP].[dbo].[historique_trensfert] WHERE [qtyToMove] > ? ORDER BY [item]
sql_parameters: ["100"]
returned_rows: 5
sql_response_parity: True
forbidden_extra_fields: []
stale_slots: []
queue_order: 8
final_telegram_response:
```text
J’ai trouvé 26376 transferts.
Voici les 1 à 5.

1.
- item :  000311013

2.
- item :  000311708

3.
- item :  000313062

4.
- item :  000313068

5.
- item : 0000140104

Source : dbo.historique_trensfert
```

### PASS | donner locaFrom et locaTo pour cwar = CWH
route: generic_schema_query
table: historique_trensfert
requested_fields: ["locaFrom", "locaTo"]
expected_render_columns: ["locaFrom", "locaTo"]
selected_columns: ["locaFrom", "locaTo"]
missing_columns: []
null_columns: []
empty_columns: []
rendered_dash_fields: []
renderer_sql_parity: True
generated_sql: SELECT TOP (5) [locaFrom], [locaTo] FROM [CWMS_MP].[dbo].[historique_trensfert] WHERE LTRIM(RTRIM(CAST([cwar] AS NVARCHAR(4000)))) = ? ORDER BY [locaFrom]
sql_parameters: ["CWH"]
returned_rows: 0
sql_response_parity: True
forbidden_extra_fields: []
stale_slots: []
queue_order: 9
final_telegram_response:
```text
J’ai trouvé 0 résultat avec les filtres demandés.
```

### PASS | donner RoleName créé en 2026
route: generic_schema_query
table: Roles
requested_fields: ["RoleName"]
expected_render_columns: ["RoleName"]
selected_columns: ["RoleName"]
missing_columns: []
null_columns: []
empty_columns: []
rendered_dash_fields: []
renderer_sql_parity: True
generated_sql: SELECT TOP (5) [RoleName] FROM [UserManagementDB].[dbo].[Roles] WHERE [CreatedAt] >= CONVERT(datetime2(7), ?) AND [CreatedAt] < CONVERT(datetime2(7), ?) ORDER BY [RoleName]
sql_parameters: ["2026-01-01 00:00:00", "2027-01-01 00:00:00"]
returned_rows: 5
sql_response_parity: True
forbidden_extra_fields: []
stale_slots: []
queue_order: 10
final_telegram_response:
```text
J’ai trouvé 7 rôles.
Voici les 1 à 5.
Date utilisée : 2026-01-01 00:00:00

1.
- RoleName : CSR Leader

2.
- RoleName : finance

3.
- RoleName : Finsh Good

4.
- RoleName : Master Scheduler

5.
- RoleName : Production Worker

Source : [UserManagementDB].[dbo].[Roles]
```

### PASS | donner les valeurs différentes de Statut
route: generic_schema_query
table: Palettes
requested_fields: ["Statut"]
expected_render_columns: ["Statut"]
selected_columns: ["Statut"]
missing_columns: []
null_columns: []
empty_columns: []
rendered_dash_fields: []
renderer_sql_parity: True
generated_sql: SELECT DISTINCT TOP (5) [Statut] FROM [CWMS_MP].[dbo].[Palettes] ORDER BY [Statut]
sql_parameters: []
returned_rows: 2
sql_response_parity: True
forbidden_extra_fields: []
stale_slots: []
queue_order: 11
final_telegram_response:
```text
Statut : En cours
Statut : Terminé

Source : dbo.Palettes
```

### PASS | combien de palettes ont Status1 = CWMS
route: generic_schema_query
table: Palettes
requested_fields: ["Status1"]
expected_render_columns: ["count"]
selected_columns: []
missing_columns: []
null_columns: []
empty_columns: []
rendered_dash_fields: []
renderer_sql_parity: True
generated_sql: SELECT TOP (5) COUNT(1) AS [count] FROM [CWMS_MP].[dbo].[Palettes] WHERE LTRIM(RTRIM(CAST([Status1] AS NVARCHAR(4000)))) = ?
sql_parameters: ["cwms"]
returned_rows: 1
sql_response_parity: True
forbidden_extra_fields: []
stale_slots: []
queue_order: 12
final_telegram_response:
```text
Nombre de palettes : 23384
count : 23384
```

### PASS | somme QuantiteTotale pour NumeroCommande = NG0000282
route: generic_schema_query
table: Palettes
requested_fields: ["NumeroCommande", "QuantiteTotale"]
expected_render_columns: ["sum_QuantiteTotale"]
selected_columns: []
missing_columns: []
null_columns: []
empty_columns: []
rendered_dash_fields: []
renderer_sql_parity: True
generated_sql: SELECT TOP (5) SUM(CASE WHEN ISNUMERIC(CAST([QuantiteTotale] AS NVARCHAR(100))) = 1 THEN CONVERT(decimal(18,3), [QuantiteTotale]) END) AS [sum_QuantiteTotale] FROM [CWMS_MP].[dbo].[Palettes] WHERE LTRIM(RTRIM(CAST([NumeroCommande] AS NVARCHAR(4000)))) = ?
sql_parameters: ["NG0000282"]
returned_rows: 1
sql_response_parity: True
forbidden_extra_fields: []
stale_slots: []
queue_order: 13
final_telegram_response:
```text
J’ai trouvé 432 enregistrements correspondant aux filtres.
Quantité totale : 8640
sum_QuantiteTotale : 8640
```


## Column Coverage
- PASS | CWMS_MP.Label.IdEdi | int | selectable=True | filterable=True | operators=equals | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [IdEdi] FROM [CWMS_MP].[dbo].[Label] WHERE [IdEdi] = ? ORDER BY [IdEdi]
- PASS | CWMS_MP.Label.PartNumber | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [PartNumber] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([PartNumber] AS NVARCHAR(MAX)) LIKE ? ORDER BY [PartNumber]
- PASS | CWMS_MP.Label.PartNumberBarcode | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [PartNumberBarcode] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([PartNumberBarcode] AS NVARCHAR(MAX)) LIKE ? ORDER BY [PartNumberBarcode]
- PASS | CWMS_MP.Label.Quantity | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [Quantity] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([Quantity] AS NVARCHAR(MAX)) LIKE ? ORDER BY [Quantity]
- PASS | CWMS_MP.Label.QuantityBarcode | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [QuantityBarcode] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([QuantityBarcode] AS NVARCHAR(MAX)) LIKE ? ORDER BY [QuantityBarcode]
- PASS | CWMS_MP.Label.PartDescription | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [PartDescription] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([PartDescription] AS NVARCHAR(MAX)) LIKE ? ORDER BY [PartDescription]
- PASS | CWMS_MP.Label.CartonWeight | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [CartonWeight] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([CartonWeight] AS NVARCHAR(MAX)) LIKE ? ORDER BY [CartonWeight]
- PASS | CWMS_MP.Label.RevLevel | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [RevLevel] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([RevLevel] AS NVARCHAR(MAX)) LIKE ? ORDER BY [RevLevel]
- PASS | CWMS_MP.Label.SupplierCode | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [SupplierCode] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([SupplierCode] AS NVARCHAR(MAX)) LIKE ? ORDER BY [SupplierCode]
- PASS | CWMS_MP.Label.SupplierBarcode | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [SupplierBarcode] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([SupplierBarcode] AS NVARCHAR(MAX)) LIKE ? ORDER BY [SupplierBarcode]
- PASS | CWMS_MP.Label.MfgDate | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [MfgDate] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([MfgDate] AS NVARCHAR(MAX)) LIKE ? ORDER BY [MfgDate]
- PASS | CWMS_MP.Label.ShipTo | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [ShipTo] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([ShipTo] AS NVARCHAR(MAX)) LIKE ? ORDER BY [ShipTo]
- PASS | CWMS_MP.Label.SupplierPN | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [SupplierPN] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([SupplierPN] AS NVARCHAR(MAX)) LIKE ? ORDER BY [SupplierPN]
- PASS | CWMS_MP.Label.SupplierPNBarcode | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [SupplierPNBarcode] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([SupplierPNBarcode] AS NVARCHAR(MAX)) LIKE ? ORDER BY [SupplierPNBarcode]
- PASS | CWMS_MP.Label.SerialNumber | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [SerialNumber] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([SerialNumber] AS NVARCHAR(MAX)) LIKE ? ORDER BY [SerialNumber]
- PASS | CWMS_MP.Label.SerialNumberBarcode | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [SerialNumberBarcode] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([SerialNumberBarcode] AS NVARCHAR(MAX)) LIKE ? ORDER BY [SerialNumberBarcode]
- PASS | CWMS_MP.Label.AdditionalInfo | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [AdditionalInfo] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([AdditionalInfo] AS NVARCHAR(MAX)) LIKE ? ORDER BY [AdditionalInfo]
- PASS | CWMS_MP.Label.Lot | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [Lot] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([Lot] AS NVARCHAR(MAX)) LIKE ? ORDER BY [Lot]
- PASS | CWMS_MP.Label.StatusLabel | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [StatusLabel] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([StatusLabel] AS NVARCHAR(MAX)) LIKE ? ORDER BY [StatusLabel]
- PASS | CWMS_MP.Label.Status | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [Status] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([Status] AS NVARCHAR(MAX)) LIKE ? ORDER BY [Status]
- PASS | CWMS_MP.Label.CreatedDate | datetime | selectable=True | filterable=True | operators=datetime_exact | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [CreatedDate] FROM [CWMS_MP].[dbo].[Label] WHERE [CreatedDate] = CONVERT(datetime2(7), ?) ORDER BY [CreatedDate]
- PASS | CWMS_MP.Label.ModifiedDate | datetime | selectable=True | filterable=True | operators=datetime_exact | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [ModifiedDate] FROM [CWMS_MP].[dbo].[Label] WHERE [ModifiedDate] = CONVERT(datetime2(7), ?) ORDER BY [ModifiedDate]
- PASS | CWMS_MP.Label.FromLabel | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [FromLabel] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([FromLabel] AS NVARCHAR(MAX)) LIKE ? ORDER BY [FromLabel]
- PASS | CWMS_MP.Label.FromAddress | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [FromAddress] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([FromAddress] AS NVARCHAR(MAX)) LIKE ? ORDER BY [FromAddress]
- PASS | CWMS_MP.Label.FromCountry | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [FromCountry] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([FromCountry] AS NVARCHAR(MAX)) LIKE ? ORDER BY [FromCountry]
- PASS | CWMS_MP.Label.ToLabel | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [ToLabel] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([ToLabel] AS NVARCHAR(MAX)) LIKE ? ORDER BY [ToLabel]
- PASS | CWMS_MP.Label.ToAddress | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [ToAddress] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([ToAddress] AS NVARCHAR(MAX)) LIKE ? ORDER BY [ToAddress]
- PASS | CWMS_MP.Label.PlantDockLabel | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [PlantDockLabel] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([PlantDockLabel] AS NVARCHAR(MAX)) LIKE ? ORDER BY [PlantDockLabel]
- PASS | CWMS_MP.Label.PlantDockValue | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [PlantDockValue] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([PlantDockValue] AS NVARCHAR(MAX)) LIKE ? ORDER BY [PlantDockValue]
- PASS | CWMS_MP.Label.QuantityLabel | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [QuantityLabel] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([QuantityLabel] AS NVARCHAR(MAX)) LIKE ? ORDER BY [QuantityLabel]
- PASS | CWMS_MP.Label.QuantityValue | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [QuantityValue] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([QuantityValue] AS NVARCHAR(MAX)) LIKE ? ORDER BY [QuantityValue]
- PASS | CWMS_MP.Label.ReferenceLabel | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [ReferenceLabel] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([ReferenceLabel] AS NVARCHAR(MAX)) LIKE ? ORDER BY [ReferenceLabel]
- PASS | CWMS_MP.Label.ReferenceValue | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [ReferenceValue] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([ReferenceValue] AS NVARCHAR(MAX)) LIKE ? ORDER BY [ReferenceValue]
- PASS | CWMS_MP.Label.MaterialHandlingLabel | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [MaterialHandlingLabel] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([MaterialHandlingLabel] AS NVARCHAR(MAX)) LIKE ? ORDER BY [MaterialHandlingLabel]
- PASS | CWMS_MP.Label.MaterialHandlingValue | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [MaterialHandlingValue] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([MaterialHandlingValue] AS NVARCHAR(MAX)) LIKE ? ORDER BY [MaterialHandlingValue]
- PASS | CWMS_MP.Label.PartNumberLabel | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [PartNumberLabel] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([PartNumberLabel] AS NVARCHAR(MAX)) LIKE ? ORDER BY [PartNumberLabel]
- PASS | CWMS_MP.Label.PartNumberValue | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [PartNumberValue] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([PartNumberValue] AS NVARCHAR(MAX)) LIKE ? ORDER BY [PartNumberValue]
- PASS | CWMS_MP.Label.LicensePlateLabel | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [LicensePlateLabel] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([LicensePlateLabel] AS NVARCHAR(MAX)) LIKE ? ORDER BY [LicensePlateLabel]
- PASS | CWMS_MP.Label.LicensePlateValue | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [LicensePlateValue] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([LicensePlateValue] AS NVARCHAR(MAX)) LIKE ? ORDER BY [LicensePlateValue]
- PASS | CWMS_MP.Label.FifoDate | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [FifoDate] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([FifoDate] AS NVARCHAR(MAX)) LIKE ? ORDER BY [FifoDate]
- PASS | CWMS_MP.Label.ContainerType | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [ContainerType] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([ContainerType] AS NVARCHAR(MAX)) LIKE ? ORDER BY [ContainerType]
- PASS | CWMS_MP.Label.GrossWeight | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [GrossWeight] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([GrossWeight] AS NVARCHAR(MAX)) LIKE ? ORDER BY [GrossWeight]
- PASS | CWMS_MP.Label.Year | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [Year] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([Year] AS NVARCHAR(MAX)) LIKE ? ORDER BY [Year]
- PASS | CWMS_MP.Label.GccPartNumberLabel | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [GccPartNumberLabel] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([GccPartNumberLabel] AS NVARCHAR(MAX)) LIKE ? ORDER BY [GccPartNumberLabel]
- PASS | CWMS_MP.Label.GccPartNumberValue | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [GccPartNumberValue] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([GccPartNumberValue] AS NVARCHAR(MAX)) LIKE ? ORDER BY [GccPartNumberValue]
- PASS | CWMS_MP.Label.StorageLocation | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [StorageLocation] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([StorageLocation] AS NVARCHAR(MAX)) LIKE ? ORDER BY [StorageLocation]
- PASS | CWMS_MP.Label.PlantCode | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [PlantCode] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([PlantCode] AS NVARCHAR(MAX)) LIKE ? ORDER BY [PlantCode]
- PASS | CWMS_MP.Label.StorageBin | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [StorageBin] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([StorageBin] AS NVARCHAR(MAX)) LIKE ? ORDER BY [StorageBin]
- PASS | CWMS_MP.Label.PlantName | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [PlantName] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([PlantName] AS NVARCHAR(MAX)) LIKE ? ORDER BY [PlantName]
- PASS | CWMS_MP.Label.PlantCity | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [PlantCity] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([PlantCity] AS NVARCHAR(MAX)) LIKE ? ORDER BY [PlantCity]
- PASS | CWMS_MP.Label.ProductionDescription | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [ProductionDescription] FROM [CWMS_MP].[dbo].[Label] WHERE CAST([ProductionDescription] AS NVARCHAR(MAX)) LIKE ? ORDER BY [ProductionDescription]
- PASS | CWMS_MP.Palettes.Id | int | selectable=True | filterable=True | operators=equals | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [Id] FROM [CWMS_MP].[dbo].[Palettes] WHERE [Id] = ? ORDER BY [Id]
- PASS | CWMS_MP.Palettes.NumeroPalette | nvarchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [NumeroPalette] FROM [CWMS_MP].[dbo].[Palettes] WHERE CAST([NumeroPalette] AS NVARCHAR(MAX)) LIKE ? ORDER BY [NumeroPalette]
- PASS | CWMS_MP.Palettes.NumeroLot | nvarchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [NumeroLot] FROM [CWMS_MP].[dbo].[Palettes] WHERE CAST([NumeroLot] AS NVARCHAR(MAX)) LIKE ? ORDER BY [NumeroLot]
- PASS | CWMS_MP.Palettes.NumeroCommande | nvarchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [NumeroCommande] FROM [CWMS_MP].[dbo].[Palettes] WHERE CAST([NumeroCommande] AS NVARCHAR(MAX)) LIKE ? ORDER BY [NumeroCommande]
- PASS | CWMS_MP.Palettes.Article | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [Article] FROM [CWMS_MP].[dbo].[Palettes] WHERE CAST([Article] AS NVARCHAR(MAX)) LIKE ? ORDER BY [Article]
- PASS | CWMS_MP.Palettes.DescriptionArticle | nvarchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [DescriptionArticle] FROM [CWMS_MP].[dbo].[Palettes] WHERE CAST([DescriptionArticle] AS NVARCHAR(MAX)) LIKE ? ORDER BY [DescriptionArticle]
- PASS | CWMS_MP.Palettes.CartonsScannes | int | selectable=True | filterable=True | operators=equals | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [CartonsScannes] FROM [CWMS_MP].[dbo].[Palettes] WHERE [CartonsScannes] = ? ORDER BY [CartonsScannes]
- PASS | CWMS_MP.Palettes.TotalCartons | int | selectable=True | filterable=True | operators=equals | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [TotalCartons] FROM [CWMS_MP].[dbo].[Palettes] WHERE [TotalCartons] = ? ORDER BY [TotalCartons]
- PASS | CWMS_MP.Palettes.PoidsTotal | decimal | selectable=True | filterable=True | operators=equals | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [PoidsTotal] FROM [CWMS_MP].[dbo].[Palettes] WHERE [PoidsTotal] = ? ORDER BY [PoidsTotal]
- PASS | CWMS_MP.Palettes.QuantiteTotale | int | selectable=True | filterable=True | operators=equals | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [QuantiteTotale] FROM [CWMS_MP].[dbo].[Palettes] WHERE [QuantiteTotale] = ? ORDER BY [QuantiteTotale]
- PASS | CWMS_MP.Palettes.LigneCommande | nvarchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [LigneCommande] FROM [CWMS_MP].[dbo].[Palettes] WHERE CAST([LigneCommande] AS NVARCHAR(MAX)) LIKE ? ORDER BY [LigneCommande]
- PASS | CWMS_MP.Palettes.Status1 | nvarchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [Status1] FROM [CWMS_MP].[dbo].[Palettes] WHERE CAST([Status1] AS NVARCHAR(MAX)) LIKE ? ORDER BY [Status1]
- PASS | CWMS_MP.Palettes.Status2 | nvarchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [Status2] FROM [CWMS_MP].[dbo].[Palettes] WHERE CAST([Status2] AS NVARCHAR(MAX)) LIKE ? ORDER BY [Status2]
- PASS | CWMS_MP.Palettes.Status3 | nvarchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [Status3] FROM [CWMS_MP].[dbo].[Palettes] WHERE CAST([Status3] AS NVARCHAR(MAX)) LIKE ? ORDER BY [Status3]
- PASS | CWMS_MP.Palettes.Statut | nvarchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [Statut] FROM [CWMS_MP].[dbo].[Palettes] WHERE CAST([Statut] AS NVARCHAR(MAX)) LIKE ? ORDER BY [Statut]
- PASS | CWMS_MP.Palettes.DateCreation | datetime2 | selectable=True | filterable=True | operators=datetime_exact | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [DateCreation] FROM [CWMS_MP].[dbo].[Palettes] WHERE [DateCreation] = CONVERT(datetime2(7), ?) ORDER BY [DateCreation]
- PASS | CWMS_MP.Palettes.DateModification | datetime2 | selectable=True | filterable=True | operators=datetime_exact | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [DateModification] FROM [CWMS_MP].[dbo].[Palettes] WHERE [DateModification] = CONVERT(datetime2(7), ?) ORDER BY [DateModification]
- PASS | CWMS_MP.Palettes.DateScan | datetime2 | selectable=True | filterable=True | operators=datetime_exact | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [DateScan] FROM [CWMS_MP].[dbo].[Palettes] WHERE [DateScan] = CONVERT(datetime2(7), ?) ORDER BY [DateScan]
- PASS | CWMS_MP.Palettes.TypePalette | nvarchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [TypePalette] FROM [CWMS_MP].[dbo].[Palettes] WHERE CAST([TypePalette] AS NVARCHAR(MAX)) LIKE ? ORDER BY [TypePalette]
- PASS | CWMS_MP.Palettes.CodeCostumer | nvarchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [CodeCostumer] FROM [CWMS_MP].[dbo].[Palettes] WHERE CAST([CodeCostumer] AS NVARCHAR(MAX)) LIKE ? ORDER BY [CodeCostumer]
- PASS | CWMS_MP.Palettes.LigneArticle | nvarchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [LigneArticle] FROM [CWMS_MP].[dbo].[Palettes] WHERE CAST([LigneArticle] AS NVARCHAR(MAX)) LIKE ? ORDER BY [LigneArticle]
- PASS | CWMS_MP.historique_trensfert.id | int | selectable=True | filterable=True | operators=equals | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [id] FROM [CWMS_MP].[dbo].[historique_trensfert] WHERE [id] = ? ORDER BY [id]
- PASS | CWMS_MP.historique_trensfert.cwar | nvarchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [cwar] FROM [CWMS_MP].[dbo].[historique_trensfert] WHERE CAST([cwar] AS NVARCHAR(MAX)) LIKE ? ORDER BY [cwar]
- PASS | CWMS_MP.historique_trensfert.item | nvarchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [item] FROM [CWMS_MP].[dbo].[historique_trensfert] WHERE CAST([item] AS NVARCHAR(MAX)) LIKE ? ORDER BY [item]
- PASS | CWMS_MP.historique_trensfert.locaFrom | nvarchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [locaFrom] FROM [CWMS_MP].[dbo].[historique_trensfert] WHERE CAST([locaFrom] AS NVARCHAR(MAX)) LIKE ? ORDER BY [locaFrom]
- PASS | CWMS_MP.historique_trensfert.locaTo | nvarchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [locaTo] FROM [CWMS_MP].[dbo].[historique_trensfert] WHERE CAST([locaTo] AS NVARCHAR(MAX)) LIKE ? ORDER BY [locaTo]
- PASS | CWMS_MP.historique_trensfert.qtyToMove | int | selectable=True | filterable=True | operators=equals | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [qtyToMove] FROM [CWMS_MP].[dbo].[historique_trensfert] WHERE [qtyToMove] = ? ORDER BY [qtyToMove]
- PASS | CWMS_MP.historique_trensfert.clot | nvarchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [clot] FROM [CWMS_MP].[dbo].[historique_trensfert] WHERE CAST([clot] AS NVARCHAR(MAX)) LIKE ? ORDER BY [clot]
- PASS | CWMS_MP.historique_trensfert.date_transfert | datetime | selectable=True | filterable=True | operators=datetime_exact | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [date_transfert] FROM [CWMS_MP].[dbo].[historique_trensfert] WHERE [date_transfert] = CONVERT(datetime2(7), ?) ORDER BY [date_transfert]
- PASS | CWMS_MP.historique_trensfert_archive_20260324_125244.id | int | selectable=True | filterable=True | operators=equals | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [id] FROM [CWMS_MP].[dbo].[historique_trensfert_archive_20260324_125244] WHERE [id] = ? ORDER BY [id]
- PASS | CWMS_MP.historique_trensfert_archive_20260324_125244.cwar | nvarchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [cwar] FROM [CWMS_MP].[dbo].[historique_trensfert_archive_20260324_125244] WHERE CAST([cwar] AS NVARCHAR(MAX)) LIKE ? ORDER BY [cwar]
- PASS | CWMS_MP.historique_trensfert_archive_20260324_125244.item | nvarchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [item] FROM [CWMS_MP].[dbo].[historique_trensfert_archive_20260324_125244] WHERE CAST([item] AS NVARCHAR(MAX)) LIKE ? ORDER BY [item]
- PASS | CWMS_MP.historique_trensfert_archive_20260324_125244.locaFrom | nvarchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [locaFrom] FROM [CWMS_MP].[dbo].[historique_trensfert_archive_20260324_125244] WHERE CAST([locaFrom] AS NVARCHAR(MAX)) LIKE ? ORDER BY [locaFrom]
- PASS | CWMS_MP.historique_trensfert_archive_20260324_125244.locaTo | nvarchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [locaTo] FROM [CWMS_MP].[dbo].[historique_trensfert_archive_20260324_125244] WHERE CAST([locaTo] AS NVARCHAR(MAX)) LIKE ? ORDER BY [locaTo]
- PASS | CWMS_MP.historique_trensfert_archive_20260324_125244.qtyToMove | int | selectable=True | filterable=True | operators=equals | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [qtyToMove] FROM [CWMS_MP].[dbo].[historique_trensfert_archive_20260324_125244] WHERE [qtyToMove] = ? ORDER BY [qtyToMove]
- PASS | CWMS_MP.historique_trensfert_archive_20260324_125244.clot | nvarchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [clot] FROM [CWMS_MP].[dbo].[historique_trensfert_archive_20260324_125244] WHERE CAST([clot] AS NVARCHAR(MAX)) LIKE ? ORDER BY [clot]
- PASS | CWMS_MP.historique_trensfert_archive_20260324_125244.date_transfert | datetime | selectable=True | filterable=True | operators=datetime_exact | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [date_transfert] FROM [CWMS_MP].[dbo].[historique_trensfert_archive_20260324_125244] WHERE [date_transfert] = CONVERT(datetime2(7), ?) ORDER BY [date_transfert]
- PASS | CWMS_MP.historique_trensfert_archive_20260324_125244.date_archivage | datetime | selectable=True | filterable=True | operators=datetime_exact | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [date_archivage] FROM [CWMS_MP].[dbo].[historique_trensfert_archive_20260324_125244] WHERE [date_archivage] = CONVERT(datetime2(7), ?) ORDER BY [date_archivage]
- PASS | CWMS_MP.historique_trensfert_archive_20260324_125244.archive_by | nvarchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [archive_by] FROM [CWMS_MP].[dbo].[historique_trensfert_archive_20260324_125244] WHERE CAST([archive_by] AS NVARCHAR(MAX)) LIKE ? ORDER BY [archive_by]
- PASS | CWMS_MP.historique_trensfert_archive_20260324_125244.archive_reason | varchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [archive_reason] FROM [CWMS_MP].[dbo].[historique_trensfert_archive_20260324_125244] WHERE CAST([archive_reason] AS NVARCHAR(MAX)) LIKE ? ORDER BY [archive_reason]
- PASS | EDI_CWH_NOG.ASN_History.Id | int | selectable=True | filterable=True | operators=equals | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [Id] FROM [EDI_CWH_NOG].[dbo].[ASN_History] WHERE [Id] = ? ORDER BY [Id]
- PASS | EDI_CWH_NOG.ASN_History.FileName | nvarchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [FileName] FROM [EDI_CWH_NOG].[dbo].[ASN_History] WHERE CAST([FileName] AS NVARCHAR(MAX)) LIKE ? ORDER BY [FileName]
- PASS | EDI_CWH_NOG.ASN_History.XmlContent | nvarchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [XmlContent] FROM [EDI_CWH_NOG].[dbo].[ASN_History] WHERE CAST([XmlContent] AS NVARCHAR(MAX)) LIKE ? ORDER BY [XmlContent]
- PASS | EDI_CWH_NOG.ASN_History.UserName | nvarchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [UserName] FROM [EDI_CWH_NOG].[dbo].[ASN_History] WHERE CAST([UserName] AS NVARCHAR(MAX)) LIKE ? ORDER BY [UserName]
- PASS | EDI_CWH_NOG.ASN_History.CreatedAt | datetime | selectable=True | filterable=True | operators=datetime_exact | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [CreatedAt] FROM [EDI_CWH_NOG].[dbo].[ASN_History] WHERE [CreatedAt] = CONVERT(datetime2(7), ?) ORDER BY [CreatedAt]
- PASS | EDI_CWH_NOG.ASN_History.Status | nvarchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [Status] FROM [EDI_CWH_NOG].[dbo].[ASN_History] WHERE CAST([Status] AS NVARCHAR(MAX)) LIKE ? ORDER BY [Status]
- PASS | EDI_CWH_NOG.ASN_History.DocumentNumber | nvarchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [DocumentNumber] FROM [EDI_CWH_NOG].[dbo].[ASN_History] WHERE CAST([DocumentNumber] AS NVARCHAR(MAX)) LIKE ? ORDER BY [DocumentNumber]
- PASS | EDI_CWH_NOG.ASN_History.FileSize | bigint | selectable=True | filterable=True | operators=equals | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [FileSize] FROM [EDI_CWH_NOG].[dbo].[ASN_History] WHERE [FileSize] = ? ORDER BY [FileSize]
- PASS | UserManagementDB.Roles.RoleId | int | selectable=True | filterable=True | operators=equals | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [RoleId] FROM [UserManagementDB].[dbo].[Roles] WHERE [RoleId] = ? ORDER BY [RoleId]
- PASS | UserManagementDB.Roles.RoleName | nvarchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [RoleName] FROM [UserManagementDB].[dbo].[Roles] WHERE CAST([RoleName] AS NVARCHAR(MAX)) LIKE ? ORDER BY [RoleName]
- PASS | UserManagementDB.Roles.Description | nvarchar | selectable=True | filterable=True | operators=contains | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [Description] FROM [UserManagementDB].[dbo].[Roles] WHERE CAST([Description] AS NVARCHAR(MAX)) LIKE ? ORDER BY [Description]
- PASS | UserManagementDB.Roles.CreatedAt | datetime | selectable=True | filterable=True | operators=datetime_exact | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [CreatedAt] FROM [UserManagementDB].[dbo].[Roles] WHERE [CreatedAt] = CONVERT(datetime2(7), ?) ORDER BY [CreatedAt]
- PASS | UserManagementDB.Roles.UpdatedAt | datetime | selectable=True | filterable=True | operators=datetime_exact | parameterized=True | query_generated=SELECT DISTINCT TOP (1) [UpdatedAt] FROM [UserManagementDB].[dbo].[Roles] WHERE [UpdatedAt] = CONVERT(datetime2(7), ?) ORDER BY [UpdatedAt]