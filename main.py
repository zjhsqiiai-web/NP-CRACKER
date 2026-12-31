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

# ===== CANDIDATES (probed in order, first that echoes gets locked) =====
def _rep(lines, times):
    return "\n".join(lines * times)

PAIR = ["FORB1D", "D1SCORD: forbidking"]

CANDIDATES_RAW = [
    ("5pairs",  _rep(PAIR, 5)),                       # 10 lines, 134B
    ("4pairs",  _rep(PAIR, 4)),                       #  8 lines, 107B
    ("3pairs",  _rep(PAIR, 3)),                       #  6 lines,  80B
    ("2pairs",  _rep(PAIR, 2)),                       #  4 lines,  53B
    ("1pair",   _rep(PAIR, 1)),                       #  2 lines,  26B (proven)
    ("forb_alone", "\n".join(["FORB1D"] * 5)),        #  5 lines of FORB1D
    ("disc_alone", "\n".join(["D1SCORD: forbidking"] * 5)),
]

CANDIDATES = [(n, m) for (n, m) in CANDIDATES_RAW if len(m.encode("utf-8")) <= 170]

MSG_INTERVAL  = float(os.environ.get("NP_MSG_INTERVAL", "0.2"))
CONN_LIFETIME = float(os.environ.get("NP_CONN_LIFETIME", "55"))
CONN_COOLDOWN = float(os.environ.get("NP_CONN_COOLDOWN", "2.0"))
CONNECTIONS   = int(os.environ.get("NP_CONNECTIONS", "6"))
PROBE_SECONDS = float(os.environ.get("NP_PROBE_SECONDS", "3"))
USE_VARY      = os.environ.get("NP_VARY", "1") != "0"
FORCE_NAME    = os.environ.get("NP_FORCE", "")   # "5pairs" etc. to skip probing

if FORCE_NAME:
    for n, m in CANDIDATES:
        if n == FORCE_NAME:
            CANDIDATES = [(n, m)]
            break

SERVERS = [
    "wss://server1.vpacc1122.workers.dev/ws",
    "wss://server2-dot.guys30341.workers.dev/ws",
]
HEADERS = {"User-Agent": "Roblox/WinInet"}

LOCKED_INDEX = None
NEXT_INDEX = 0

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

def gen_message(base):
    if not USE_VARY:
        return base
    zw = random.choice(["\u200b", "\u200c", "\u200d", "\u2060"])
    pos = random.randint(0, len(base))
    return base[:pos] + zw + base[pos:]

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
    global LOCKED_INDEX, NEXT_INDEX
    while True:
        if LOCKED_INDEX is not None:
            idx = LOCKED_INDEX; mode = "LOCKED"
        else:
            idx = NEXT_INDEX % len(CANDIDATES); NEXT_INDEX += 1; mode = "PROBE"
        name, base_msg = CANDIDATES[idx]
        msg_bytes = len(base_msg.encode("utf-8"))
        msg_lines = base_msg.count("\n") + 1

        username = gen_username(); display = gen_display()
        job_id   = str(uuid.uuid4())
        url      = f"{server}?username={quote(username)}&jobId={quote(job_id, safe='')}"
        echoes = 0; sent = 0

        try:
            async with session.ws_connect(url, headers=HEADERS, timeout=8,
                                          autoping=False, max_msg_size=1024*1024) as ws:
                STATS["conn_ok"] += 1
                print(f"[w{wid}] {mode} #{idx} '{name}' ({msg_bytes}B, {msg_lines}L)", flush=True)

                async def reader():
                    nonlocal echoes
                    try:
                        async for raw in ws:
                            if raw.type == aiohttp.WSMsgType.TEXT:
                                if '"type":"message"' in raw.data and job_id in raw.data:
                                    echoes += 1; STATS["echoed"] += 1
                    except Exception:
                        pass

                rtask = asyncio.create_task(reader())
                start = time.time()
                probe_end = start + (PROBE_SECONDS if LOCKED_INDEX is None else CONN_LIFETIME)

                while not ws.closed and time.time() < probe_end:
                    payload = json.dumps({
                        "message": gen_message(base_msg),
                        "type": "send", "jobId": job_id,
                        "recipient": "", "displayName": display,
                    }, separators=(",", ":"), ensure_ascii=False)
                    try:
                        await ws.send_str(payload); sent += 1; STATS["sent"] += 1
                    except Exception:
                        break
                    await asyncio.sleep(MSG_INTERVAL)

                    if LOCKED_INDEX is None and echoes > 0:
                        LOCKED_INDEX = idx
                        print(f"[!!] LOCKED to #{idx} '{name}' ({msg_bytes}B, {msg_lines}L)", flush=True)
                        probe_end = start + CONN_LIFETIME

                rtask.cancel()
                try: await ws.close()
                except: pass
                print(f"[w{wid}] #{idx} '{name}' sent={sent} echoes={echoes} dur={time.time()-start:.0f}s", flush=True)

        except Exception as e:
            STATS["conn_fail"] += 1
            print(f"[w{wid}] fail: {type(e).__name__}: {str(e)[:80]}", flush=True)
            await asyncio.sleep(2)

        await asyncio.sleep(CONN_COOLDOWN)

async def stats():
    while True:
        await asyncio.sleep(5)
        el = time.time() - STATS["t0"]
        locked = CANDIDATES[LOCKED_INDEX][0] if LOCKED_INDEX is not None else "probing"
        print(
            f"[stats] sent={STATS['sent']} ({STATS['sent']/el*60:.0f}/m) "
            f"echoed={STATS['echoed']} ({STATS['echoed']/el*60:.0f}/m) "
            f"conn_ok={STATS['conn_ok']} conn_fail={STATS['conn_fail']} | {locked}",
            flush=True,
        )

async def main():
    print(f"[*] {len(CANDIDATES)} candidates:", flush=True)
    for i, (name, msg) in enumerate(CANDIDATES):
        print(f"    #{i:02d} {name:12s} {len(msg.encode('utf-8')):3d}B  {msg.count(chr(10))+1}L", flush=True)
    print(f"[*] interval={MSG_INTERVAL}s  conns={CONNECTIONS}  vary={USE_VARY}", flush=True)
    print(f"[*] message preview:\n{CANDIDATES[0][1]}\n---", flush=True)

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
