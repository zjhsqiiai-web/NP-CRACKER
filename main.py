import asyncio
import json
import os
import random
import string
import sys
import time
import uuid
from urllib.parse import quote

import websockets

# ===== CONFIG (override via Railway Variables) =====
CONNECTIONS   = int(os.environ.get("NP_CONNECTIONS", "8"))    # parallel fake users
INTERVAL_BASE = float(os.environ.get("NP_INTERVAL", "0.35"))  # per-connection delay
DISPLAY_POOL  = [
    "🟥FORB1D🟥",
    "🚨FORB1D🚨",
    "⬛FORB1D⬛",
    "⚠️FORB1D⚠️",
    "🟨FORB1D🟨",
    "🔴FORB1D🔴",
    "FORB1D",
    "FORB1D_FORB1D",
]
SERVER_A = "wss://server1.vpacc1122.workers.dev/ws"
SERVER_B = "wss://server2-dot.guys30341.workers.dev/ws"
HEADERS  = {"User-Agent": "Roblox/WinInet"}

MESSAGES = [
    "HACKED BY FORBID, DISCORD: forbidking",
]
# ===================================================

# ---------- fake identity generators ----------
_ADJ  = ["dark", "real", "king", "xd", "itz", "pro", "ultra", "shadow", "crimson",
         "frost", "neon", "cyber", "nova", "wild", "iron", "lazy", "toxic", "silent",
         "happy", "dead", "sad", "lost", "crazy", "chill"]
_NOUN = ["tiger", "wolf", "ghost", "blade", "storm", "fire", "moon", "star", "night",
         "knight", "hunter", "sniper", "gamer", "boss", "raptor", "ember", "byte",
         "void", "zero", "pixel", "reaper", "viper", "hawk", "skull"]

def gen_username() -> str:
    """Looks like a plausible Roblox username (not a real account)."""
    style = random.randint(0, 2)
    if style == 0:
        # e.g. darkwolf_4821
        return f"{random.choice(_ADJ)}{random.choice(_NOUN)}_{random.randint(100,9999)}"
    if style == 1:
        # e.g. xX_Shadow420_Xx  -> keep under Roblox limits
        return f"{random.choice(_ADJ)}{random.choice(_NOUN)}{random.randint(10,99999)}"
    # e.g. pLay3r_9c2f
    a = ''.join(random.choices(string.ascii_lowercase, k=random.randint(4, 7)))
    b = ''.join(random.choices(string.digits + string.ascii_lowercase, k=random.randint(3, 5)))
    return f"{a}_{b}"

def gen_job_id() -> str:
    return str(uuid.uuid4())

def current_window() -> int:
    return int(time.time() // 43200)

def ws_url(username: str, job_id: str) -> str:
    base = SERVER_A if current_window() % 2 == 0 else SERVER_B
    return f"{base}?username={quote(username)}&jobId={quote(job_id, safe='')}"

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

# ---------- one fake user ----------
async def fake_user(worker_id: int):
    username = gen_username()
    job_id   = gen_job_id()
    display  = random.choice(DISPLAY_POOL)

    url = ws_url(username, job_id)
    ws = await connect_ws(url)
    print(f"[u{worker_id:02d}] {username} | jobId={job_id[:8]}…", flush=True)

    start_window = current_window()

    async def drain():
        try:
            async for raw in ws:
                # Keep last line tiny so logs don't bloat
                t = raw if isinstance(raw, str) else raw.decode("utf-8", "ignore")
                if '"type":"message"' in t:
                    pass  # don't print every echo — just discard
        except Exception:
            pass

    drain_task = asyncio.create_task(drain())

    try:
        n = 0
        while True:
            if current_window() != start_window:
                print(f"[u{worker_id:02d}] 12h rotation", flush=True)
                break

            n += 1
            msg = random.choice(MESSAGES)
            payload = json.dumps(
                {
                    "message": msg,
                    "type": "send",
                    "jobId": job_id,
                    "recipient": "",
                    "displayName": display,
                },
                separators=(",", ":"),
                ensure_ascii=False,
            )
            await ws.send(payload)

            # jitter so workers desync naturally
            await asyncio.sleep(INTERVAL_BASE + random.uniform(0, 0.15))
    finally:
        drain_task.cancel()
        try:
            await ws.close()
        except Exception:
            pass

# ---------- supervisor: keep N workers alive forever ----------
async def keep_alive(worker_id: int):
    backoff = 1.0
    while True:
        try:
            await fake_user(worker_id)
            backoff = 1.0
        except asyncio.CancelledError:
            raise
        except Exception as e:
            print(f"[u{worker_id:02d}] drop: {type(e).__name__}: {e}", flush=True)
        await asyncio.sleep(backoff)
        backoff = min(backoff * 2, 15.0)

async def main():
    print(f"[*] Spawning {CONNECTIONS} workers · {INTERVAL_BASE}s/cnx · "
          f"~{CONNECTIONS / INTERVAL_BASE:.1f} msg/s ≈ "
          f"{int(CONNECTIONS / INTERVAL_BASE * 60)} msg/min", flush=True)
    await asyncio.gather(*[keep_alive(i) for i in range(CONNECTIONS)])

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[*] Stopped.", flush=True)
        sys.exit(0)
