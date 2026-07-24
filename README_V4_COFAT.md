# COFAT Smart Copilot V4 COFAT AI Agent

Version serveur COFAT séparée. Elle ne modifie pas les anciennes versions.

1. Copier `.env.v4.cofat.example` vers `.env.v4.cofat`.
2. Renseigner `SQL_SERVER`, `SQL_USERNAME`, `SQL_PASSWORD`, `TELEGRAM_BOT_TOKEN`, `LLM_API_KEY`.
3. Importer `n8n/cofat_smart_copilot_v4_COFAT_AI_AGENT.json` dans n8n.
4. Activer le workflow n8n.
5. Lancer `run_v4_cofat_agent.bat`.

L'API écoute sur `0.0.0.0:8010`.
Depuis le serveur : `http://127.0.0.1:8010/health`.
Depuis le réseau : `http://172.20.73.27:8010/health`.

DELFOR/CSR est désactivé dans cette version.
