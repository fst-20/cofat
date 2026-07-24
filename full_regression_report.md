# Full Regression Report

Verdict: FAIL
Passed: 19/20

## greeting_pt: PASS
Message: Bom dia
Route: greeting

## thanks_jp: PASS
Message: arigatou
Route: greeting

## derja_palettes_hier: PASS
Message: chnowa 5raj ilbere7 mel palettes
Route: generic_schema_query

## palette_full: FAIL
Message: Donner toutes les informations sur la palette 260100012
Route: generic_schema_query
Failures:
- missing Status2 : 0

## ng_commande_sql: PASS
Message: donner des informations sur le numéro de commande NG0000266
Route: generic_schema_query

## transfer_cwh: PASS
Message: Donner toutes les informations sur les mouvements du dépôt CWH
Route: generic_schema_query

## asn_xml_file: PASS
Message: Donner toutes les informations sur ASN GM SILAO NG0000993.xml
Route: generic_schema_query

## xml_direct: PASS
Message: <?xml version="1.0"?><ASN><Header><DocumentNumber>NG0000993</DocumentNumber></Header><Supplier><SupplierName>CWH inc</SupplierName></Supplier><Customer><CustomerName>GM DM SILAO ENGINE</CustomerName></Customer><Shipment><DeliveryDate>2026-04-01</DeliveryDate><Transport><CarrierName>Bony Transportation Inc</CarrierName></Transport><Package><Items><Item><PartNumber>12749978</PartNumber><CustomerPart>000049672</CustomerPart><DeliveredQuantity>3888</DeliveredQuantity></Item></Items></Package></Shipment></ASN>
Route: xml_direct_parse

## ng_clarify: PASS
Message: donne moi NG0000995
Route: clarification

## palettes_hier_no_context: PASS
Message: les palettes qui sortent hier
Route: generic_schema_query

## help_usage: PASS
Message: je comprends pas comment utiliser ce chat
Route: help_usage

## partnumber_pagination: PASS
Message: Donner toutes les informations sur partnumber 12728151
Route: generic_schema_query

## ng_then_palette: PASS
Message: donne moi NG0000995 -> PALETTE
Route: clarification

## ng_then_asn: PASS
Message: donne moi NG0000995 -> ASN
Route: clarification

## xml_context_reuse: PASS
Message: donner les informations sur ce fichier XML
Route: generic_schema_query

## sql_empty_and_zero_format: PASS
Message: format SQL values
Route: formatter

## dynamic_asn_file: PASS
Message: ASN GM SILAO NG0000993.xml -> ASN GM FIN.xlsx984.xml
Route: generic_schema_query

## dynamic_command: PASS
Message: commande NG0000266 -> commande NG0000995
Route: generic_schema_query

## dynamic_palette: PASS
Message: palette 260100012 -> palette 260700023
Route: generic_schema_query

## dynamic_partnumber: PASS
Message: partnumber 12728151 -> partnumber 12692005
Route: generic_schema_query
