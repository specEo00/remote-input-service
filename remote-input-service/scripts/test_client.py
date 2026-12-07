#!/usr/bin/env python3
import asyncio
import json
import os

import websockets


async def main() -> None:
    host = os.getenv("HOST", "localhost")
    port = os.getenv("PORT", "8765")
    uri = os.getenv("WS_URL", f"ws://{host}:{port}")
    print(f"Listening for remote events at {uri} (Ctrl+C to stop)")
    async with websockets.connect(uri) as websocket:
        async for message in websocket:
            try:
                event = json.loads(message)
            except json.JSONDecodeError:
                print(message, flush=True)
                continue
            print(json.dumps(event, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
