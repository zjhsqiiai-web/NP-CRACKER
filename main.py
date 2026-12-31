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

# ===== LOCKED STYLE =====
BASE_MESSAGE = (
    "████████████████████\n"
    "    FORB1D\n"
    "    D1SCORD: forbidking\n"
    "████████████████████"
)

MSG_INTERVAL  = float(os.environ.get("NP_MSG_INTERVAL", "0.2"))
CONN_LIFETIME = float(os.environ.get("NP_CONN_LIFETIME", "55"))
CONN_COOLDOWN = float(os.environ.get("NP_CONN_COOLDOWN", "2.0"))
CONNECTIONS   = int(os.environ.get("NP_CONNECTIONS", "6"))
USE_VARY      = os.environ.get("NP_VARY", "1") != "0"

SERVERS = [
    "wss://server1.vpacc1122.workers.dev/ws",
    "wss://server2-dot.guys30341.workers.dev/ws",
]
HEADERS = {"User-Agent": "Roblox/WinInet"}

DISPLAY_POOL = [
    "forbidking", "FORB1D", "ForbidKing", "forbid_king",
    "FORBID", "forbidking1", "forbidking2", "forbidking_",
    "FORB1D_King", "forbidking_official", "forbidking_x",
    "FORB1D_EVERYWHERE", "forbidking_666",
]

def gen_display():
    base = random.choice(DISPLAY_POOL)
    if random.random() < 0.4:
        base += str(random.randint(1, 999))
    return base

def gen_message():
    if not USE_VARY:
        return BASE_MESSAGE
    zw = random.choice(["\u200b", "\u200c", "\u200d", "\u2060"])
    pos = random.randint(0, len(BASE_MESSAGE))
    return BASE_MESSAGE[:pos] + zw + BASE_MESSAGE[pos:]

_ADJ = ["dark","real","king","xd","itz","pro","ultra","shadow","crimson","frost",
        "neon","cyber","nova","wild","iron","lazy","toxic","silent","happy","dead"]
_NOUN = ["tiger","wolf","ghost","blade","storm","fire","moon","star","night","knight",
         "hunter","sniper","gamer","boss","raptor","ember","byte","void","zero","pixel"]

def gen_username():
    s = random.randint(0, 5)
    if s == 0: return f"{random.choice(_ADJ)}{random.choice(_NOUN)}_{random.randint(100,99999)}"
    if s == 1: return f"xX_{random.choice(_ADJ).title()}{random.randint(10,9999)}_Xx"
    if s == 2: return f"{random.choice(_ADJ)}_{random.choice(_NOUN)}{random.randint(1,999)}"
    if s == 3:
        a = ''.join(random.choices(string.ascii_lowercase, k=random.randint(4, 8)))
        return f"{a}{random.randint(10,99999)}"
    names = ["jake","alex","mike","john","lily","emma","sara","noah","maya","ryan"]
    return f"{random.choice(names)}{random.randint(10,9999)}"

STATS = {"sent": 0, "echoed": 0, "conn_ok": 0, "conn_fail": 0, "t0": time.time()}

async def worker(session, wid, server):
    while True:
        username = gen_username()
        display  = gen_display()
        job_id   = str(uuid.uuid4())
        url      = f"{server}?username={quote(username)}&jobId={quote(job_id, safe='')}"
        echoes = 0; sent = 0

        try:
            async with session.ws_connect(
                url, headers=HEADERS, timeout=8, autoping=False, max_msg_size=1024 * 1024
            ) as ws:
                STATS["conn_ok"] += 1

                async def reader():
                    nonlocal echoes
                    try:
                        async for raw in ws:
                            if raw.type == aiohttp.WSMsgType.TEXT:
                                if '"type":"message"' in raw.data and job_id in raw.data:
                                    echoes += 1
                                    STATS["echoed"] += 1
                    except Exception:
                        pass

                rtask = asyncio.create_task(reader())
                start = time.time()
                while not ws.closed and (time.time() - start) < CONN_LIFETIME:
                    payload = json.dumps({
                        "message": gen_message(),
                        "type": "send", "jobId": job_id,
                        "recipient": "", "displayName": display,
                    }, separators=(",", ":"), ensure_ascii=False)
                    try:
                        await ws.send_str(payload)
                        sent += 1; STATS["sent"] += 1
                    except Exception:
                        break
                    await asyncio.sleep(MSG_INTERVAL)

                rtask.cancel()
                try: await ws.close()
                except Exception: pass
                print(f"[w{wid}] {display} sent={sent} echoes={echoes} dur={time.time()-start:.0f}s", flush=True)

        except Exception as e:
            STATS["conn_fail"] += 1
            print(f"[w{wid}] fail: {type(e).__name__}: {str(e)[:80]}", flush=True)
            await asyncio.sleep(3)

        await asyncio.sleep(CONN_COOLDOWN)

async def stats():
    while True:
        await asyncio.sleep(5)
        el = time.time() - STATS["t0"]
        print(
            f"[stats] sent={STATS['sent']} ({STATS['sent']/el*60:.0f}/m) "
            f"echoed={STATS['echoed']} ({STATS['echoed']/el*60:.0f}/m) "
            f"conn_ok={STATS['conn_ok']} conn_fail={STATS['conn_fail']}",
            flush=True,
        )

async def main():
    print(f"[*] LOCKED MESSAGE ({len(BASE_MESSAGE.encode('utf-8'))}B, {BASE_MESSAGE.count(chr(10))+1}L):", flush=True)
    print(BASE_MESSAGE, flush=True)
    print(f"[*] interval={MSG_INTERVAL}s  conns={CONNECTIONS}  vary={USE_VARY}", flush=True)

    timeout = aiohttp.ClientTimeout(total=12, connect=6, sock_connect=6, sock_read=6)
    connector = aiohttp.TCPConnector(limit=0, force_close=True)
    async with aiohttp.ClientSession(timeout=timeout, connector=connector, trust_env=False) as session:
        st = asyncio.create_task(stats())
        tasks = [asyncio.create_task(worker(session, i, SERVERS[i % len(SERVERS)]))
                 for i in range(CONNECTIONS)]
        try:
            await asyncio.gather(*tasks)
        finally:
            st.cancel()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[*] stopped"); sys.exit(0)
