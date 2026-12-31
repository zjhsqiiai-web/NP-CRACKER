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
PRESET         = os.environ.get("NP_PRESET", "banner")
MSG_INTERVAL   = float(os.environ.get("NP_MSG_INTERVAL", "0.4"))
CONN_LIFETIME  = float(os.environ.get("NP_CONN_LIFETIME", "55"))
CONN_COOLDOWN  = float(os.environ.get("NP_CONN_COOLDOWN", "4.0"))
CONNECTIONS    = int(os.environ.get("NP_CONNECTIONS", "2"))
HUGE_DISPLAY   = os.environ.get("NP_HUGE_DISPLAY", "1") != "0"

SERVERS = [
    "wss://server1.vpacc1122.workers.dev/ws",
    "wss://server2-dot.guys30341.workers.dev/ws",
]
HEADERS = {"User-Agent": "Roblox/WinInet"}

# ===== PRESETS =====
def build_banner(scale=5):
    """5x5 block letters for FORB1D (or 7x7 with scale=7)."""
    s = scale
    def fill(n, full=False):
        return ["🟥" * n] if full else [("🟥" if i in (0, n-1) else "⬛") * 1 for i in range(n)]
    letters = {
        "F": ["🟥"*s] + ["🟥"+"⬛"*(s-1)]*s,
        "O": ["🟥"*s] + ["🟥"+"⬛"*(s-2)+"🟥"]*(s-2) + ["🟥"*s],
        "R": ["🟥"*s] + ["🟥"+"⬛"*(s-2)+"🟥"]*(s//2) + ["🟥"*(s-1)+"⬛"] + ["🟥"+"⬛"*(s-2)+"🟥"]*(s-s//2-2) + ["🟥"+"⬛"*(s-1)],
        "B": ["🟥"*s] + ["🟥"+"⬛"*(s-2)+"🟥"]*(s//2) + ["🟥"*s] + ["🟥"+"⬛"*(s-2)+"🟥"]*(s-s//2-2) + ["🟥"*s],
        "1": ["⬛"*(s-1)+"🟥"] + ["⬛"*(s-1)+"🟥"]*(s-1),
        "D": ["🟥"*(s-1)+"⬛"] + ["🟥"+"⬛"*(s-2)+"🟥"]*(s-2) + ["🟥"*(s-1)+"⬛"],
    }
    # clean: make F/R/B letters proper
    letters["F"] = ["🟥"*s, "🟥"+"⬛"*(s-1), "🟥"*(s-1), "🟥"+"⬛"*(s-1), "🟥"+"⬛"*(s-1)]
    letters["O"] = ["🟥"*s] + ["🟥"+"⬛"*(s-2)+"🟥"]*(s-2) + ["🟥"*s]
    letters["R"] = ["🟥"*(s-1)+"⬛", "🟥"+"⬛"*(s-2)+"🟥", "🟥"*(s-1)+"⬛", "🟥"+"⬛"+("🟥"+"⬛"*(s-3)), "🟥"+"⬛"*(s-2)+"🟥"]
    letters["B"] = ["🟥"*(s-1)+"⬛", "🟥"+"⬛"*(s-2)+"🟥", "🟥"*(s-1)+"⬛", "🟥"+"⬛"*(s-2)+"🟥", "🟥"*(s-1)+"⬛"]
    letters["1"] = ["⬛"*(s-2)+"🟥"+"⬛", "⬛"*(s-2)+"🟥"+"⬛", "⬛"*(s-2)+"🟥"+"⬛", "⬛"*(s-2)+"🟥"+"⬛", "🟥"*s]
    letters["D"] = ["🟥"*(s-1)+"⬛", "🟥"+"⬛"*(s-2)+"🟥", "🟥"+"⬛"*(s-2)+"🟥", "🟥"+"⬛"*(s-2)+"🟥", "🟥"*(s-1)+"⬛"]
    rows = []
    for r in range(5):
        rows.append(" ".join(letters[ch][r] for ch in "FORB1D"))
    return "\n".join(rows)

def build_wall(rows, reps):
    return "\n".join(["🟥FORB1D" * reps] * rows)

PRESETS = {
    "ultra":  build_wall(20, 12),   # 20 rows × 12 repeats = BIGGEST
    "mega":   build_wall(15, 8),
    "banner": build_banner(5),
    "big":    build_wall(8, 6),
    "safe":   build_wall(4, 4),     # ~163 bytes — fits Roblox native 200-cap
    "flat":   "🟥FORB1D" * 10,
}
PRESET_ORDER = ["ultra", "mega", "banner", "big", "safe", "flat"]

CURRENT_PRESET = PRESET if PRESET in PRESETS else "banner"

DISPLAYS_BIG = [
    "🟥🟥🟥🟥🟥 F O R B 1 D 🟥🟥🟥🟥🟥",
    "🅵🅾🆁🅱1🅳",
    "🚨🚨🚨 FORB1D 🚨🚨🚨",
    "⬛⬜⬛⬜⬛ FORB1D ⬛⬜⬛⬜⬛",
    "🟥🟥 FORB1D FORB1D 🟥🟥",
]
DISPLAYS_NORMAL = [
    "🟥FORB1D🟥", "🚨FORB1D🚨", "⬛FORB1D⬛", "⚠️FORB1D⚠️",
    "🟨FORB1D🟨", "🔴FORB1D🔴", "FORB1D", "FORB1D!!", "FORBID",
]
DISPLAYS = DISPLAYS_BIG if HUGE_DISPLAY else DISPLAYS_NORMAL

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
    global CURRENT_PRESET

    while True:
        username = gen_username()
        job_id   = str(uuid.uuid4())
        display  = random.choice(DISPLAYS)
        url      = f"{server}?username={quote(username)}&jobId={quote(job_id, safe='')}"
        msg      = PRESETS[CURRENT_PRESET]

        echoes = 0
        sent = 0
        first_echo_shown = False

        try:
            async with session.ws_connect(
                url, headers=HEADERS, timeout=8, autoping=False, max_msg_size=8 * 1024 * 1024
            ) as ws:
                STATS["conn_ok"] += 1

                async def reader():
                    nonlocal echoes, first_echo_shown
                    try:
                        async for raw in ws:
                            if raw.type == aiohttp.WSMsgType.TEXT:
                                d = raw.data
                                # FIX: match by our own job_id (unique per connection)
                                if '"type":"message"' in d and job_id in d:
                                    echoes += 1
                                    if not first_echo_shown:
                                        first_echo_shown = True
                                        print(
                                            f"[w{worker_id}] FIRST ECHO received! "
                                            f"(sent {sent} so far)",
                                            flush=True,
                                        )
                    except Exception:
                        pass

                rtask = asyncio.create_task(reader())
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
                        sent += 1
                        STATS["sent"] += 1
                    except Exception:
                        break
                    await asyncio.sleep(MSG_INTERVAL + random.uniform(0, 0.12))

                    # Early exit if we've sent 5+ and got 0 echoes after 8s → message too big or rejected
                    if sent >= 5 and echoes == 0 and (time.time() - conn_start) > 8:
                        print(
                            f"[w{worker_id}] sent={sent} echoed=0 after 8s → "
                            f"'{CURRENT_PRESET}' likely rejected, downgrading",
                            flush=True,
                        )
                        break

                rtask.cancel()
                try: await ws.close()
                except Exception: pass
                STATS["echoed"] += echoes

                print(
                    f"[w{worker_id}] {display[:22]} preset={CURRENT_PRESET} "
                    f"sent={sent} echoes={echoes} dur={time.time()-conn_start:.0f}s",
                    flush=True,
                )

                # Auto-downgrade if zero echoes at end of connection
                if echoes == 0 and sent >= 4:
                    idx = PRESET_ORDER.index(CURRENT_PRESET) if CURRENT_PRESET in PRESET_ORDER else 0
                    if idx < len(PRESET_ORDER) - 1:
                        CURRENT_PRESET = PRESET_ORDER[idx + 1]
                        print(f"[!] downgrading preset -> {CURRENT_PRESET}", flush=True)

        except Exception as e:
            STATS["conn_fail"] += 1
            print(f"[w{worker_id}] fail: {type(e).__name__}: {str(e)[:80]}", flush=True)
            await asyncio.sleep(3)

        await asyncio.sleep(CONN_COOLDOWN + random.uniform(0, 0.8))


async def stats_loop():
    while True:
        await asyncio.sleep(10)
        el = time.time() - STATS["t0"]
        print(
            f"[stats] sent={STATS['sent']} ({STATS['sent']/el*60:.0f}/min) "
            f"echoed={STATS['echoed']} ({STATS['echoed']/el*60:.0f}/min) "
            f"conn_ok={STATS['conn_ok']} conn_fail={STATS['conn_fail']} "
            f"preset={CURRENT_PRESET}",
            flush=True,
        )


async def main():
    print(f"[*] preset={CURRENT_PRESET} ({len(PRESETS[CURRENT_PRESET])} chars)", flush=True)
    print(f"[*] connections={CONNECTIONS}  interval={MSG_INTERVAL}s  lifetime={CONN_LIFETIME}s", flush=True)
    print(f"[*] message:\n{PRESETS[CURRENT_PRESET][:400]}\n---", flush=True)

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
