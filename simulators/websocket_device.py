import argparse
import asyncio
import json

import websockets


async def run(url: str, value: float, metric_key: str, interval: float, count: int):
    async with websockets.connect(url) as ws:
        for i in range(count):
            payload = json.dumps({metric_key: value})
            await ws.send(payload)
            try:
                ack = await asyncio.wait_for(ws.recv(), timeout=3)
                print(ack)
            except Exception:
                pass
            if i < count - 1:
                await asyncio.sleep(interval)


def main():
    p = argparse.ArgumentParser(description="Simulateur WebSocket IoT")
    p.add_argument("--url", required=True, help="ex: ws://127.0.0.1:8000/api/v1/ingest/ws/1")
    p.add_argument("--value", type=float, default=12.0)
    p.add_argument("--metric-key", default="speed")
    p.add_argument("--interval", type=float, default=2.0)
    p.add_argument("--count", type=int, default=1)
    args = p.parse_args()
    asyncio.run(run(args.url, args.value, args.metric_key, args.interval, args.count))


if __name__ == "__main__":
    main()
