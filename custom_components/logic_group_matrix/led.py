"""Pure CC 51 Switch Color encoding and RGB resolution for Logic Group Matrix."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from .const import (
    BLINK_INTERVAL_MAX,
    BLINK_INTERVAL_MIN,
    COLOR_PRESETS,
    DEFAULT_BLINK_INTERVAL,
    LED_MODE_OFF,
    LED_MODE_OVERRIDE,
    LED_MODE_STATUS_BOTH,
    LED_MODE_STATUS_OFF,
    LED_MODE_STATUS_ON,
    PERMANENT_LED_MODES,
    VALID_BUTTON_ENDPOINTS,
    VALID_LED_MODES,
    WW_BIT_BLINK,
    WW_BIT_DIRECT,
    WW_BIT_OFF_STATUS,
    WW_BIT_ON_STATUS,
)


@dataclass(frozen=True, slots=True)
class LedCommand:
    """Normalized CC 51 Switch Color Set command for a single Matrix button endpoint."""

    endpoint: int
    red: int
    green: int
    blue: int
    warm_white: int
    mode: str
    blink: bool
    blink_interval: int

    @property
    def is_permanent(self) -> bool:
        """Return True when the command targets permanent hardware status registers."""
        return self.mode in PERMANENT_LED_MODES

    @property
    def wire_signature(self) -> tuple[int, int, int, int]:
        """Return the exact CC 51 wire payload tuple used for deduplication caching."""
        return (self.red, self.green, self.blue, self.warm_white)

    def to_cc_parameters(self) -> list[dict[str, int]]:
        """Serialize to zwave_js.invoke_cc_api CC 51 set parameters."""
        return [
            {
                "red": self.red,
                "green": self.green,
                "blue": self.blue,
                "warmWhite": self.warm_white,
            }
        ]

    def to_override_reset_parameters(self) -> list[dict[str, int]]:
        """Serialize direct override payload for optional legacy two-step reset."""
        override_warm_white = encode_warm_white(
            LED_MODE_OVERRIDE,
            blink=self.blink,
            blink_interval=self.blink_interval,
        )
        return [
            {
                "red": self.red,
                "green": self.green,
                "blue": self.blue,
                "warmWhite": override_warm_white,
            }
        ]


def clamp_int(value: int, minimum: int, maximum: int) -> int:
    """Clamp an integer value to [minimum, maximum]."""
    return max(minimum, min(maximum, value))


def encode_warm_white(
    mode: str,
    blink: bool = False,
    blink_interval: int = DEFAULT_BLINK_INTERVAL,
) -> int:
    """Encode the ZRB5120/ZDB5100 CC 51 warmWhite bitmask (manual section 5.7.1).

    Bit 4 (WW_BIT_DIRECT) is intentionally included for status_both (112),
    status_on (48), and status_off (80) so the physical LED updates immediately
    in a single Z-Wave packet without waiting for the next button press.
    """
    normalized_mode = mode if mode in VALID_LED_MODES else LED_MODE_STATUS_BOTH

    if normalized_mode in (LED_MODE_STATUS_BOTH, LED_MODE_OFF):
        base = WW_BIT_OFF_STATUS | WW_BIT_ON_STATUS | WW_BIT_DIRECT  # 112
    elif normalized_mode == LED_MODE_STATUS_ON:
        base = WW_BIT_ON_STATUS | WW_BIT_DIRECT  # 48
    elif normalized_mode == LED_MODE_STATUS_OFF:
        base = WW_BIT_OFF_STATUS | WW_BIT_DIRECT  # 80
    else:
        base = WW_BIT_DIRECT  # 16

    if blink and normalized_mode != LED_MODE_OFF:
        clamped_interval = clamp_int(
            int(blink_interval), BLINK_INTERVAL_MIN, BLINK_INTERVAL_MAX
        )
        return base | WW_BIT_BLINK | clamped_interval
    return base


def normalize_button_endpoints(raw_buttons: Any) -> list[int]:
    """Normalize button input (int, str, or iterable) into sorted unique endpoints 1..4."""
    if raw_buttons is None:
        return list(VALID_BUTTON_ENDPOINTS)

    candidates: list[Any]
    if isinstance(raw_buttons, (int, float)):
        candidates = [int(raw_buttons)]
    elif isinstance(raw_buttons, str):
        stripped = raw_buttons.strip()
        if not stripped:
            return []
        candidates = [part.strip() for part in stripped.split(",") if part.strip()]
    elif isinstance(raw_buttons, Iterable) and not isinstance(raw_buttons, Mapping):
        candidates = list(raw_buttons)
    else:
        return list(VALID_BUTTON_ENDPOINTS)

    endpoints: list[int] = []
    seen: set[int] = set()
    for item in candidates:
        parts = (
            [part.strip() for part in item.split(",") if part.strip()]
            if isinstance(item, str) and "," in item
            else [item]
        )
        for part in parts:
            try:
                endpoint = int(part)
            except (TypeError, ValueError):
                continue
            if endpoint in VALID_BUTTON_ENDPOINTS and endpoint not in seen:
                seen.add(endpoint)
                endpoints.append(endpoint)
    return endpoints


def resolve_rgb_color(
    color: Any,
    brightness: int | float = 100,
    mode: str = LED_MODE_STATUS_BOTH,
) -> tuple[int, int, int]:
    """Resolve a color preset name, boolean off, or [R, G, B] sequence with brightness scaling."""
    if mode == LED_MODE_OFF or color is False or color is None:
        return (0, 0, 0)

    base_rgb: tuple[int, int, int] = (255, 255, 255)
    if isinstance(color, str):
        key = color.strip().lower()
        if key in ("off", "false", "none", ""):
            return (0, 0, 0)
        if key in COLOR_PRESETS:
            base_rgb = COLOR_PRESETS[key]
        elif "," in key:
            parts = [part.strip() for part in key.split(",")]
            if len(parts) == 3:
                try:
                    base_rgb = (
                        clamp_int(int(parts[0]), 0, 255),
                        clamp_int(int(parts[1]), 0, 255),
                        clamp_int(int(parts[2]), 0, 255),
                    )
                except ValueError:
                    base_rgb = (255, 255, 255)
    elif (
        isinstance(color, Iterable)
        and not isinstance(color, (str, bytes, Mapping))
    ):
        values = list(color)
        if len(values) == 3:
            try:
                base_rgb = (
                    clamp_int(int(round(float(values[0]))), 0, 255),
                    clamp_int(int(round(float(values[1]))), 0, 255),
                    clamp_int(int(round(float(values[2]))), 0, 255),
                )
            except (TypeError, ValueError):
                base_rgb = (255, 255, 255)

    factor = clamp_int(int(round(float(brightness))), 0, 100) / 100.0
    if factor <= 0.0:
        return (0, 0, 0)

    return (
        clamp_int(int(round(base_rgb[0] * factor)), 0, 255),
        clamp_int(int(round(base_rgb[1] * factor)), 0, 255),
        clamp_int(int(round(base_rgb[2] * factor)), 0, 255),
    )


def build_led_command(
    endpoint: int,
    color: Any = "off",
    brightness: int | float = 100,
    mode: str = LED_MODE_STATUS_BOTH,
    blink: bool = False,
    blink_interval: int = DEFAULT_BLINK_INTERVAL,
) -> LedCommand:
    """Build a normalized LedCommand for a single endpoint."""
    normalized_mode = mode if mode in VALID_LED_MODES else LED_MODE_STATUS_BOTH
    red, green, blue = resolve_rgb_color(color, brightness=brightness, mode=normalized_mode)
    is_off = (red == 0 and green == 0 and blue == 0) or normalized_mode == LED_MODE_OFF
    effective_blink = bool(blink) and not is_off
    clamped_interval = clamp_int(
        int(blink_interval), BLINK_INTERVAL_MIN, BLINK_INTERVAL_MAX
    )
    warm_white = encode_warm_white(
        mode=normalized_mode,
        blink=effective_blink,
        blink_interval=clamped_interval,
    )
    return LedCommand(
        endpoint=endpoint,
        red=red,
        green=green,
        blue=blue,
        warm_white=warm_white,
        mode=normalized_mode,
        blink=effective_blink,
        blink_interval=clamped_interval,
    )


def build_off_command(
    endpoint: int,
    mode: str = LED_MODE_STATUS_BOTH,
) -> LedCommand:
    """Build a clean off command for an endpoint in the requested register mode."""
    return build_led_command(
        endpoint=endpoint,
        color="off",
        brightness=0,
        mode=mode,
        blink=False,
        blink_interval=DEFAULT_BLINK_INTERVAL,
    )


def resolve_button_commands(
    *,
    leds: Mapping[str | int, Any] | None = None,
    buttons: Any = None,
    color: Any = None,
    color_preset: str | None = None,
    rgb_color: Iterable[int] | None = None,
    brightness: int | float = 100,
    mode: str = LED_MODE_STATUS_BOTH,
    blink: bool = False,
    blink_interval: int = DEFAULT_BLINK_INTERVAL,
    clear_unselected: bool = False,
) -> dict[int, LedCommand]:
    """Resolve uniform or per-button LED configuration into an endpoint -> LedCommand map."""
    commands: dict[int, LedCommand] = {}

    if isinstance(leds, Mapping) and leds:
        for raw_key, raw_entry in leds.items():
            try:
                endpoint = int(raw_key)
            except (TypeError, ValueError):
                continue
            if endpoint not in VALID_BUTTON_ENDPOINTS:
                continue

            if isinstance(raw_entry, Mapping):
                entry_color = raw_entry.get("color", raw_entry.get("rgb_color", "white"))
                if entry_color == "custom" and "rgb_color" in raw_entry:
                    entry_color = raw_entry["rgb_color"]
                entry_mode = str(raw_entry.get("mode", mode))
                entry_brightness = raw_entry.get("brightness", brightness)
                entry_blink = bool(raw_entry.get("blink", blink))
                entry_interval = int(raw_entry.get("blink_interval", blink_interval))
            else:
                entry_color = raw_entry
                entry_mode = mode
                entry_brightness = brightness
                entry_blink = blink
                entry_interval = blink_interval

            commands[endpoint] = build_led_command(
                endpoint=endpoint,
                color=entry_color,
                brightness=entry_brightness,
                mode=entry_mode,
                blink=entry_blink,
                blink_interval=entry_interval,
            )
    else:
        target_endpoints = normalize_button_endpoints(buttons)
        if color is not None:
            resolved_color: Any = color
        elif color_preset and color_preset != "custom":
            resolved_color = color_preset
        elif rgb_color is not None:
            resolved_color = rgb_color
        else:
            resolved_color = "off" if mode == LED_MODE_OFF else "white"

        for endpoint in target_endpoints:
            commands[endpoint] = build_led_command(
                endpoint=endpoint,
                color=resolved_color,
                brightness=brightness,
                mode=mode,
                blink=blink,
                blink_interval=blink_interval,
            )

    if clear_unselected:
        clear_mode = LED_MODE_OVERRIDE if mode == LED_MODE_OVERRIDE else LED_MODE_STATUS_BOTH
        for endpoint in VALID_BUTTON_ENDPOINTS:
            if endpoint not in commands:
                commands[endpoint] = build_off_command(endpoint, mode=clear_mode)

    return commands
