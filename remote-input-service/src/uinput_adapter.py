from __future__ import annotations

import logging

from evdev import UInput, ecodes

LOGGER = logging.getLogger(__name__)
DEFAULT_UINPUT_DEVICE_NAME = "ZhenYe Tech BLE Remote"

ACTION_KEY_CODES = {
    "navigate_up": ecodes.KEY_UP,
    "navigate_down": ecodes.KEY_DOWN,
    "navigate_left": ecodes.KEY_LEFT,
    "navigate_right": ecodes.KEY_RIGHT,
    "activate": ecodes.KEY_SELECT,
    "toggle_menu": ecodes.KEY_BACK,
    "back_or_timer": ecodes.KEY_PLAYPAUSE,
    "shot_plus_1": ecodes.KEY_PAGEUP,
    "shot_minus_1": ecodes.KEY_PAGEDOWN,
    "use_timeout": ecodes.KEY_VOLUMEUP,
    "recover_timeout": ecodes.KEY_VOLUMEDOWN,
    # InputHandler maps code 127 (KEY_COMPOSE) to Qt.Key_Clear.
    "timer_reset": ecodes.KEY_COMPOSE,
}


class UInputAdapter:
    def __init__(self, device_name: str = DEFAULT_UINPUT_DEVICE_NAME) -> None:
        self.device_name = device_name
        key_codes = sorted(set(ACTION_KEY_CODES.values()))
        self._device: UInput | None = UInput(
            events={ecodes.EV_KEY: key_codes},
            name=device_name,
            bustype=ecodes.BUS_VIRTUAL,
        )
        self._pressed: set[int] = set()
        LOGGER.info("Created virtual input device %r", device_name)

    @property
    def is_active(self) -> bool:
        return self._device is not None

    def emit(self, canonical_event: str, action: str) -> None:
        code = ACTION_KEY_CODES.get(canonical_event)
        device = self._device
        if device is None or code is None or action == "hold":
            return

        if action == "press":
            if code in self._pressed:
                return
            value = 1
        elif action == "release":
            if code not in self._pressed:
                return
            value = 0
        else:
            return

        device.write(ecodes.EV_KEY, code, value)
        device.syn()
        if value:
            self._pressed.add(code)
        else:
            self._pressed.remove(code)

    def close(self) -> None:
        if self._device is None:
            return
        self._device.close()
        self._device = None
        self._pressed.clear()
