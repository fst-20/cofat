# CWH-LINQ / API COFAT

Dans ce projet, la base SQL COFAT reste en lecture seule. Le bot ne doit pas écrire directement dans SQL Server.

La couche API sert à :
- lire les rôles depuis dbo.Roles ;
- vérifier les informations de palettes, labels, ASN et DELFOR ;
- calculer les statistiques ;
- détecter les anomalies ;
- envoyer des réponses simples dans Telegram.

En production, il suffit de changer les informations de connexion SQL ou l'URL API dans n8n INIT CONFIG.
