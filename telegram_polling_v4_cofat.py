import json
import os
import time
from pathlib import Path
from typing import Any, Dict, List

import requests
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parents[2]
LOCAL_DIR = Path(__file__).resolve().parent
load_dotenv(LOCAL_DIR / ".env.v4.cofat")
load_dotenv(BASE_DIR / ".env")

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
API_URL = os.getenv("COFAT_AGENT_API_URL", "http://127.0.0.1:8010").rstrip("/") + "/telegram/update"
STATE_FILE = BASE_DIR / "runtime/telegram_polling_state_v4.json"
POLL_TIMEOUT = int(os.getenv("TELEGRAM_POLL_TIMEOUT", "40"))
RETRY_SECONDS = int(os.getenv("TELEGRAM_POLL_RETRY_SECONDS", "3"))


def read_state() -> Dict[str, Any]:
    try:
        if STATE_FILE.exists():
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {"last_update_id": 0, "processed": []}


def write_state(state: Dict[str, Any]) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(STATE_FILE)


def telegram(method: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    r = requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/{method}", json=payload, timeout=POLL_TIMEOUT + 15)
    r.raise_for_status()
    data = r.json()
    if not data.get("ok"):
        raise RuntimeError(str(data))
    return data


def main() -> int:
    if not BOT_TOKEN:
        print("TELEGRAM_BOT_TOKEN missing")
        return 2
    telegram("deleteWebhook", {"drop_pending_updates": False})
    print("COFAT V4 polling started. Token hidden. API:", API_URL)
    while True:
        try:
            state = read_state()
            offset = int(state.get("last_update_id") or 0) + 1
            data = telegram("getUpdates", {"offset": offset, "timeout": POLL_TIMEOUT, "allowed_updates": ["message", "callback_query"]})
            updates: List[Dict[str, Any]] = data.get("result") or []
            processed = set(str(x) for x in state.get("processed", [])[-500:])
            for update in updates:
                update_id = int(update.get("update_id") or 0)
                if str(update_id) in processed:
                    continue
                requests.post(API_URL, json={"telegram_bot_token": BOT_TOKEN, "update": update}, timeout=130).raise_for_status()
                processed.add(str(update_id))
                state["last_update_id"] = max(int(state.get("last_update_id") or 0), update_id)
                state["processed"] = list(processed)[-500:]
                state["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
                write_state(state)
        except KeyboardInterrupt:
            print("Polling stopped")
            return 0
        except requests.exceptions.HTTPError as exc:
            status = exc.response.status_code if exc.response is not None else None
            if status == 409:
                print("Polling error 409: another getUpdates consumer is already active for this bot token.")
                print("Stop old n8n polling workflows, old Python polling windows, or any other bot instance using the same token.")
            else:
                print("Polling HTTP error:", exc)
            time.sleep(RETRY_SECONDS)
        except Exception as exc:
            print("Polling error:", exc)
            time.sleep(RETRY_SECONDS)


if __name__ == "__main__":
    raise SystemExit(main())
