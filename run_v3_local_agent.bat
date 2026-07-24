@echo off
setlocal
cd /d "%~dp0"
set ROOT_DIR=%~dp0..\..\..
set N8N_PORT=5678
set "N8N_CMD=C:\Users\MSI\AppData\Roaming\npm\n8n.cmd"
if not exist ".env.v3.local" (
  echo Copy .env.v3.local.example to .env.v3.local and fill TELEGRAM_BOT_TOKEN / LLM_API_KEY first.
  pause
  exit /b 1
)
start "COFAT V3 API 8010" cmd /k "py -3 -m uvicorn main_v3_local_agent:app --host 0.0.0.0 --port 8010"
timeout /t 3 >nul

if exist "%N8N_CMD%" (
  start "COFAT V3 n8n 5678" /D "%ROOT_DIR%" cmd /k call "%N8N_CMD%" start
) else (
  where n8n >nul 2>nul
  if %errorlevel%==0 (
    start "COFAT V3 n8n 5678" /D "%ROOT_DIR%" cmd /k n8n start
  ) else (
    where npx >nul 2>nul
    if %errorlevel%==0 (
      start "COFAT V3 n8n 5678" /D "%ROOT_DIR%" cmd /k npx n8n start
    ) else (
      echo [WARNING] n8n not found: %N8N_CMD%
      echo [WARNING] n8n and npx not found in PATH. Start n8n manually.
    )
  )
)
timeout /t 6 >nul

start "COFAT V3 Telegram Polling" cmd /k "py -3 telegram_polling_v3_local.py"
echo API: http://127.0.0.1:8010/health
echo n8n: http://localhost:5678
echo n8n webhook expected: http://127.0.0.1:5678/webhook/cofat-ai-agent-local-v3
echo IMPORTANT: deactivate old Telegram polling workflows before using this poller.
pause
