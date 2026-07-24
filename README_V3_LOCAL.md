# COFAT Smart Copilot V3 Local AI Agent

Version séparée pour test local. Elle ne modifie pas les anciennes versions.

1. Copier `.env.v3.local.example` vers `.env.v3.local`.
2. Renseigner `TELEGRAM_BOT_TOKEN` et `LLM_API_KEY`.
3. Importer `n8n/cofat_smart_copilot_v3_LOCAL_AI_AGENT.json` dans n8n.
4. Activer le workflow n8n.
5. Lancer `run_v3_local_agent.bat`.

DELFOR/CSR est désactivé dans cette version.

Tests rapides : `/start`, choisir Viewer, `guide`, `donne la dernière palette`, `donne le dernier ASN`, `sortir`.
