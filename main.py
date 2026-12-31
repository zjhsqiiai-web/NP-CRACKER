import asyncio
import json
import os
import random
import sys
import time
from urllib.parse import quote

import websockets

# ===== CONFIG (edit here OR set Railway Variables) =====
USERNAME = os.environ.get("NP_USERNAME", "forbidoxcomeback")
JOB_ID   = os.environ.get("NP_JOB_ID", "640bf764-acfe-4a71-813b-beb7cfbc592e")
DISPLAY  = os.environ.get("NP_DISPLAY", "FORB1D")
INTERVAL = float(os.environ.get("NP_INTERVAL", "2.0"))  # seconds between sends

SERVER_A = "wss://server1.vpacc1122.workers.dev/ws"
SERVER_B = "wss://server2-dot.guys30341.workers.dev/ws"

MESSAGES = [
    "forbid",
    "FORBID",
    "forbid everywhere",
    "FORB1D",
    "FORBID FORBID FORBID",
    "forbid forbid forbid",
]
# ======================================================

HEADERS = {"User-Agent": "Roblox/WinInet"}


def current_window() -> int:
    return int(time.time() // 43200)


def get_ws_url() -> str:
    base = SERVER_A if current_window() % 2 == 0 else SERVER_B
    return f"{base}?username={quote(USERNAME)}&jobId={quote(JOB_ID, safe='')}"


async def connect_ws(url: str):
    # Compatible with websockets v12–v14+
    try:
        return await websockets.connect(
            url,
            additional_headers=HEADERS,
            ping_interval=20,
            ping_timeout=20,
            close_timeout=5,
            max_size=2**20,
        )
    except TypeError:
        return await websockets.connect(
            url,
            extra_headers=HEADERS,
            ping_interval=20,
            ping_timeout=20,
            close_timeout=5,
            max_size=2**20,
        )


async def reader(ws):
    try:
        async for raw in ws:
            text = raw if isinstance(raw, str) else raw.decode("utf-8", "ignore")
            print(f"[<] {text[:200]}", flush=True)
    except Exception as e:
        print(f"[reader] closed: {e}", flush=True)


async def session_loop():
    url = get_ws_url()
    print(f"[*] Connecting: {url}", flush=True)
    ws = await connect_ws(url)
    print("[+] Connected!", flush=True)

    start_window = current_window()
    read_task = asyncio.create_task(reader(ws))

    idx = 0
    try:
        while True:
            # Auto-switch server every 12h window
            if current_window() != start_window:
                print("[*] 12h rotation — reconnecting to new server", flush=True)
                break

            idx += 1
            msg = MESSAGES[(idx - 1) % len(MESSAGES)]
            payload = json.dumps(
                {
                    "message": msg,
                    "type": "send",
                    "jobId": JOB_ID,
                    "recipient": "",
                    "displayName": DISPLAY,
                },
                separators=(",", ":"),
            )

            await ws.send(payload)
            print(f"[>] #{idx} {msg} ({len(payload)}B)", flush=True)

            # Slight jitter so it looks less robotic / avoids exact sync
            await asyncio.sleep(INTERVAL + random.uniform(0, 0.25))
    finally:
        read_task.cancel()
        try:
            await ws.close()
        except Exception:
            pass


async def main():
    backoff = 1.0
    while True:
        try:
            await session_loop()
            backoff = 1.0  # reset on clean rotation
        except asyncio.CancelledError:
            print("[*] Shutdown requested", flush=True)
            break
        except Exception as e:
            print(f"[!] Error: {type(e).__name__}: {e}", flush=True)
            print(f"[*] Reconnecting in {backoff:.1f}s...", flush=True)
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 5.0)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[*] Stopped by user.", flush=True)
        sys.exit(0)
