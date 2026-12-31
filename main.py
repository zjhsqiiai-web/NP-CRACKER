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
MESSAGE       = os.environ.get("NP_MESSAGE", "🟥🟥🟥 FORB1D 🟥🟥🟥")
CYCLE_SECONDS = float(os.environ.get("NP_CYCLE", "4.0"))   # ~15/min steady
HOLD_MS       = float(os.environ.get("NP_HOLD", "400"))    # wait for echo before close
ECHO_TIMEOUT  = float(os.environ.get("NP_ECHO_TIMEOUT", "1.5"))

SERVER_PRIMARY   = "wss://server1.vpacc1122.workers.dev/ws"
SERVER_FALLBACK  = "wss://server2-dot.guys30341.workers.dev/ws"
HEADERS          = {"User-Agent": "Roblox/WinInet"}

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


async def send_once(session, server, display, username, job_id):
    url = f"{server}?username={quote(username)}&jobId={quote(job_id, safe='')}"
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

    async with session.ws_connect(
        url,
        headers=HEADERS,
        timeout=8,
        autoping=False,
        max_msg_size=1024 * 1024,
    ) as ws:
        await ws.send_str(payload)

        # Wait until we see our own message echoed back ("type":"message")
        echo_seen = False
        deadline = time.time() + ECHO_TIMEOUT
        while time.time() < deadline:
            try:
                msg = await ws.receive(timeout=max(0.05, deadline - time.time()))
            except asyncio.TimeoutError:
                break
            if msg.type == aiohttp.WSMsgType.TEXT:
                text = msg.data
                if '"type":"message"' in text and MESSAGE in text:
                    echo_seen = True
                    break
            elif msg.type in (aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.ERROR):
                break

        # Even if echo didn't show (other traffic flooded), give server HOLD_MS to broadcast
        if not echo_seen:
            await asyncio.sleep(HOLD_MS / 1000.0)

        await ws.close()
        return echo_seen


async def main():
    print(f"[*] message  = {MESSAGE!r}", flush=True)
    print(f"[*] cycle    = {CYCLE_SECONDS}s (~{60/CYCLE_SECONDS:.1f} msg/min)", flush=True)
    print(f"[*] mode     = steady 1 connection at a time (Railway-safe)", flush=True)

    timeout = aiohttp.ClientTimeout(total=12, connect=6, sock_connect=6, sock_read=6)
    connector = aiohttp.TCPConnector(limit=0, force_close=True)

    ok = 0
    fail = 0
    echoed = 0
    t0 = time.time()
    server = SERVER_PRIMARY

    async with aiohttp.ClientSession(timeout=timeout, connector=connector, trust_env=False) as session:
        n = 0
        while True:
            n += 1
            username = gen_username()
            job_id = str(uuid.uuid4())
            display = random.choice(DISPLAYS)

            cycle_start = time.time()
            try:
                echo = await send_once(session, server, display, username, job_id)
                ok += 1
                if echo:
                    echoed += 1
                if n % 5 == 1 or not echo:
                    print(
                        f"[{n}] ok={ok} fail={fail} echoed={echoed} "
                        f"| {display} @ {username[:18]} "
                        f"| {'✓ echoed' if echo else '⚠ no echo'}",
                        flush=True,
                    )
            except Exception as e:
                fail += 1
                # flip to fallback server on failure
                server = SERVER_FALLBACK if server == SERVER_PRIMARY else SERVER_PRIMARY
                print(f"[{n}] FAIL: {type(e).__name__}: {str(e)[:80]} -> switched server", flush=True)
                await asyncio.sleep(2.0 + random.uniform(0, 1.0))
                continue

            elapsed = time.time() - cycle_start
            wait = max(0.0, CYCLE_SECONDS - elapsed) + random.uniform(0, 0.35)
            await asyncio.sleep(wait)

            # periodic status every ~15 messages
            if n % 15 == 0:
                mins = (time.time() - t0) / 60.0
                rate = ok / mins if mins else 0
                print(
                    f"[status] total ok={ok} fail={fail} echoed={echoed} "
                    f"| {rate:.1f}/min avg | rate-limit safe",
                    flush=True,
                )


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[*] stopped", flush=True)
        sys.exit(0)
