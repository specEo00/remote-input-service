from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

import websockets

LOGGER = logging.getLogger(__name__)


class EventServer:
    def __init__(self) -> None:
        self._clients: set[Any] = set()

    async def handler(self, websocket: Any) -> None:
        self._clients.add(websocket)
        LOGGER.info("WebSocket client connected: %s", websocket.remote_address)
        try:
            await websocket.wait_closed()
        finally:
            self._clients.discard(websocket)
            LOGGER.info("WebSocket client disconnected")

    async def serve(self, host: str, port: int) -> None:
        async with websockets.serve(self.handler, host, port) as server:
            LOGGER.info("WebSocket server listening on ws://%s:%d", host, port)
            await server.serve_forever()

    async def broadcast(self, payload: dict[str, str]) -> None:
        if not self._clients:
            LOGGER.debug("No WebSocket clients connected; dropping event %s", payload)
            return

        message = json.dumps(payload, separators=(",", ":"))
        clients = tuple(self._clients)
        results = await asyncio.gather(
            *(client.send(message) for client in clients),
            return_exceptions=True,
        )
        for client, result in zip(clients, results):
            if isinstance(result, Exception):
                LOGGER.debug("Removing failed WebSocket client: %s", result)
                self._clients.discard(client)
