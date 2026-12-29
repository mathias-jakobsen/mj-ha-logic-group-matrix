"""Hardware model profiles for Logic Group Matrix wall controllers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from .const import MANUFACTURER_NAME, VALID_BUTTON_ENDPOINTS, ZWAVE_JS_DOMAIN

if TYPE_CHECKING:
    from homeassistant.helpers.device_registry import DeviceEntry


@dataclass(frozen=True, slots=True)
class MatrixDeviceProfile:
    """Hardware capability and configuration profile for a Logic Group Matrix model."""

    model_key: str
    display_name: str
    product_id: int
    button_endpoints: tuple[int, ...]
    decouple_parameters: tuple[int, ...]
    supports_enhanced_led: bool = True
    supports_global_rgb_level: bool = True


PROFILE_ZRB5120 = MatrixDeviceProfile(
    model_key="ZRB5120",
    display_name="Matrix ZRB5120 (Dual Relay)",
    product_id=0x0325,
    button_endpoints=VALID_BUTTON_ENDPOINTS,
    # Manual p. 25-26: Parameters 1-4 map buttons 1-4 to relays 1 and 2 (0 = decoupled).
    decouple_parameters=(1, 2, 3, 4),
)

PROFILE_ZDB5100 = MatrixDeviceProfile(
    model_key="ZDB5100",
    display_name="Matrix ZDB5100 (Dimmer)",
    product_id=0x0321,
    button_endpoints=VALID_BUTTON_ENDPOINTS,
    # Manual p. 21-22: ONLY Parameter 1 decouples the internal dimmer (0 = decoupled).
    # Parameters 2-3 are dimming/on-off durations and Parameter 4 is dimmer mode (NEVER zeroed!).
    decouple_parameters=(1,),
)

MATRIX_PROFILES: dict[str, MatrixDeviceProfile] = {
    PROFILE_ZRB5120.model_key: PROFILE_ZRB5120,
    PROFILE_ZDB5100.model_key: PROFILE_ZDB5100,
}


def resolve_matrix_profile_from_strings(
    manufacturer: str | None,
    model: str | None,
    name: str | None = None,
    model_id: str | None = None,
) -> MatrixDeviceProfile | None:
    """Resolve a Logic Group Matrix device profile from manufacturer and model strings."""
    normalized_manufacturer = (manufacturer or "").strip().lower()
    if MANUFACTURER_NAME.lower() not in normalized_manufacturer:
        return None

    haystack = f"{model or ''} {model_id or ''} {name or ''}".upper()
    for model_key, profile in MATRIX_PROFILES.items():
        if model_key in haystack:
            return profile
    return None


def resolve_matrix_profile(device: DeviceEntry) -> MatrixDeviceProfile | None:
    """Resolve a Logic Group Matrix profile from a Home Assistant DeviceEntry."""
    has_zwave_identifier = any(
        identifier[0] == ZWAVE_JS_DOMAIN for identifier in device.identifiers
    )
    if not has_zwave_identifier:
        return None
    return resolve_matrix_profile_from_strings(
        manufacturer=device.manufacturer,
        model=device.model,
        name=device.name,
        model_id=getattr(device, "model_id", None),
    )
