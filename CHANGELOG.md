# Changelog

All notable changes to this project will be documented in this file.

## [v2.1.0] - 2026-12-30

### Added
- **Modular weather and vehicle climate dashboard overlay (`matrix_overlay_dashboard.yaml`):** Added a seventh ready-to-import companion blueprint for Logic Group Matrix ZRB5120 and ZDB5100 wall controllers featuring flexible per-button daytime weather indicators (precipitation, temperature, wind, sky condition), dual-vehicle climate preconditioning with scheduled departure delay, double-press both-vehicle selection, hold-to-start-immediately bypass, and standalone native Android and iOS actionable push notifications.

### Fixed
- **Home Assistant 2026.12+ device registry compatibility (`via_device_id`):** Replaced the deprecated `via_device` tuple in fallback `MatrixDeviceEntity` `DeviceInfo` with `via_device_id` pointing to the registered Matrix hub device ID.

## [v2.0.2] - 2026-12-29

### Improved
- **Home Assistant Marketplace categories:** Added official Home Assistant integration categories (`buttons_remotes`, `plugs_switches`, `lighting.led_strips_controllers`) to `manifest.json` for HACS and Marketplace validation compliance.

## [v2.0.1] - 2026-12-29

### Fixed
- **Hassfest translation compliance**: Removed single quotes around placeholders in exception messages across `strings.json`, `translations/en.json`, and `translations/da.json`, and added an automated check in `scripts/validate.py`.

## [v2.0.0] - 2026-12-29

### Added
- **Universal electricity price overlay (`matrix_overlay_energy_prices.yaml`)**: Auto-detects common Home Assistant electricity price integrations (`Danish Energy Prices`, HACS `Nord Pool`, `Energi Data Service`, `ENTSO-E`, `Amber Electric`, `Tibber`, and custom sensors), adds native **Home Assistant Core Nord Pool** (`nordpool.get_prices_for_date`) support via a `config_entry` selector, adds selectable 1-hour or 15-minute preview slots with DST-safe timestamp matching, automatically derives daily min/max when missing from attributes, and exposes optional custom attribute overrides under **Advanced**.
- **Icon translations (`icons.json`)**: Native entity and service icons including state-aware on/off icons for `binary_sensor.<device>_overlay_active`.
- **Hardware reference documentation (`docs/hardware-reference.md`)**: Complete endpoint, CC 51 `warmWhite` bitmask, and Parameter 1–47 reference for **Matrix ZRB5120** and **Matrix ZDB5100**.
- **Multi-device `deactivate_overlay`**: `logic_group_matrix.deactivate_overlay` now accepts one or more device IDs in `device_id` to release multiple controllers in a single call.
- **Configurable hardware passthrough sources (`matrix_overlay_speaker_group.yaml`)**: Replaces hardcoded Sonos `TV` / `Line-in` checks with a configurable source list under **Advanced**.
- **Strict CI quality gates**: Added `ruff`, strict `mypy`, Jinja2 blueprint tests, and `coverage` enforcement (>= 95 % total, 100 % on `config_flow.py`) in GitHub Actions.

### Improved
- **Unified `device_id` parameter**: Replaced duplicate `device_id` + `device_ids` fields with a single required multi-select `device_id` field (accepting either a string or a list of strings) across `set_led`, `deactivate_overlay`, `commit_status_batch`, `configure_device`, and `set_global_rgb_level`.
- **Flexible `color` field on `set_led`**: Exposed and documented the template-friendly `color` field alongside `color_preset` and `rgb_color`.
- **Platinum reliability and availability**: Added `ConfigEntryNotReady` check when Z-Wave JS is not ready, live Z-Wave `node_status` availability tracking on per-controller entities, `async_remove_config_entry_device` and full worker/overlay/cache cleanup when devices are removed, and `model_id` matching during device discovery.
- **Stricter device validation and error handling**: All device-targeting actions now verify that every target is a supported Logic Group Matrix controller (`ZRB5120` or `ZDB5100`), wrap Z-Wave failures in translated `HomeAssistantError` exceptions, and report `failed_devices` cleanly on partial multi-device failures.
- **Blueprint quality and localization**: Dynamically resolves the active overlays sensor across all Home Assistant UI languages via `integration_entities('logic_group_matrix')`, modernizes selectors to `filter:` syntax, guards empty targets before `begin_status_batch`, switches speaker group tactile blink to `update_overlay`, and cleans up unused `trigger_variables` and Sentence case labels.

### Fixed
- **Cache invalidation edge cases**: Fixed external `zwave_js.invoke_cc_api` cache invalidation when `command_class` is passed as string `"51"`, added `device_id` support for external `light.turn_on`/`turn_off`/`toggle` invalidation, and restricted physical keypress override invalidation strictly to Central Scene (`CC 91`).
- **Blueprint defects**: Fixed invalid `action: homeassistant.fire_event` examples in four overlay blueprint descriptions (now `event: logic_group_matrix_overlay`), fixed numeric Central Scene release matching in `matrix_router.yaml` hold loops, fixed empty double-press fallback in `matrix_overlay_generic.yaml`, and fixed lifecycle cleanup when `input_zwave_devices` is left empty.
- **README action response documentation**: Aligned documented response keys across all actions with actual runtime responses.

### Breaking changes
- **Removed `device_ids` parameter**: `device_ids` has been removed from `set_led`, `commit_status_batch`, `configure_device`, and `set_global_rgb_level`. Update any automations or scripts calling `device_ids:` to use `device_id:` (which accepts both a single ID and a list of IDs), and re-import `matrix_status_led.yaml`.
- **Strict single-device overlay activation/update**: `activate_overlay` and `update_overlay` now raise a validation error if passed more than one device ID.
- **`configure_device` default**: `disable_local_led_indication` now defaults to `true` (disabling the built-in 5-second local blue press flash unless explicitly set to `false`).
- **`matrix_overlay_energy_prices.yaml` default sensor**: Removed the hardcoded `sensor.danish_energy_prices_current_price` default and `DKK/kWh` threshold unit so the blueprint is integration- and currency-agnostic.

## [v1.0.0] - 2026-12-26

### Added
- **Logic Group Matrix integration**: Native Home Assistant integration supporting both **Matrix ZRB5120** (dual relay) and **Matrix ZDB5100** (dimmer) wall controllers via Z-Wave JS with automatic device discovery.
- **Optimized CC 51 LED engine**: Single-packet CC 51 transmission (`warmWhite` bitmask encoding), per-button LED state cache and diffing, per-device `asyncio.Lock`, priority queueing (high-priority interactive overlays over coalesced status LED updates), and global Z-Wave concurrency limiting.
- **Automatic external cache invalidation**: Listens for external `zwave_js.invoke_cc_api` (CC 51), Matrix `light.turn_on`/`light.turn_off` calls, physical presses on standalone overrides, and Z-Wave node recovery so cached LED states stay synchronized.
- **Central overlay manager and shadow status cache**: Atomic `activate_overlay`, `update_overlay`, `deactivate_overlay`, and `clear_overlays` actions with failsafe watchdog timers and instant status-LED restoration on touched buttons without dark flashes.
- **RAM status LED batching**: `begin_status_batch`, `claim_status_buttons`, and `commit_status_batch` actions eliminate per-device YAML loops and `input_text` staging helpers.
- **Hardware provisioning actions**: Model-safe `configure_device` (Parameters 1-4 on ZRB5120, Parameter 1 only on ZDB5100, plus Parameters 7, 10, 11-13, and 20/28/36/44) and single-packet `set_global_rgb_level` (Parameter 14).
- **Entities and diagnostics**: Central `sensor.logic_group_matrix_active_overlays`, per-controller `binary_sensor.<device>_overlay_active` and `button.<device>_sync_leds`, UI Config/Options/Reconfigure flows, diagnostics with Z-Wave traffic statistics, and full English and Danish translations.
- **Six bundled automation blueprints**: `matrix_router.yaml`, `matrix_status_led.yaml`, `matrix_overlay_generic.yaml`, `matrix_overlay_playlist_picker.yaml`, `matrix_overlay_speaker_group.yaml`, and `matrix_overlay_energy_prices.yaml`.
