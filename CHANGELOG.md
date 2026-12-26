# Changelog

All notable changes to this project will be documented in this file.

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
