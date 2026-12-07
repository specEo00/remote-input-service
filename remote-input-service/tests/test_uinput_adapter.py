from __future__ import annotations

import unittest
from unittest.mock import Mock, call, patch

from evdev import ecodes

from src.uinput_adapter import ACTION_KEY_CODES, UInputAdapter


class UInputAdapterTests(unittest.TestCase):
    def test_action_mapping_matches_stream_score_key_codes(self) -> None:
        expected = {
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
            "timer_reset": ecodes.KEY_COMPOSE,
        }

        self.assertEqual(ACTION_KEY_CODES, expected)

    @patch("src.uinput_adapter.UInput")
    def test_emits_single_press_and_release_for_repeated_events(
        self, uinput_factory: Mock
    ) -> None:
        adapter = UInputAdapter()
        device = uinput_factory.return_value

        adapter.emit("navigate_up", "press")
        adapter.emit("navigate_up", "press")
        adapter.emit("navigate_up", "hold")
        adapter.emit("navigate_up", "release")
        adapter.emit("navigate_up", "release")

        self.assertEqual(
            device.write.call_args_list,
            [
                call(ecodes.EV_KEY, ecodes.KEY_UP, 1),
                call(ecodes.EV_KEY, ecodes.KEY_UP, 0),
            ],
        )
        self.assertEqual(device.syn.call_count, 2)


if __name__ == "__main__":
    unittest.main()
