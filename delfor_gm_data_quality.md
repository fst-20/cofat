# DELFOR GM - qualité des données CSR

DELFOR GM contient les demandes client, prévisions ou besoins de livraison.

Les champs importants :
- CustomerCode : code client.
- PartNumber : référence client.
- CustomerPart : article côté client.
- t_aitc : référence client utilisée dans le mapping.
- t_item : article COFAT.
- QuantityValue : quantité.
- DeliveryDate : date de livraison.

Règle métier importante :
On ne doit pas alerter ligne par ligne, car DELFOR contient beaucoup de répétitions normales.
Le système doit regrouper les problèmes par : CustomerCode + PartNumber + CustomerPart + t_aitc + t_item.

Alertes importantes :
1. t_item vide : article COFAT manquant.
2. t_aitc vide : référence client manquante.
3. t_aitc différent de PartNumber : mapping à vérifier.
4. même PartNumber client lié à plusieurs t_item COFAT.
5. même t_item COFAT lié à plusieurs PartNumber client.

Action CSR : vérifier la correspondance article client / article COFAT avant validation.
