import asyncio
import json
import os
import random
import string
import sys
import time
import uuid
from urllib.parse import quote

import aiohttp
import websockets

# ===== CONFIG =====
MESSAGE = os.environ.get("NP_MESSAGE", "🟥🟥🟥 FORB1D 🟥🟥🟥")
WORKERS = int(os.environ.get("NP_WORKERS", "20"))

# Fast-updating sources (validated & updated frequently)
PROXY_SOURCES = [
    "https://raw.githubusercontent.com/komutan234/Proxy-List-Free/main/proxies/http.txt",  # Updated every 1-2 min[reference:0]
    "https://raw.githubusercontent.com/xyzs996/free-proxy-health-list/main/all.txt",  # Verified every 30 min[reference:1]
    "https://raw.githubusercontent.com/sakha1370/OpenRay/refs/heads/main/output/all_valid_proxies.txt",  # Hourly tested
]

SERVER_A = "wss://server1.vpacc1122.workers.dev/ws"
SERVER_B = "wss://server2-dot.guys30341.workers.dev/ws"
HEADERS = {"User-Agent": "Roblox/WinInet"}

DISPLAYS = [
    "🟥FORB1D🟥", "🚨FORB1D🚨", "⬛FORB1D⬛", "⚠️FORB1D⚠️",
    "🟨FORB1D🟨", "🔴FORB1D🔴", "FORB1D", "FORB1D!!", "FORBID",
]

# --- proxy pool ---
PROXIES = []
PROXY_LOCK = asyncio.Lock()


async def load_and_validate_proxies():
    """Fetch proxies from multiple sources and validate them with real WS connections."""
    raw_proxies = set()
    async with aiohttp.ClientSession() as session:
        for url in PROXY_SOURCES:
            try:
                async with session.get(url, timeout=10) as r:
                    text = await r.text()
                    for line in text.splitlines():
                        line = line.strip()
                        if line and not line.startswith("#") and ":" in line:
                            raw_proxies.add(line)
            except Exception as e:
                print(f"[proxies] fetch failed {url[:50]}: {e}", flush=True)

    print(f"[proxies] collected {len(raw_proxies)} raw candidates", flush=True)

    # Test up to 300 candidates in parallel (faster, less RAM)
    candidates = random.sample(list(raw_proxies), min(300, len(raw_proxies)))

    async def test_one(proxy_addr):
        # Determine protocol
        proto = "socks5" if "socks5" in proxy_addr else "http"
        proxy_url = f"{proto}://{proxy_addr}" if "://" not in proxy_addr else proxy_addr
        try:
            # Test directly against the actual WS server
            ws = await websockets.connect(
                f"{SERVER_A}?username=test&jobId=test",
                proxy=proxy_url,
                open_timeout=3,
                ping_interval=None,
                close_timeout=1,
            )
            await ws.close()
            return proxy_url
        except Exception:
            return None

    results = await asyncio.gather(*[test_one(p) for p in candidates])
    alive = [p for p in results if p]

    async with PROXY_LOCK:
        PROXIES = alive
    print(f"[proxies] alive after WS validation: {len(alive)}", flush=True)


async def get_proxy():
    async with PROXY_LOCK:
        return random.choice(PROXIES) if PROXIES else None


# --- identity generators (same as before) ---
_ADJ = ["dark","real","king","xd","itz","pro","ultra","shadow","crimson","frost","neon","cyber","nova","wild","iron","lazy","toxic","silent","happy","dead","cool","epic","mad","big","red","gold","evil","swift","vivid","rapid"]
_NOUN = ["tiger","wolf","ghost","blade","storm","fire","moon","star","night","knight","hunter","sniper","gamer","boss","raptor","ember","byte","void","zero","pixel","reaper","viper","hawk","skull","fox","bear","lion","panda","dragon","phoenix"]

def gen_username():
    s = random.randint(0, 6)
    if s == 0: return f"{random.choice(_ADJ)}{random.choice(_NOUN)}_{random.randint(100,99999)}"
    if s == 1: return f"xX_{random.choice(_ADJ).title()}{random.randint(10,9999)}_Xx"
    if s == 2: return f"{random.choice(_ADJ)}_{random.choice(_NOUN)}{random.randint(1,999)}"
    if s == 3:
        a = ''.join(random.choices("abcdefghijklmnopqrstuvwxyz", k=random.randint(4, 8)))
        return f"{a}{random.randint(10,99999)}"
    if s == 4:
        a = random.choice(_ADJ).replace('a','4').replace('e','3').replace('i','1').replace('o','0')
        return f"{a}_{random.choice(_NOUN)}{random.randint(1,99)}"
    if s == 5: return f"{random.choice(_ADJ).title()}{random.choice(_NOUN).title()}Xx"
    names = ["jake","alex","mike","john","lily","emma","sara","noah","maya","ryan"]
    return f"{random.choice(names)}{random.randint(10,9999)}"

def ws_url(username, job_id):
    base = SERVER_A if int(time.time() // 43200) % 2 == 0 else SERVER_B
    return f"{base}?username={quote(username)}&jobId={quote(job_id, safe='')}"


async def connect_ws(url, proxy=None):
    kwargs = dict(
        additional_headers=HEADERS,
        ping_interval=None,
        ping_timeout=None,
        open_timeout=6,
        close_timeout=1,
        max_size=2**20,
    )
    if proxy:
        kwargs["proxy"] = proxy
    try:
        return await websockets.connect(url, **kwargs)
    except TypeError:
        kwargs.pop("proxy", None)
        return await websockets.connect(url, **kwargs)


STATS = {"ok": 0, "fail": 0, "t0": time.time()}


async def worker(worker_id):
    while True:
        username = gen_username()
        job_id = str(uuid.uuid4())
        display = random.choice(DISPLAYS)
        url = ws_url(username, job_id)
        proxy = await get_proxy()

        try:
            ws = await connect_ws(url, proxy)
            try:
                payload = json.dumps(
                    {
                        "message": MESSAGE,
                        "type": "send",
                        "jobId": job_id,
                        "recipient": "",
                        "displayName": display,
                    },
                    separators=(",", ":"),
                    ensure_ascii=False,
                )
                await ws.send(payload)
                STATS["ok"] += 1
            finally:
                try: await ws.close()
                except Exception: pass
        except Exception:
            STATS["fail"] += 1
            await asyncio.sleep(0.5)

        await asyncio.sleep(random.uniform(0.02, 0.08))


async def stats_loop():
    while True:
        await asyncio.sleep(5)
        el = time.time() - STATS["t0"]
        rate = STATS["ok"] / el if el > 0 else 0
        print(
            f"[stats] ok={STATS['ok']} fail={STATS['fail']} "
            f"{rate:.1f}/s ({rate*60:.0f}/min) | proxies={len(PROXIES)}",
            flush=True,
        )


async def main():
    print(f"[*] message={MESSAGE!r} workers={WORKERS}", flush=True)

    # Load & validate proxies before starting workers
    await load_and_validate_proxies()

    if not PROXIES:
        print("[!] No live proxies found. Running without proxy (direct)...", flush=True)

    workers = [asyncio.create_task(worker(i)) for i in range(WORKERS)]
    stats = asyncio.create_task(stats_loop())

    # Refresh proxy pool every 10 minutes
    async def refresh_loop():
        while True:
            await asyncio.sleep(600)
            await load_and_validate_proxies()
    asyncio.create_task(refresh_loop())

    try:
        await asyncio.gather(*workers)
    finally:
        stats.cancel()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[*] stopped", flush=True)
        sys.exit(0)
