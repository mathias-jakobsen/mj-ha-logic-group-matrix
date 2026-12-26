"""Constants for the Logic Group Matrix integration."""

from __future__ import annotations

from homeassistant.const import Platform

DOMAIN = "logic_group_matrix"
NAME = "Logic Group Matrix"

PLATFORMS: list[Platform] = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
]

# Event bus contract
EVENT_OVERLAY = "logic_group_matrix_overlay"

# Z-Wave JS constants
ZWAVE_JS_DOMAIN = "zwave_js"
MANUFACTURER_NAME = "Logic Group"
MANUFACTURER_ID = 0x0234
PRODUCT_TYPE_ID = 0x0003
CC_SWITCH_COLOR = 51
CC_CENTRAL_SCENE = 91
CC_CONFIGURATION = 112

# Button endpoints (identical across Matrix ZRB5120 and ZDB5100)
VALID_BUTTON_ENDPOINTS: tuple[int, ...] = (1, 2, 3, 4)
ALL_BUTTON_STRINGS: tuple[str, ...] = ("1", "2", "3", "4")

# LED modes
LED_MODE_OVERRIDE = "override"
LED_MODE_STATUS_BOTH = "status_both"
LED_MODE_STATUS_ON = "status_on"
LED_MODE_STATUS_OFF = "status_off"
LED_MODE_OFF = "off"

VALID_LED_MODES: frozenset[str] = frozenset(
    {
        LED_MODE_OVERRIDE,
        LED_MODE_STATUS_BOTH,
        LED_MODE_STATUS_ON,
        LED_MODE_STATUS_OFF,
        LED_MODE_OFF,
    }
)

PERMANENT_LED_MODES: frozenset[str] = frozenset(
    {
        LED_MODE_STATUS_BOTH,
        LED_MODE_STATUS_ON,
        LED_MODE_STATUS_OFF,
        LED_MODE_OFF,
    }
)

# CC 51 warmWhite bitmask flags (manual section 5.7.1)
WW_BIT_DIRECT = 16  # Bit 4: Direct temporary override
WW_BIT_ON_STATUS = 32  # Bit 5: Active / ON status register
WW_BIT_OFF_STATUS = 64  # Bit 6: Passive / OFF status register
WW_BIT_BLINK = 128  # Bit 7: Hardware blinking enabled
BLINK_INTERVAL_MIN = 1
BLINK_INTERVAL_MAX = 15
DEFAULT_BLINK_INTERVAL = 5

# Shared Z-Wave configuration parameters (identical on ZRB5120 and ZDB5100)
PARAM_CENTRAL_SCENE = 7
PARAM_ENHANCED_LED = 10
PARAM_DEBOUNCE_TIME = 11
PARAM_PRESS_THRESHOLD = 12
PARAM_HOLD_THRESHOLD = 13
PARAM_GLOBAL_RGB_LEVEL = 14
PARAM_LED_INDICATION_ENDPOINTS: tuple[int, ...] = (20, 28, 36, 44)

# Color presets (0-255 RGB)
COLOR_PRESETS: dict[str, tuple[int, int, int]] = {
    "red": (255, 0, 0),
    "green": (0, 255, 0),
    "blue": (0, 0, 255),
    "yellow": (255, 255, 0),
    "cyan": (0, 255, 255),
    "magenta": (255, 0, 255),
    "purple": (255, 0, 255),
    "white": (255, 255, 255),
    "orange": (255, 128, 0),
    "off": (0, 0, 0),
}

# Config / Options keys and defaults
CONF_OVERLAY_PACING_MS = "overlay_pacing_ms"
CONF_STATUS_PACING_MS = "status_pacing_ms"
CONF_MAX_CONCURRENT_NODES = "max_concurrent_nodes"
CONF_FAILSAFE_TIMEOUT_SECONDS = "failsafe_timeout_seconds"
CONF_LEGACY_TWO_STEP_RESET = "legacy_two_step_reset"

DEFAULT_OVERLAY_PACING_MS = 25
DEFAULT_STATUS_PACING_MS = 40
DEFAULT_MAX_CONCURRENT_NODES = 2
DEFAULT_FAILSAFE_TIMEOUT_SECONDS = 300
DEFAULT_LEGACY_TWO_STEP_RESET = False

# Status batch TTL (seconds) for orphaned batch cleanup
STATUS_BATCH_TTL_SECONDS = 30.0

# Service names
SERVICE_SET_LED = "set_led"
SERVICE_ACTIVATE_OVERLAY = "activate_overlay"
SERVICE_UPDATE_OVERLAY = "update_overlay"
SERVICE_DEACTIVATE_OVERLAY = "deactivate_overlay"
SERVICE_CLEAR_OVERLAYS = "clear_overlays"
SERVICE_BEGIN_STATUS_BATCH = "begin_status_batch"
SERVICE_CLAIM_STATUS_BUTTONS = "claim_status_buttons"
SERVICE_COMMIT_STATUS_BATCH = "commit_status_batch"
SERVICE_CONFIGURE_DEVICE = "configure_device"
SERVICE_SET_GLOBAL_RGB_LEVEL = "set_global_rgb_level"

# Service field names
ATTR_DEVICE_ID = "device_id"
ATTR_DEVICE_IDS = "device_ids"
ATTR_BUTTONS = "buttons"
ATTR_ACTIVE_BUTTONS = "active_buttons"
ATTR_MODE = "mode"
ATTR_COLOR = "color"
ATTR_COLOR_PRESET = "color_preset"
ATTR_RGB_COLOR = "rgb_color"
ATTR_BRIGHTNESS = "brightness"
ATTR_BLINK = "blink"
ATTR_BLINK_INTERVAL = "blink_interval"
ATTR_CLEAR_UNSELECTED = "clear_unselected"
ATTR_FORCE = "force"
ATTR_LEDS = "leds"
ATTR_OVERLAY_TYPE = "overlay_type"
ATTR_METADATA = "metadata"
ATTR_FAILSAFE_TIMEOUT = "failsafe_timeout"
ATTR_FIRE_EVENT = "fire_event"
ATTR_RESTORE_STATUS_LEDS = "restore_status_leds"
ATTR_EVENT_ACTION = "event_action"
ATTR_EVENT_DATA = "event_data"
ATTR_BATCH_ID = "batch_id"
ATTR_DECOUPLE_OUTPUTS = "decouple_outputs"
ATTR_ENABLE_CENTRAL_SCENE = "enable_central_scene"
ATTR_ENABLE_ENHANCED_LED = "enable_enhanced_led"
ATTR_DISABLE_LOCAL_LED_INDICATION = "disable_local_led_indication"
ATTR_DEBOUNCE_MS = "debounce_ms"
ATTR_PRESS_THRESHOLD_MS = "press_threshold_ms"
ATTR_HOLD_THRESHOLD_MS = "hold_threshold_ms"
ATTR_RED = "red"
ATTR_GREEN = "green"
ATTR_BLUE = "blue"
