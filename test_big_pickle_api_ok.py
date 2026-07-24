import json
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from cofat_chat_api.agent_versions.v3_local import main_v3_local_agent as agent  # noqa: E402


ENDPOINT = "https://opencode.ai/zen/v1/chat/completions"
MODEL = "big-pickle"


def main() -> None:
    api_key = agent.env("LLM_API_KEY")
    timeout_seconds = int(agent.env("BIG_PICKLE_TIMEOUT_SECONDS", "45") or 45)
    max_retries = int(agent.env("BIG_PICKLE_MAX_RETRIES", "1") or 1)
    if not api_key or "PASTE" in api_key:
        raise SystemExit("FAIL: LLM_API_KEY absente")
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": "Réponds uniquement OK."},
            {"role": "user", "content": "OK"},
        ],
        "temperature": 0,
    }
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    last_error = None
    for attempt in range(1, max_retries + 2):
        started = time.perf_counter()
        status = "no_response"
        try:
            response = requests.post(ENDPOINT, headers=headers, json=payload, timeout=(10, timeout_seconds))
            status = response.status_code
            latency = time.perf_counter() - started
            print(f"model={MODEL} endpoint={ENDPOINT} timeout={timeout_seconds} tentative={attempt} HTTP status={status} latence={latency:.3f}s")
            if status in {401, 403}:
                raise SystemExit("FAIL: clé Big Pickle invalide ou non autorisée")
            response.raise_for_status()
            data = response.json()
            content = str(((data.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()
            report = {"ok": bool(content), "content": content, "status": status, "latency_seconds": latency}
            out = agent.BASE_DIR / "runtime" / "big_pickle_api_ok_test.json"
            out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
            print("Verdict: PASS")
            return
        except SystemExit:
            raise
        except Exception as exc:
            last_error = exc
            latency = time.perf_counter() - started
            print(f"model={MODEL} endpoint={ENDPOINT} timeout={timeout_seconds} tentative={attempt} HTTP status={status} latence={latency:.3f}s error={exc}")
            if attempt > max_retries:
                break
    raise SystemExit(f"FAIL: Big Pickle API indisponible après {max_retries + 1} tentatives: {last_error}")


if __name__ == "__main__":
    main()
