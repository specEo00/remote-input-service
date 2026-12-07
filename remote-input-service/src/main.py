from __future__ import annotations

import asyncio
import logging
import os

from src.config import load_profiles
from src.input_manager import InputManager
from src.server import EventServer
from src.uinput_adapter import DEFAULT_UINPUT_DEVICE_NAME, UInputAdapter


def configure_logging() -> None:
    level_name = os.getenv("LOG_LEVEL", "INFO").upper()
    if os.getenv("DEBUG_INPUT", "").lower() in {"1", "true", "yes", "on"}:
        level_name = "DEBUG"
    level = getattr(logging, level_name, None)
    if not isinstance(level, int):
        raise ValueError(f"Unsupported LOG_LEVEL: {level_name}")
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


async def run() -> None:
    config_path = os.getenv("CONFIG_PATH", "/app/config/remotes.yaml")
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8765"))
    uinput_device_name = os.getenv("UINPUT_DEVICE_NAME", DEFAULT_UINPUT_DEVICE_NAME)
    enable_uinput = os.getenv("ENABLE_UINPUT", "1").lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    profiles = load_profiles(config_path)
    server = EventServer()
    uinput_adapter = None
    if enable_uinput:
        try:
            uinput_adapter = UInputAdapter(uinput_device_name)
        except OSError as exc:
            logging.getLogger(__name__).warning(
                "Could not create uinput device %r; continuing without virtual input "
                "(check that /dev/uinput exists and is writable): %s",
                uinput_device_name,
                exc,
            )
    input_manager = InputManager(
        profiles,
        server,
        uinput_adapter=uinput_adapter,
        uinput_device_name=uinput_device_name,
    )
    input_task = asyncio.create_task(input_manager.run(), name="input-manager")
    try:
        await server.serve(host, port)
    finally:
        input_manager.stop()
        input_task.cancel()
        await asyncio.gather(input_task, return_exceptions=True)
        if uinput_adapter is not None:
            uinput_adapter.close()


def main() -> None:
    configure_logging()
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        logging.getLogger(__name__).info("Shutting down")


if __name__ == "__main__":
    main()
