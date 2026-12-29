"""Jinja2 template verification for the universal Energy prices overlay blueprint."""

from __future__ import annotations

import ast
from datetime import UTC, datetime, timedelta, timezone
import pathlib
from typing import Any
import unittest

import yaml

try:
    import jinja2
except ModuleNotFoundError:  # pragma: no cover - optional in bare stdlib unittest
    jinja2 = None  # type: ignore[assignment]

BLUEPRINT_PATH = (
    pathlib.Path(__file__).resolve().parent.parent
    / "blueprints"
    / "automation"
    / "matrix_overlay_energy_prices.yaml"
)


class _BlueprintLoader(yaml.SafeLoader):
    pass


_BlueprintLoader.add_constructor(
    "!input", lambda loader, node: f"!input {loader.construct_scalar(node)}"
)


def _is_number(value: Any) -> bool:
    if isinstance(value, bool) or value is None:
        return False
    try:
        float(value)
    except (TypeError, ValueError):
        return False
    return True


def _as_datetime(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    return None


def _extract_energy_template() -> str:
    data = yaml.load(BLUEPRINT_PATH.read_text(encoding="utf-8"), Loader=_BlueprintLoader)
    for step in data["actions"]:
        if isinstance(step, dict) and "variables" in step:
            vars_map = step["variables"]
            if "combined_button_configuration" in vars_map:
                return str(vars_map["combined_button_configuration"])
    raise AssertionError("combined_button_configuration template not found")


@unittest.skipIf(jinja2 is None, "jinja2 not installed")
class TestEnergyOverlayBlueprint(unittest.TestCase):
    """Exercise the real Jinja template across diverse electricity price integrations."""

    def _render(
        self,
        *,
        now_dt: datetime,
        sensor_states: dict[str, str] | None = None,
        sensor_attrs: dict[str, dict[str, Any]] | None = None,
        extra_vars: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        assert jinja2 is not None
        tz = now_dt.tzinfo or UTC
        states_map = sensor_states or {}
        attrs_map = sensor_attrs or {}

        env = jinja2.Environment()
        env.filters["is_number"] = _is_number
        env.filters["count"] = len

        def _states(entity_id: str) -> str:
            return states_map.get(entity_id, "unknown")

        def _state_attr(entity_id: str, attr: str) -> Any:
            return attrs_map.get(entity_id, {}).get(attr)

        def _as_local(dt: datetime) -> datetime:
            return dt.astimezone(tz) if dt.tzinfo is not None else dt.replace(tzinfo=tz)

        context: dict[str, Any] = {
            "now": lambda: now_dt,
            "timedelta": timedelta,
            "as_datetime": _as_datetime,
            "as_local": _as_local,
            "states": _states,
            "state_attr": _state_attr,
            "config_price_source": "sensor",
            "config_energy_sensor": "sensor.energy_price",
            "config_nordpool_config_entry": "",
            "config_nordpool_area": "",
            "config_nordpool_price_divisor": 1000,
            "config_slot_interval": "hourly",
            "config_threshold_low_ratio": 0.33,
            "config_threshold_high_ratio": 0.66,
            "config_absolute_low_price": {"active_choice": "Disabled", "Disabled": True},
            "config_absolute_medium_price": {
                "active_choice": "Disabled",
                "Disabled": True,
            },
            "config_absolute_high_price": {"active_choice": "Disabled", "Disabled": True},
            "config_color_low": {"active_choice": "Preset", "Preset": "green"},
            "config_color_medium": {"active_choice": "Preset", "Preset": "yellow"},
            "config_color_high": {"active_choice": "Preset", "Preset": "red"},
            "config_color_extreme": {"active_choice": "Preset", "Preset": "magenta"},
            "config_blink_lowest_price": True,
            "config_blink_highest_price": True,
            "config_attr_today": "",
            "config_attr_tomorrow": "",
            "config_attr_price_key": "",
            "config_attr_time_key": "",
        }
        if extra_vars:
            context.update(extra_vars)

        rendered = env.from_string(_extract_energy_template()).render(**context).strip()
        result = ast.literal_eval(rendered)
        assert isinstance(result, dict)
        return result

    def test_danish_energy_prices_schema(self) -> None:
        tz = timezone(timedelta(hours=1))
        now_dt = datetime(2026, 12, 29, 10, 20, tzinfo=tz)
        today = [
            {
                "hour": datetime(2026, 12, 29, h, 0, tzinfo=tz).isoformat(),
                "price": 1.0 + (0.2 if h == 10 else 0.5 if h == 11 else 1.5 if h == 12 else 0.0 if h == 13 else 0.7),
            }
            for h in range(24)
        ]
        result = self._render(
            now_dt=now_dt,
            sensor_attrs={
                "sensor.energy_price": {
                    "today": today,
                    "today_min": {
                        "price": 1.0,
                        "hour": datetime(2026, 12, 29, 13, 0, tzinfo=tz).isoformat(),
                    },
                    "today_max": {
                        "price": 2.5,
                        "hour": datetime(2026, 12, 29, 12, 0, tzinfo=tz).isoformat(),
                    },
                }
            },
        )
        self.assertEqual(result["1"], "green")
        self.assertEqual(result["2"], "yellow")
        self.assertEqual(result["3"], {"color": "red", "blink": True})
        self.assertEqual(result["4"], {"color": "green", "blink": True})

    def test_hacs_nordpool_raw_today_value_key_and_auto_minmax(self) -> None:
        tz = timezone(timedelta(hours=1))
        now_dt = datetime(2026, 12, 29, 22, 15, tzinfo=tz)
        raw_today = [
            {
                "start": datetime(2026, 12, 29, h, 0, tzinfo=tz).isoformat(),
                "end": (datetime(2026, 12, 29, h, 0, tzinfo=tz) + timedelta(hours=1)).isoformat(),
                "value": 0.10 if h == 22 else (0.90 if h == 23 else 0.50),
            }
            for h in range(24)
        ]
        raw_tomorrow = [
            {
                "start": datetime(2026, 12, 30, h, 0, tzinfo=tz).isoformat(),
                "end": (datetime(2026, 12, 30, h, 0, tzinfo=tz) + timedelta(hours=1)).isoformat(),
                "value": 0.20 if h == 0 else (0.80 if h == 1 else 0.50),
            }
            for h in range(24)
        ]
        result = self._render(
            now_dt=now_dt,
            sensor_attrs={
                "sensor.energy_price": {
                    "raw_today": raw_today,
                    "raw_tomorrow": raw_tomorrow,
                }
            },
        )
        # 22:00 = today min (green+blink), 23:00 = today max (red+blink)
        # 00:00 = tomorrow min (green+blink), 01:00 = tomorrow max (red+blink)
        self.assertEqual(result["1"], {"color": "green", "blink": True})
        self.assertEqual(result["2"], {"color": "red", "blink": True})
        self.assertEqual(result["3"], {"color": "green", "blink": True})
        self.assertEqual(result["4"], {"color": "red", "blink": True})

    def test_ha_core_nordpool_action_15min_slots_and_mwh_conversion(self) -> None:
        tz = timezone(timedelta(hours=1))
        now_dt = datetime(2026, 12, 29, 14, 5, tzinfo=tz)
        base = datetime(2026, 12, 29, 0, 0, tzinfo=tz)
        slots = []
        for idx in range(96):
            start = base + timedelta(minutes=15 * idx)
            end = start + timedelta(minutes=15)
            # 14:00 = 50 EUR/MWh (0.05, min), 14:15 = 150, 14:30 = 250 (max), 14:45 = 150
            mwh = 150.0
            if start.hour == 14 and start.minute == 0:
                mwh = 50.0
            elif start.hour == 14 and start.minute == 30:
                mwh = 250.0
            slots.append(
                {"start": start.isoformat(), "end": end.isoformat(), "price": mwh}
            )

        result = self._render(
            now_dt=now_dt,
            extra_vars={
                "config_price_source": "nordpool_action",
                "config_slot_interval": "quarter_hourly",
                "config_nordpool_area": "DK1",
                "config_nordpool_price_divisor": 1000,
                "nordpool_today_response": {"DK1": slots},
                "nordpool_tomorrow_response": {},
            },
        )
        self.assertEqual(result["1"], {"color": "green", "blink": True})
        self.assertEqual(result["2"], "yellow")
        self.assertEqual(result["3"], {"color": "red", "blink": True})
        self.assertEqual(result["4"], "yellow")

    def test_amber_30min_rolling_forecasts_and_tibber_total_key(self) -> None:
        tz = timezone(timedelta(hours=10))
        now_dt = datetime(2026, 12, 29, 8, 10, tzinfo=tz)
        forecasts = [
            {
                "start_time": datetime(2026, 12, 29, 8, 0, tzinfo=tz).isoformat(),
                "end_time": datetime(2026, 12, 29, 8, 30, tzinfo=tz).isoformat(),
                "per_kwh": 0.12,
            },
            {
                "start_time": datetime(2026, 12, 29, 9, 0, tzinfo=tz).isoformat(),
                "end_time": datetime(2026, 12, 29, 9, 30, tzinfo=tz).isoformat(),
                "per_kwh": 0.30,
            },
            {
                "start_time": datetime(2026, 12, 29, 10, 0, tzinfo=tz).isoformat(),
                "end_time": datetime(2026, 12, 29, 10, 30, tzinfo=tz).isoformat(),
                "per_kwh": 0.55,
            },
        ]
        result = self._render(
            now_dt=now_dt,
            sensor_attrs={"sensor.energy_price": {"forecasts": forecasts}},
        )
        self.assertEqual(result["1"], {"color": "green", "blink": True})
        self.assertEqual(result["2"], "yellow")
        self.assertEqual(result["3"], {"color": "red", "blink": True})
        self.assertEqual(result["4"], "off")

    def test_plain_numeric_sensor_fallback_and_extreme_day(self) -> None:
        tz = UTC
        now_dt = datetime(2026, 12, 29, 9, 0, tzinfo=tz)
        # Sensor without any forecast attributes -> button 1 uses sensor state, 2-4 off
        fallback_result = self._render(
            now_dt=now_dt,
            sensor_states={"sensor.energy_price": "4.50"},
            sensor_attrs={"sensor.energy_price": {}},
            extra_vars={
                "config_absolute_high_price": {
                    "active_choice": "Static",
                    "Static": 3.0,
                },
                "config_blink_lowest_price": False,
                "config_blink_highest_price": False,
            },
        )
        self.assertEqual(fallback_result["1"], "red")
        self.assertEqual(fallback_result["2"], "off")

        # Extreme day where all prices >= absolute high -> peak shows magenta
        extreme_result = self._render(
            now_dt=now_dt,
            sensor_attrs={
                "sensor.energy_price": {
                    "today": [3.5 + (1.0 if h == 10 else 0.0) for h in range(24)]
                }
            },
            extra_vars={
                "config_absolute_high_price": {
                    "active_choice": "Static",
                    "Static": 3.0,
                },
                "config_blink_lowest_price": False,
                "config_blink_highest_price": True,
            },
        )
        self.assertEqual(extreme_result["1"], "red")
        self.assertEqual(extreme_result["2"], {"color": "magenta", "blink": True})


if __name__ == "__main__":
    unittest.main()
