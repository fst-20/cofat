# Compositional Natural Language Validation

Verdict: PASS

## 1. latest_label_empty_storagebin: PASS

message original: Donne la dernière étiquette sans StorageBin
[AI_RAW_PLAN]
```json
{
  "entity": "label",
  "action": "search",
  "requested_fields": [],
  "filters": [
    {
      "column": "StorageBin",
      "operator": "is_empty"
    }
  ],
  "time_filter": {
    "basis": null,
    "type": null,
    "raw_value": null,
    "start": null,
    "end": null,
    "inclusive_start": true,
    "inclusive_end": false
  },
  "order_by": [
    {
      "column": "CreatedDate",
      "direction": "DESC"
    },
    {
      "column": "IdEdi",
      "direction": "DESC"
    }
  ],
  "group_by": [],
  "aggregations": [],
  "distinct": false,
  "cardinality": "single",
  "limit": 1,
  "pagination": false,
  "context_operation": "new",
  "confidence": 0.95,
  "unresolved": []
}
```
[SEMANTIC_ATOMS]
```json
[
  "entity:label",
  "latest",
  "StorageBin:empty"
]
```
[MISSING_ATOMS]
```json
[]
```
[VALIDATED_PLAN]
```json
{
  "route": "generic_schema_query",
  "query_id": null,
  "database": "CWMS_MP",
  "table": "Label",
  "select": [
    "IdEdi",
    "PartNumber",
    "PartNumberBarcode",
    "Quantity",
    "PartDescription",
    "CartonWeight",
    "SupplierCode",
    "MfgDate",
    "ShipTo",
    "SupplierPN",
    "SerialNumber",
    "LicensePlateValue",
    "StorageBin",
    "CreatedDate",
    "ModifiedDate"
  ],
  "filters": [
    {
      "column": "StorageBin",
      "operator": "is_empty"
    }
  ],
  "requested_fields": [],
  "group_by": [],
  "aggregations": [],
  "distinct": false,
  "order_by": [
    {
      "column": "CreatedDate",
      "direction": "DESC"
    },
    {
      "column": "IdEdi",
      "direction": "DESC"
    }
  ],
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
[GENERATED_SQL]
```sql
SELECT TOP (1) [IdEdi], [PartNumber], [PartNumberBarcode], [Quantity], [PartDescription], [CartonWeight], [SupplierCode], [MfgDate], [ShipTo], [SupplierPN], [SerialNumber], [LicensePlateValue], [StorageBin], [CreatedDate], [ModifiedDate] FROM [CWMS_MP].[dbo].[Label] WHERE ([StorageBin] IS NULL OR LTRIM(RTRIM(CAST([StorageBin] AS NVARCHAR(4000)))) = '') ORDER BY [CreatedDate] DESC, [IdEdi] DESC
```
[SQL_PARAMS]
```json
[]
```
semantic_coverage: 100%
table: Label
returned_rows: 1
direct_sql_count: N/A
engine_count: N/A
sql_response_parity: true
direct_sql_rows:
```json
[]
```
engine_rows:
```json
[
  {
    "IdEdi": 350931,
    "PartNumber": "F0014763402",
    "PartNumberBarcode": "F0014763402",
    "Quantity": "24",
    "PartDescription": "SK4T-14A120-FBD (ICA TEXAS)",
    "CartonWeight": "2",
    "SupplierCode": "NGS710098",
    "MfgDate": "07/03/2026",
    "ShipTo": "YAZAKI NORTH AMERICA INC",
    "SupplierPN": "049603E",
    "SerialNumber": "300385126607006812",
    "LicensePlateValue": null,
    "StorageBin": null,
    "CreatedDate": "2026-07-03 01:24:33",
    "ModifiedDate": "2026-07-03 01:24:33"
  }
]
```
reponse Telegram:
```text
Recherche comprise : dernier étiquette sans StorageBin.

🏷️ Étiquettes trouvées

1. PartNumber : F0014763402
   SupplierPN : 049603E
   SerialNumber : 300385126607006812
   Description : SK4T-14A120-FBD (ICA TEXAS)
   Quantité : 24
   LicensePlate : (NULL dans SQL)
   StorageBin : (NULL dans SQL)
   Date : 2026-07-03 01:24:33

Source : dbo.Label
```

PASS/FAIL: PASS

## 2. asn_april_saved: PASS

message original: Donne les ASN créés le 1er avril 2026 avec Status = Saved
[AI_RAW_PLAN]
```json
{
  "entity": "asn",
  "action": "search",
  "requested_fields": [],
  "filters": [
    {
      "column": "Status",
      "operator": "=",
      "value": "Saved"
    }
  ],
  "time_filter": {
    "basis": "CreatedAt",
    "type": "day",
    "raw_value": "2026-04-01",
    "start": "2026-04-01 00:00:00",
    "end": "2026-04-02 00:00:00",
    "inclusive_start": true,
    "inclusive_end": false
  },
  "order_by": [],
  "group_by": [],
  "aggregations": [],
  "distinct": false,
  "cardinality": "multiple",
  "limit": 5,
  "pagination": true,
  "context_operation": "new",
  "confidence": 0.95,
  "unresolved": []
}
```
[SEMANTIC_ATOMS]
```json
[
  "entity:asn",
  "date",
  "Status:Saved"
]
```
[MISSING_ATOMS]
```json
[]
```
[VALIDATED_PLAN]
```json
{
  "route": "generic_schema_query",
  "query_id": null,
  "database": "EDI_CWH_NOG",
  "table": "ASN_History",
  "select": [
    "Id",
    "FileName",
    "DocumentNumber",
    "Status",
    "UserName",
    "CreatedAt",
    "FileSize",
    "XmlContent"
  ],
  "filters": [
    {
      "column": "Status",
      "operator": "=",
      "value": "Saved"
    }
  ],
  "requested_fields": [],
  "group_by": [],
  "aggregations": [],
  "distinct": false,
  "order_by": [],
  "page_size": 5,
  "language": "fr",
  "entity": "asn",
  "confidence": 0.95,
  "needs_clarification": false,
  "clarification_question": null,
  "temporal_scope": null,
  "temporal_basis": "CreatedAt",
  "cardinality": "multiple",
  "requested_limit": 5,
  "pagination_enabled": true
}
```
[GENERATED_SQL]
```sql
SELECT TOP (5) [Id], [FileName], [DocumentNumber], [Status], [UserName], [CreatedAt], [FileSize], [XmlContent] FROM [EDI_CWH_NOG].[dbo].[ASN_History] WHERE LTRIM(RTRIM(CAST([Status] AS NVARCHAR(4000)))) = ? AND [CreatedAt] >= CONVERT(datetime2(7), ?) AND [CreatedAt] < CONVERT(datetime2(7), ?)
```
[SQL_PARAMS]
```json
[
  "Saved",
  "2026-04-01 00:00:00",
  "2026-04-02 00:00:00"
]
```
semantic_coverage: 100%
table: ASN_History
returned_rows: 5
direct_sql_count: 14
engine_count: 14
sql_response_parity: true
direct_sql_rows:
```json
[
  {
    "Id": 18,
    "FileName": "ASN GM FIN.xlsx994.xml",
    "DocumentNumber": null,
    "Status": "Saved",
    "UserName": "MSLAVINSKI",
    "CreatedAt": "2026-04-01 14:52:58"
  },
  {
    "Id": 17,
    "FileName": "ASN GM FIN.xlsx995.xml",
    "DocumentNumber": null,
    "Status": "Saved",
    "UserName": "MSLAVINSKI",
    "CreatedAt": "2026-04-01 14:18:20"
  },
  {
    "Id": 16,
    "FileName": "ASN GM TOLEDO NG0000992.xml",
    "DocumentNumber": null,
    "Status": "Saved",
    "UserName": "CSEDANO",
    "CreatedAt": "2026-04-01 14:17:52"
  },
  {
    "Id": 15,
    "FileName": "ASN GM FLINT NG0000989.xml",
    "DocumentNumber": null,
    "Status": "Saved",
    "UserName": "CSEDANO",
    "CreatedAt": "2026-04-01 14:17:37"
  },
  {
    "Id": 14,
    "FileName": "ASN GM SILAO NG0000991.xml",
    "DocumentNumber": null,
    "Status": "Saved",
    "UserName": "CSEDANO",
    "CreatedAt": "2026-04-01 14:15:20"
  },
  {
    "Id": 13,
    "FileName": "ASN GM SILAO NG0000990.xml",
    "DocumentNumber": null,
    "Status": "Saved",
    "UserName": "CSEDANO",
    "CreatedAt": "2026-04-01 14:15:03"
  },
  {
    "Id": 12,
    "FileName": "ASN NG0000979 LANSING.xml",
    "DocumentNumber": null,
    "Status": "Saved",
    "UserName": "CBASURTO",
    "CreatedAt": "2026-04-01 14:11:06"
  },
  {
    "Id": 11,
    "FileName": "ASN NG0000980 LANSING.xml",
    "DocumentNumber": null,
    "Status": "Saved",
    "UserName": "CBASURTO",
    "CreatedAt": "2026-04-01 14:10:46"
  },
  {
    "Id": 10,
    "FileName": "ASN NG0000981 DAKKOTA.xml",
    "DocumentNumber": null,
    "Status": "Saved",
    "UserName": "CBASURTO",
    "CreatedAt": "2026-04-01 14:10:24"
  },
  {
    "Id": 9,
    "FileName": "ASN NG0000978 SH.xml",
    "DocumentNumber": null,
    "Status": "Saved",
    "UserName": "CBASURTO",
    "CreatedAt": "2026-04-01 14:08:04"
  },
  {
    "Id": 8,
    "FileName": "ASN NG0000977 SH.xml",
    "DocumentNumber": null,
    "Status": "Saved",
    "UserName": "CBASURTO",
    "CreatedAt": "2026-04-01 14:07:42"
  },
  {
    "Id": 7,
    "FileName": "ASN GM FIN.xlsx985.xml",
    "DocumentNumber": null,
    "Status": "Saved",
    "UserName": "MSLAVINSKI",
    "CreatedAt": "2026-04-01 13:58:10"
  },
  {
    "Id": 6,
    "FileName": "ASN GM FIN.xlsx984.xml",
    "DocumentNumber": null,
    "Status": "Saved",
    "UserName": "MSLAVINSKI",
    "CreatedAt": "2026-04-01 13:57:33"
  },
  {
    "Id": 5,
    "FileName": "ASN GM SILAO NG0000993.xml",
    "DocumentNumber": null,
    "Status": "Saved",
    "UserName": "CSEDANO",
    "CreatedAt": "2026-04-01 13:46:34"
  }
]
```
engine_rows:
```json
[
  {
    "Id": 18,
    "FileName": "ASN GM FIN.xlsx994.xml",
    "DocumentNumber": "NG0000994",
    "Status": "Saved",
    "UserName": "MSLAVINSKI",
    "CreatedAt": "2026-04-01 14:52:58"
  },
  {
    "Id": 17,
    "FileName": "ASN GM FIN.xlsx995.xml",
    "DocumentNumber": "NG0000995",
    "Status": "Saved",
    "UserName": "MSLAVINSKI",
    "CreatedAt": "2026-04-01 14:18:20"
  },
  {
    "Id": 16,
    "FileName": "ASN GM TOLEDO NG0000992.xml",
    "DocumentNumber": "NG0000992",
    "Status": "Saved",
    "UserName": "CSEDANO",
    "CreatedAt": "2026-04-01 14:17:52"
  },
  {
    "Id": 15,
    "FileName": "ASN GM FLINT NG0000989.xml",
    "DocumentNumber": "NG0000989",
    "Status": "Saved",
    "UserName": "CSEDANO",
    "CreatedAt": "2026-04-01 14:17:37"
  },
  {
    "Id": 14,
    "FileName": "ASN GM SILAO NG0000991.xml",
    "DocumentNumber": "NG0000991",
    "Status": "Saved",
    "UserName": "CSEDANO",
    "CreatedAt": "2026-04-01 14:15:20"
  }
]
```
reponse Telegram:
```text
Recherche comprise : ASN Status Saved période 2026-04-01.

🚚 ASN / Livraison

1. ID : 18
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

2. ID : 17
   Document : NG0000995
   Status : Saved
   Fichier : ASN GM FIN.xlsx995.xml
   Exporté par : MSLAVINSKI
   Date création : 2026-04-01 14:18:20
   Client : 51609-GMPT SPRING HILL
   Fournisseur : CWH inc
   Livraison : 2026-04-01
   Référence : 4D1N0026
   Transporteur : Juzni Vetar Logistics
   Article : 12692005 / ClientPart : 000049331E
   Quantité livrée : 3528
   Taille : (NULL dans SQL)

3. ID : 16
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
   Transporteur : INNOVATIVE L
```

PASS/FAIL: PASS
