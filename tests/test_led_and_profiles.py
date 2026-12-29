"""Unit tests for CC 51 LED encoding and Logic Group Matrix model profiles."""

from __future__ import annotations

import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from ha_stubs import FakeDeviceEntry, install_ha_stubs

install_ha_stubs()

from custom_components.logic_group_matrix.const import (
    LED_MODE_OFF,
    LED_MODE_OVERRIDE,
    LED_MODE_STATUS_BOTH,
    LED_MODE_STATUS_OFF,
    LED_MODE_STATUS_ON,
    ZWAVE_JS_DOMAIN,
)
from custom_components.logic_group_matrix.led import (
    encode_warm_white,
    normalize_button_endpoints,
    resolve_button_commands,
    resolve_rgb_color,
)
from custom_components.logic_group_matrix.profiles import (
    PROFILE_ZDB5100,
    PROFILE_ZRB5120,
    resolve_matrix_profile,
    resolve_matrix_profile_from_strings,
)


class TestLedEncoding(unittest.TestCase):
    """Test CC 51 warmWhite bitmask and color resolution."""

    def test_warm_white_bitmasks_without_blink(self) -> None:
        self.assertEqual(encode_warm_white(LED_MODE_OVERRIDE), 16)
        self.assertEqual(encode_warm_white(LED_MODE_STATUS_ON), 48)
        self.assertEqual(encode_warm_white(LED_MODE_STATUS_OFF), 80)
        self.assertEqual(encode_warm_white(LED_MODE_STATUS_BOTH), 112)
        self.assertEqual(encode_warm_white(LED_MODE_OFF), 112)

    def test_warm_white_bitmasks_with_blink_and_clamping(self) -> None:
        # 128 + 16 + 5 = 149
        self.assertEqual(
            encode_warm_white(LED_MODE_OVERRIDE, blink=True, blink_interval=5), 149
        )
        # 128 + 112 + 1 = 241 (clamped min)
        self.assertEqual(
            encode_warm_white(LED_MODE_STATUS_BOTH, blink=True, blink_interval=0), 241
        )
        # 128 + 112 + 15 = 255 (clamped max)
        self.assertEqual(
            encode_warm_white(LED_MODE_STATUS_BOTH, blink=True, blink_interval=99), 255
        )
        # Off mode never blinks
        self.assertEqual(
            encode_warm_white(LED_MODE_OFF, blink=True, blink_interval=5), 112
        )

    def test_rgb_resolution_and_brightness_scaling(self) -> None:
        self.assertEqual(resolve_rgb_color("red", brightness=100), (255, 0, 0))
        self.assertEqual(resolve_rgb_color("red", brightness=50), (128, 0, 0))
        self.assertEqual(resolve_rgb_color("orange", brightness=50), (128, 64, 0))
        self.assertEqual(resolve_rgb_color([100, 200, 50], brightness=50), (50, 100, 25))
        self.assertEqual(resolve_rgb_color("off", brightness=100), (0, 0, 0))
        self.assertEqual(resolve_rgb_color(False, brightness=100), (0, 0, 0))
        self.assertEqual(
            resolve_rgb_color("green", brightness=100, mode=LED_MODE_OFF), (0, 0, 0)
        )

    def test_normalize_button_endpoints(self) -> None:
        self.assertEqual(normalize_button_endpoints(None), [1, 2, 3, 4])
        self.assertEqual(normalize_button_endpoints("2"), [2])
        self.assertEqual(normalize_button_endpoints("1, 3, 9, 1"), [1, 3])
        self.assertEqual(normalize_button_endpoints(["4", 2, "bad"]), [4, 2])
        self.assertEqual(normalize_button_endpoints(""), [])

    def test_resolve_per_button_map_and_clear_unselected(self) -> None:
        commands = resolve_button_commands(
            leds={
                "1": {"color": "green", "blink": True, "blink_interval": 3},
                "3": "blue",
            },
            brightness=50,
            mode=LED_MODE_OVERRIDE,
            clear_unselected=True,
        )
        self.assertEqual(sorted(commands.keys()), [1, 2, 3, 4])
        self.assertEqual(commands[1].wire_signature, (0, 128, 0, 128 + 16 + 3))
        self.assertEqual(commands[2].wire_signature, (0, 0, 0, 16))
        self.assertEqual(commands[3].wire_signature, (0, 0, 128, 16))
        self.assertEqual(commands[4].wire_signature, (0, 0, 0, 16))

    def test_rgb_and_button_edge_cases(self) -> None:
        self.assertEqual(resolve_rgb_color("10, 20, 30", brightness=100), (10, 20, 30))
        self.assertEqual(resolve_rgb_color("bad,20,30", brightness=100), (255, 255, 255))
        self.assertEqual(resolve_rgb_color(["x", "y", "z"], brightness=100), (255, 255, 255))
        self.assertEqual(resolve_rgb_color("red", brightness=0), (0, 0, 0))
        self.assertEqual(normalize_button_endpoints(2), [2])
        self.assertEqual(normalize_button_endpoints({"invalid": 1}), [1, 2, 3, 4])

        # Per-button custom rgb_color and invalid endpoint keys ignored
        commands = resolve_button_commands(
            leds={
                "bad": "red",
                "9": "red",
                "1": {"color": "custom", "rgb_color": [10, 20, 30]},
            },
            brightness=100,
        )
        self.assertEqual(list(commands.keys()), [1])
        self.assertEqual(commands[1].wire_signature[:3], (10, 20, 30))

        # Uniform color_preset, rgb_color, and default off/white fallback
        preset_cmds = resolve_button_commands(buttons=["1"], color_preset="cyan")
        self.assertEqual(preset_cmds[1].wire_signature[:3], (0, 255, 255))
        rgb_cmds = resolve_button_commands(
            buttons=["2"], color_preset="custom", rgb_color=[12, 34, 56]
        )
        self.assertEqual(rgb_cmds[2].wire_signature[:3], (12, 34, 56))
        off_cmds = resolve_button_commands(buttons=["3"], mode=LED_MODE_OFF)
        self.assertEqual(off_cmds[3].wire_signature[:3], (0, 0, 0))


class TestMatrixProfiles(unittest.TestCase):
    """Test Logic Group Matrix ZRB5120 and ZDB5100 model profile matching and safety."""

    def test_zrb5120_profile(self) -> None:
        profile = resolve_matrix_profile_from_strings("Logic Group", "ZRB5120")
        self.assertEqual(profile, PROFILE_ZRB5120)
        assert profile is not None
        self.assertEqual(profile.decouple_parameters, (1, 2, 3, 4))

    def test_zdb5100_profile_never_decouples_dimmer_params_2_to_4(self) -> None:
        profile = resolve_matrix_profile_from_strings("Logic Group A/S", "MATRIX ZDB5100")
        self.assertEqual(profile, PROFILE_ZDB5100)
        assert profile is not None
        self.assertEqual(profile.decouple_parameters, (1,))
        for unsafe_param in (2, 3, 4):
            self.assertNotIn(unsafe_param, profile.decouple_parameters)

    def test_device_entry_requires_zwave_js_and_logic_group(self) -> None:
        valid = FakeDeviceEntry(
            id="dev_1",
            manufacturer="Logic Group",
            model="ZDB5100",
            identifiers={(ZWAVE_JS_DOMAIN, "123-4")},
        )
        self.assertEqual(resolve_matrix_profile(valid), PROFILE_ZDB5100)

        valid_via_model_id = FakeDeviceEntry(
            id="dev_1b",
            manufacturer="Logic Group A/S",
            model="Matrix wall switch",
            model_id="ZRB5120",
            identifiers={(ZWAVE_JS_DOMAIN, "123-4b")},
        )
        self.assertEqual(resolve_matrix_profile(valid_via_model_id), PROFILE_ZRB5120)

        non_zwave = FakeDeviceEntry(
            id="dev_2",
            manufacturer="Logic Group",
            model="ZRB5120",
            identifiers={("mqtt", "abc")},
        )
        self.assertIsNone(resolve_matrix_profile(non_zwave))

        other_brand = FakeDeviceEntry(
            id="dev_3",
            manufacturer="Fibaro",
            model="FGD212",
            identifiers={(ZWAVE_JS_DOMAIN, "123-5")},
        )
        self.assertIsNone(resolve_matrix_profile(other_brand))


if __name__ == "__main__":
    unittest.main()
