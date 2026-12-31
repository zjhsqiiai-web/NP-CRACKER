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
CUSTOM_MESSAGE = os.environ.get("NP_MESSAGE", "")
LINES          = int(os.environ.get("NP_LINES", "5"))          # rows in the wall
REPEAT         = int(os.environ.get("NP_REPEAT", "4"))         # unit repeats per row
MSG_INTERVAL   = float(os.environ.get("NP_MSG_INTERVAL", "0.7"))   # seconds between sends on one conn
CONN_LIFETIME  = float(os.environ.get("NP_CONN_LIFETIME", "55"))   # how long to keep conn open
CONN_COOLDOWN  = float(os.environ.get("NP_CONN_COOLDOWN", "4.0"))  # gap before next new conn

SERVER_PRIMARY  = "wss://server1.vpacc1122.workers.dev/ws"
SERVER_FALLBACK = "wss://server2-dot.guys30341.workers.dev/ws"
HEADERS = {"User-Agent": "Roblox/WinInet"}

DISPLAYS = [
    "🟥FORB1D🟥", "🚨FORB1D🚨", "⬛FORB1D⬛", "⚠️FORB1D⚠️",
    "🟨FORB1D🟨", "🔴FORB1D🔴", "FORB1D", "FORB1D!!", "FORBID",
]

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


def build_wall():
    if CUSTOM_MESSAGE:
        return CUSTOM_MESSAGE
    unit = "🟥FORB1D"
    return "\n".join([unit * REPEAT] * LINES)

MESSAGE      = build_wall()
MESSAGE_FLAT = "🟥FORB1D" * 20    # single-line fallback if newlines get rejected

print(f"[*] wall message: {len(MESSAGE)} chars, {MESSAGE.count(chr(10)) + 1} lines", flush=True)

STATS = {"sent": 0, "echoed": 0, "conn_ok": 0, "conn_fail": 0, "t0": time.time()}


async def worker(session):
    use_flat = False

    while True:
        username = gen_username()
        job_id   = str(uuid.uuid4())
        display  = random.choice(DISPLAYS)
        server   = SERVER_PRIMARY if random.random() < 0.5 else SERVER_FALLBACK
        url      = f"{server}?username={quote(username)}&jobId={quote(job_id, safe='')}"
        msg      = MESSAGE_FLAT if use_flat else MESSAGE

        echoes = 0

        try:
            async with session.ws_connect(
                url, headers=HEADERS, timeout=8, autoping=False, max_msg_size=2 * 1024 * 1024
            ) as ws:
                STATS["conn_ok"] += 1

                async def reader():
                    nonlocal echoes
                    try:
                        async for raw in ws:
                            if raw.type == aiohttp.WSMsgType.TEXT:
                                d = raw.data
                                if '"type":"message"' in d and "FORB1D" in d:
                                    echoes += 1
                    except Exception:
                        pass

                rtask = asyncio.create_task(reader())
                sent = 0
                conn_start = time.time()

                while not ws.closed and (time.time() - conn_start) < CONN_LIFETIME:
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
                        STATS["sent"] += 1
                        sent += 1
                    except Exception:
                        break
                    await asyncio.sleep(MSG_INTERVAL + random.uniform(0, 0.15))

                rtask.cancel()
                try: await ws.close()
                except Exception: pass
                STATS["echoed"] += echoes

                # Auto-fallback: wall message got zero echoes → try flat
                if not use_flat and echoes == 0 and sent >= 3:
                    print(f"[!] {sent} sends, 0 echoes — switching to flat message", flush=True)
                    use_flat = True

                print(
                    f"[conn] {display} sent={sent} echoes={echoes} "
                    f"dur={time.time() - conn_start:.0f}s flat={use_flat}",
                    flush=True,
                )
        except Exception as e:
            STATS["conn_fail"] += 1
            print(f"[conn] fail: {type(e).__name__}: {str(e)[:80]}", flush=True)
            await asyncio.sleep(3)

        await asyncio.sleep(CONN_COOLDOWN + random.uniform(0, 0.8))


async def stats_loop():
    while True:
        await asyncio.sleep(10)
        el = time.time() - STATS["t0"]
        print(
            f"[stats] sent={STATS['sent']} ({STATS['sent'] / el * 60:.0f}/min) "
            f"echoed={STATS['echoed']} ({STATS['echoed'] / el * 60:.0f}/min) "
            f"conn_ok={STATS['conn_ok']} conn_fail={STATS['conn_fail']}",
            flush=True,
        )


async def main():
    print(f"[*] MESSAGE:\n{MESSAGE}\n---", flush=True)
    print(f"[*] msg_interval={MSG_INTERVAL}s  conn_lifetime={CONN_LIFETIME}s  cooldown={CONN_COOLDOWN}s", flush=True)
    print(f"[*] persistent-connection mode: ~1 new conn/min, many msgs per conn", flush=True)

    timeout = aiohttp.ClientTimeout(total=12, connect=6, sock_connect=6, sock_read=6)
    connector = aiohttp.TCPConnector(limit=0, force_close=True)

    async with aiohttp.ClientSession(timeout=timeout, connector=connector, trust_env=False) as session:
        stats = asyncio.create_task(stats_loop())
        try:
            await worker(session)
        finally:
            stats.cancel()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[*] stopped", flush=True)
        sys.exit(0)
