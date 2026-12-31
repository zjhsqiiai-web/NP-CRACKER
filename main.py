import asyncio
import json
import os
import random
import sys
import time
from urllib.parse import quote

import websockets

# ===== CONFIG (override via Railway Variables) =====
USERNAME = os.environ.get("NP_USERNAME", "forbidoxcomeback")
JOB_ID   = os.environ.get("NP_JOB_ID", "640bf764-acfe-4a71-813b-beb7cfbc592e")
# Emoji-bombed display name — this is what shows as sender in chat
DISPLAY  = os.environ.get("NP_DISPLAY", "🟥FORB1D🟥")
# Fastest safe interval (seconds). 0.8 ≈ 75/min. Lower = faster but Roblox will rate-limit.
INTERVAL = float(os.environ.get("NP_INTERVAL", "0.8"))

SERVER_A = "wss://server1.vpacc1122.workers.dev/ws"
SERVER_B = "wss://server2-dot.guys30341.workers.dev/ws"

# Big, loud, emoji-heavy messages
MESSAGES = [
    "🟥🟥🟥 FORB1D 🟥🟥🟥🟥🟥🟥 FORB1D 🟥🟥🟥🟥🟥🟥 FORB1D 🟥🟥🟥🟥🟥🟥 FORB1D 🟥🟥🟥🟥🟥🟥 FORB1D 🟥🟥🟥🟥🟥🟥 FORB1D 🟥🟥🟥🟥🟥🟥 FORB1D 🟥🟥🟥🟥🟥🟥 FORB1D 🟥🟥🟥🟥🟥🟥 FORB1D 🟥🟥🟥🟥🟥🟥 FORB1D 🟥🟥🟥🟥🟥🟥 FORB1D 🟥🟥🟥🟥🟥🟥 FORB1D 🟥🟥🟥🟥🟥🟥 FORB1D 🟥🟥🟥🟥🟥🟥 FORB1D 🟥🟥🟥🟥🟥🟥 FORB1D 🟥🟥🟥🟥🟥🟥 FORB1D 🟥🟥🟥🟥🟥🟥 FORB1D 🟥🟥🟥🟥🟥🟥 FORB1D 🟥🟥🟥🟥🟥🟥 FORB1D 🟥🟥🟥🟥🟥🟥 FORB1D 🟥🟥🟥🟥🟥🟥 FORB1D 🟥🟥🟥🟥🟥🟥 FORB1D 🟥🟥🟥🟥🟥🟥 FORB1D 🟥🟥🟥🟥🟥🟥 FORB1D 🟥🟥🟥🟥🟥🟥 FORB1D 🟥🟥🟥🟥🟥🟥 FORB1D 🟥🟥🟥🟥🟥🟥 FORB1D 🟥🟥🟥🟥🟥🟥 FORB1D 🟥🟥🟥🟥🟥🟥 FORB1D 🟥🟥🟥🟥🟥🟥 FORB1D 🟥🟥🟥🟥🟥🟥 FORB1D 🟥🟥🟥",
    "🚨 FORB1D FORB1D FORB1D 🚨",
    "FORB1D FORB1D FORB1D FORB1D FORB1D",
    "⬛⬛⬛ FORB1D ⬛⬛⬛",
    "🔴 FORB1D EVERYWHERE 🔴",
    "⚠️ FORB1D ⚠️ FORB1D ⚠️ FORB1D ⚠️",
    "🟨🟨 FORB1D 🟨🟨 FORB1D 🟨🟨",
    "🟥 FORB1D 🟥 FORB1D 🟥 FORB1D 🟥",
]
# ===================================================

HEADERS = {"User-Agent": "Roblox/WinInet"}

def current_window() -> int:
    return int(time.time() // 43200)

def get_ws_url() -> str:
    base = SERVER_A if current_window() % 2 == 0 else SERVER_B
    return f"{base}?username={quote(USERNAME)}&jobId={quote(JOB_ID, safe='')}"

async def connect_ws(url: str):
    try:
        return await websockets.connect(
            url, additional_headers=HEADERS,
            ping_interval=20, ping_timeout=20, close_timeout=5, max_size=2**20,
        )
    except TypeError:
        return await websockets.connect(
            url, extra_headers=HEADERS,
            ping_interval=20, ping_timeout=20, close_timeout=5, max_size=2**20,
        )

async def reader(ws):
    try:
        async for raw in ws:
            text = raw if isinstance(raw, str) else raw.decode("utf-8", "ignore")
            # Truncate to keep logs small (no OOM risk — we don't accumulate)
            print(f"[<] {text[:160]}", flush=True)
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
            if current_window() != start_window:
                print("[*] 12h rotation — reconnecting", flush=True)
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
                ensure_ascii=False,  # keep emoji as real characters
            )

            await ws.send(payload)
            print(f"[>] #{idx} {msg[:40]} ({len(payload)}B)", flush=True)

            # Small jitter so it's not perfectly robotic
            await asyncio.sleep(INTERVAL + random.uniform(0, 0.15))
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
            backoff = 1.0
        except asyncio.CancelledError:
            print("[*] Shutdown requested", flush=True)
            break
        except Exception as e:
            print(f"[!] {type(e).__name__}: {e}", flush=True)
            print(f"[*] Reconnecting in {backoff:.1f}s...", flush=True)
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 5.0)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[*] Stopped.", flush=True)
        sys.exit(0)
