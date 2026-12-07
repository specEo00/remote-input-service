from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

import evdev
from evdev import ecodes

from src.config import RemoteProfile
from src.server import EventServer
from src.uinput_adapter import DEFAULT_UINPUT_DEVICE_NAME, UInputAdapter

LOGGER = logging.getLogger(__name__)
SCAN_INTERVAL_SECONDS = 1.0


class InputManager:
    def __init__(
        self,
        profiles: list[RemoteProfile],
        server: EventServer,
        uinput_adapter: UInputAdapter | None = None,
        uinput_device_name: str = DEFAULT_UINPUT_DEVICE_NAME,
    ) -> None:
        self._profiles = profiles
        self._server = server
        self._uinput_adapter = uinput_adapter
        self._uinput_device_name = uinput_device_name
        self._device_tasks: dict[str, asyncio.Task[None]] = {}
        self._stopping = asyncio.Event()

    async def run(self) -> None:
        LOGGER.info("Monitoring Linux input devices for configured remotes")
        try:
            while not self._stopping.is_set():
                self._scan_devices()
                await asyncio.sleep(SCAN_INTERVAL_SECONDS)
        finally:
            tasks = tuple(self._device_tasks.values())
            for task in tasks:
                task.cancel()
            if tasks:
                await asyncio.gather(*tasks, return_exceptions=True)
            self._device_tasks.clear()

    def stop(self) -> None:
        self._stopping.set()

    def _scan_devices(self) -> None:
        for path, task in tuple(self._device_tasks.items()):
            if task.done():
                self._device_tasks.pop(path, None)

        try:
            device_paths = evdev.list_devices()
        except OSError:
            LOGGER.exception("Unable to list /dev/input devices")
            return

        for path in device_paths:
            if path in self._device_tasks:
                continue
            try:
                device = evdev.InputDevice(path)
            except OSError as exc:
                LOGGER.debug("Could not open input device %s: %s", path, exc)
                continue

            if (
                device.name == self._uinput_device_name
                and int(getattr(device.info, "bustype", 0)) == ecodes.BUS_VIRTUAL
            ):
                device.close()
                continue

            vendor_id = int(getattr(device.info, "vendor", 0))
            product_id = int(getattr(device.info, "product", 0))
            profile = next(
                (
                    candidate
                    for candidate in self._profiles
                    if candidate.matches(device.name, vendor_id, product_id)
                ),
                None,
            )
            if profile is None:
                device.close()
                continue

            LOGGER.info(
                "Matched remote profile %r to %s [%04x:%04x] at %s",
                profile.name,
                device.name,
                vendor_id,
                product_id,
                path,
            )
            if self._uinput_adapter is not None and self._uinput_adapter.is_active:
                try:
                    device.grab()
                    LOGGER.info("Grabbed physical remote input at %s", path)
                except OSError as exc:
                    LOGGER.warning(
                        "Could not exclusively grab physical remote at %s; "
                        "duplicate input may reach stream-score-main: %s",
                        path,
                        exc,
                    )
            self._device_tasks[path] = asyncio.create_task(
                self._read_device(device, profile),
                name=f"input-{path.rsplit('/', 1)[-1]}",
            )

    async def _read_device(self, device: Any, profile: RemoteProfile) -> None:
        path = device.path
        vendor_id = int(getattr(device.info, "vendor", 0))
        product_id = int(getattr(device.info, "product", 0))
        source = f"{vendor_id:04x}:{product_id:04x}:{device.name}:{path}"
        LOGGER.info("Reading %s (%s)", device.name, path)
        try:
            async for raw_event in device.async_read_loop():
                if raw_event.type != ecodes.EV_KEY:
                    continue
                code_name = ecodes.bytype.get(ecodes.EV_KEY, {}).get(raw_event.code)
                if isinstance(code_name, (list, tuple)):
                    code_name = code_name[0] if code_name else None
                if not code_name:
                    code_name = f"UNKNOWN_{raw_event.code}"

                canonical_event = profile.mappings.get(str(code_name))
                if canonical_event is None:
                    LOGGER.debug(
                        "Unmapped input: device=%s code=%s (%d) value=%d",
                        device.name,
                        code_name,
                        raw_event.code,
                        raw_event.value,
                    )
                    continue

                action = {0: "release", 1: "press", 2: "hold"}.get(raw_event.value)
                if action is None:
                    LOGGER.debug(
                        "Ignoring unsupported input value %d for %s",
                        raw_event.value,
                        code_name,
                    )
                    continue

                LOGGER.debug(
                    "Input: device=%s code=%s (%d) action=%s event=%s",
                    device.name,
                    code_name,
                    raw_event.code,
                    action,
                    canonical_event,
                )
                await self._server.broadcast(
                    {
                        "canonical_event": canonical_event,
                        "action": action,
                        "source": source,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )
                if self._uinput_adapter is not None:
                    self._uinput_adapter.emit(canonical_event, action)
        except asyncio.CancelledError:
            raise
        except OSError as exc:
            LOGGER.info("Input device disconnected (%s): %s", path, exc)
        except Exception:
            LOGGER.exception("Input reader failed for %s", path)
        finally:
            try:
                device.close()
            except OSError:
                LOGGER.debug("Input device was already closed: %s", path)
            LOGGER.info("Stopped reading %s (%s)", device.name, path)
