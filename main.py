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

# ===== CONFIG =====
MSG_INTERVAL   = float(os.environ.get("NP_MSG_INTERVAL", "0.25"))
CONN_LIFETIME  = float(os.environ.get("NP_CONN_LIFETIME", "55"))
CONN_COOLDOWN  = float(os.environ.get("NP_CONN_COOLDOWN", "2.0"))
CONNECTIONS    = int(os.environ.get("NP_CONNECTIONS", "4"))
PROBE_SECONDS  = float(os.environ.get("NP_PROBE_SECONDS", "3"))
FORCE_MESSAGE  = os.environ.get("NP_MESSAGE", "")

SERVERS = [
    "wss://server1.vpacc1122.workers.dev/ws",
    "wss://server2-dot.guys30341.workers.dev/ws",
]
HEADERS = {"User-Agent": "Roblox/WinInet"}

# ===== CANDIDATES (ordered by priority) =====
CANDIDATES_RAW = [
    # User's exact request + variants
    ("1_plain",           "FORB1D\nDISCORD: forbidking"),
    ("2_leet",            "FORB1D\nD1SCORD: forbidking"),
    ("3_emoji",           "🟥FORB1D🟥\n🟥DISCORD: forbidking🟥"),
    ("4_emoji_leet",      "🟥FORB1D🟥\n🟥D1SCORD: forbidking🟥"),
    ("5_emoji_bang",      "🟥FORB1D🟥\n🟥D!SCORD: forbidking🟥"),

    # DISCORD word variants
    ("6_case",            "FORB1D\nDiscord: forbidking"),
    ("7_spaced",          "FORB1D\nD I S C O R D: forbidking"),
    ("8_dash",            "FORB1D\nDISCORD - forbidking"),
    ("9_pipe",            "FORB1D\nDISCORD | forbidking"),
    ("10_nocolon",        "FORB1D\nDISCORD forbidking"),

    # No DISCORD
    ("11_no_discord",     "FORB1D\nforbidking"),
    ("12_emoji_nodisc",   "🟥FORB1D🟥\n🟥forbidking🟥"),

    # Sanity checks
    ("13_forb1d_alone",   "FORB1D"),
    ("14_emoji_forb1d",   "🟥FORB1D🟥"),
    ("15_discord_alone",  "DISCORD: forbidking"),
    ("16_leet_alone",     "D1SCORD: forbidking"),
    ("17_plain_alone",    "forbidking"),

    # Reference: safe pattern that worked before
    ("18_safe_ref",       "\n".join(["🟥FORB1D" * 4] * 4)),
]

CANDIDATES = [(n, m) for (n, m) in CANDIDATES_RAW if len(m.encode("utf-8")) <= 180]

if FORCE_MESSAGE:
    CANDIDATES = [("forced", FORCE_MESSAGE)]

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

_ADJ = ["dark","real","king","xd","itz","pro","ultra","shadow","crimson","frost",
        "neon","cyber","nova","wild","iron","lazy","toxic","silent","happy","dead",
        "cool","epic","mad","big","red","gold","evil","swift","vivid","rapid"]
_NOUN = ["tiger","wolf","ghost","blade","storm","fire","moon","star","night","knight",
         "hunter","sniper","gamer","boss","raptor","ember","byte","void","zero","pixel",
         "reaper","viper","hawk","skull","fox","bear","lion","panda","dragon","phoenix"]

def gen_username():
    s = random.randint(0, 6)
    if s == 0: return f"{random.choice(_ADJ)}{random.choice(_NOUN)}_{random.randint(100,99999)}"
    if s == 1: return f"xX_{random.choice(_ADJ).title()}{random.randint(10,9999)}_Xx"
    if s == 2: return f"{random.choice(_ADJ)}_{random.choice(_NOUN)}{random.randint(1,999)}"
    if s == 3:
        a = ''.join(random.choices(string.ascii_lowercase, k=random.randint(4, 8)))
        return f"{a}{random.randint(10,99999)}"
    if s == 4:
        a = random.choice(_ADJ).replace('a','4').replace('e','3').replace('i','1').replace('o','0')
        return f"{a}_{random.choice(_NOUN)}{random.randint(1,99)}"
    if s == 5: return f"{random.choice(_ADJ).title()}{random.choice(_NOUN).title()}Xx"
    names = ["jake","alex","mike","john","lily","emma","sara","noah","maya","ryan"]
    return f"{random.choice(names)}{random.randint(10,9999)}"

STATS = {"sent": 0, "echoed": 0, "conn_ok": 0, "conn_fail": 0, "t0": time.time()}


async def worker(session, worker_id, server):
    global LOCKED_INDEX, NEXT_INDEX

    while True:
        if LOCKED_INDEX is not None:
            idx = LOCKED_INDEX
            mode = "LOCKED"
        else:
            idx = NEXT_INDEX % len(CANDIDATES)
            NEXT_INDEX += 1
            mode = "PROBE"

        name, msg = CANDIDATES[idx]
        msg_bytes = len(msg.encode("utf-8"))
        msg_lines = msg.count("\n") + 1

        username = gen_username()
        display  = gen_display()
        job_id   = str(uuid.uuid4())
        url      = f"{server}?username={quote(username)}&jobId={quote(job_id, safe='')}"

        echoes = 0
        sent = 0

        try:
            async with session.ws_connect(
                url, headers=HEADERS, timeout=8, autoping=False, max_msg_size=1024 * 1024
            ) as ws:
                STATS["conn_ok"] += 1
                print(f"[w{worker_id}] {mode} #{idx} '{name}' ({msg_bytes}B, {msg_lines}L)", flush=True)

                async def reader():
                    nonlocal echoes
                    try:
                        async for raw in ws:
                            if raw.type == aiohttp.WSMsgType.TEXT:
                                d = raw.data
                                if '"type":"message"' in d and job_id in d:
                                    echoes += 1
                                    STATS["echoed"] += 1
                    except Exception:
                        pass

                rtask = asyncio.create_task(reader())
                conn_start = time.time()
                probe_end = conn_start + (PROBE_SECONDS if LOCKED_INDEX is None else CONN_LIFETIME)

                while not ws.closed and time.time() < probe_end:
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
                    try:
                        await ws.send_str(payload)
                        sent += 1
                        STATS["sent"] += 1
                    except Exception:
                        break
                    await asyncio.sleep(MSG_INTERVAL)

                    if LOCKED_INDEX is None and echoes > 0 and sent >= 1:
                        LOCKED_INDEX = idx
                        print(f"[!!] LOCKED to #{idx} '{name}' ({msg_bytes}B, {msg_lines}L) — echoed {echoes}", flush=True)
                        probe_end = conn_start + CONN_LIFETIME

                rtask.cancel()
                try: await ws.close()
                except Exception: pass

                print(f"[w{worker_id}] #{idx} '{name}' sent={sent} echoes={echoes} dur={time.time()-conn_start:.0f}s", flush=True)

        except Exception as e:
            STATS["conn_fail"] += 1
            print(f"[w{worker_id}] fail: {type(e).__name__}: {str(e)[:80]}", flush=True)
            await asyncio.sleep(2)

        await asyncio.sleep(CONN_COOLDOWN)


async def stats_loop():
    while True:
        await asyncio.sleep(5)
        el = time.time() - STATS["t0"]
        locked = CANDIDATES[LOCKED_INDEX][0] if LOCKED_INDEX is not None else "probing"
        print(
            f"[stats] sent={STATS['sent']} ({STATS['sent']/el*60:.0f}/min) "
            f"echoed={STATS['echoed']} ({STATS['echoed']/el*60:.0f}/min) "
            f"conn_ok={STATS['conn_ok']} conn_fail={STATS['conn_fail']} | {locked}",
            flush=True,
        )


async def main():
    print(f"[*] {len(CANDIDATES)} candidates:", flush=True)
    for i, (name, msg) in enumerate(CANDIDATES):
        print(f"    #{i:02d} {name:20s} {len(msg.encode('utf-8')):3d}B  {msg.count(chr(10))+1}L", flush=True)
    print(f"[*] interval={MSG_INTERVAL}s  connections={CONNECTIONS}  probe={PROBE_SECONDS}s", flush=True)

    timeout = aiohttp.ClientTimeout(total=12, connect=6, sock_connect=6, sock_read=6)
    connector = aiohttp.TCPConnector(limit=0, force_close=True)

    async with aiohttp.ClientSession(timeout=timeout, connector=connector, trust_env=False) as session:
        stats = asyncio.create_task(stats_loop())
        tasks = [asyncio.create_task(worker(session, i, SERVERS[i % len(SERVERS)]))
                 for i in range(CONNECTIONS)]
        try:
            await asyncio.gather(*tasks)
        finally:
            stats.cancel()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[*] stopped", flush=True)
        sys.exit(0)
