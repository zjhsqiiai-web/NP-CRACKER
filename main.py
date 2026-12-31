import asyncio
import json
import time
import random
import websockets
from urllib.parse import quote

# From your spy dump (can use any username/jobId pair)
USERNAME = "forbidoxcomeback"
JOB_ID   = "640bf764-acfe-4a71-813b-beb7cfbc592e"
DISPLAY  = "FORB1D"

# The script picks server1 or server2 based on 12-hour windows
A = "wss://server1.vpacc1122.workers.dev/ws"
B = "wss://server2-dot.guys30341.workers.dev/ws"

def get_ws_url(username=USERNAME, job_id=JOB_ID):
    base = A if int(time.time() // 43200) % 2 == 0 else B
    # Worker expects query params; hyphens encoded or plain both work
    return f"{base}?username={quote(username)}&jobId={quote(job_id)}"

MESSAGES = [
    "forbid",
    "FORBID",
    "forbid everywhere",
    "FORB1D",
    "FORBID FORBID FORBID",
    "forbid forbid forbid",
]

async def main():
    url = get_ws_url()
    print(f"[*] Connecting to: {url}")

    async with websockets.connect(
        url,
        additional_headers={"User-Agent": "Roblox/WinInet"}
    ) as ws:
        print("[+] Connected to NP WebSocket!")

        # Listener for incoming messages
        async def reader():
            try:
                async for msg in ws:
                    print(f"[<] {msg[:200]}")
            except websockets.ConnectionClosed:
                print("[-] WS closed")

        reader_task = asyncio.create_task(reader())

        # Spam loop
        i = 0
        while True:
            i += 1
            text = MESSAGES[(i - 1) % len(MESSAGES)]
            payload = json.dumps({
                "message": text,
                "type": "send",
                "jobId": JOB_ID,
                "recipient": "",
                "displayName": DISPLAY
            }, separators=(",", ":"))

            await ws.send(payload)
            print(f"[>] Sent #{i}: {text}")
            await asyncio.sleep(2.5)  # Keep under Roblox chat rate limits

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[*] Stopped.")
