<img src="custom_components/logic_group_matrix/brand/icon.png" alt="Logic Group Matrix icon" width="64" height="64">

# Logic Group Matrix

[![Latest release](https://img.shields.io/github/v/release/mathias-jakobsen/mj-ha-logic-group-matrix)](https://github.com/mathias-jakobsen/mj-ha-logic-group-matrix/releases)
[![Validate](https://github.com/mathias-jakobsen/mj-ha-logic-group-matrix/actions/workflows/validate.yaml/badge.svg)](https://github.com/mathias-jakobsen/mj-ha-logic-group-matrix/actions/workflows/validate.yaml)
[![License](https://img.shields.io/github/license/mathias-jakobsen/mj-ha-logic-group-matrix)](LICENSE)

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=mathias-jakobsen&repository=mj-ha-logic-group-matrix&category=integration)

Unlock fast, flicker-free LED status indicators, interactive button overlays, and ready-to-use blueprints for **Logic Group Matrix ZRB5120** and **Matrix ZDB5100** Z-Wave wall controllers in Home Assistant. Automatically minimizes Z-Wave traffic while keeping your switches safe and responsive.

## Features

- **Fast, traffic-saving LED engine**: Uses single-packet CC 51 Switch Color updates with per-button caching and diffing so zero Z-Wave packets are sent when a button already shows the right color and blink state.
- **Interactive overlays with instant restore**: Temporarily take over a wall switch's buttons and LEDs (for example to pick a playlist, group speakers, or view electricity prices) with automatic button locking, failsafe timeout, and flash-free restoration of permanent status LEDs when done.
- **Priority status LED batching**: Evaluates multi-mode house status LEDs in memory across all wall switches without helper entities or YAML loops.
- **Model-safe hardware setup**: Provisions relays, dimmers, Central Scene, and enhanced LEDs safely per model (never touching ZDB5100 dimmer mode Parameter 4) plus single-packet Parameter 14 global RGB brightness scaling.
- **Six ready-to-import companion blueprints**: Covers button routing, 8-mode status LEDs, generic overlays, playlist picker, speaker grouping, and Danish electricity price previews.

## Supported devices

| Model | Type | Product ID | Local output decoupling | Enhanced CC 51 LEDs | Global RGB level (Param 14) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Logic Group Matrix ZRB5120** | 4-button wall switch with dual relay | `0x0325` | Parameters `1, 2, 3, 4 = 0` | Yes (Param `10 = 1`) | Yes |
| **Logic Group Matrix ZDB5100** | 4-button wall switch with dimmer | `0x0321` | Parameter `1 = 0` only (Params `2–4` untouched) | Yes (Param `10 = 1`) | Yes |

## Installation

### Install with HACS (recommended)

1. Click the **Open in HACS** button above (or open **HACS -> Custom repositories** and add `https://github.com/mathias-jakobsen/mj-ha-logic-group-matrix` with category **Integration**).
2. Search for **Logic Group Matrix** in HACS and click **Download**.
3. Restart Home Assistant.
4. Go to **Settings -> Devices & services -> Add integration** and search for **Logic Group Matrix**.
5. Ensure **Z-Wave JS** is running — all paired Matrix ZRB5120 and ZDB5100 wall controllers are discovered automatically.

<details>
<summary>Manual installation</summary>

1. Copy `custom_components/logic_group_matrix/` into your Home Assistant `/config/custom_components/` directory.
2. Restart Home Assistant.
3. Go to **Settings -> Devices & services -> Add integration** and search for **Logic Group Matrix**.

</details>

## Configuration

Default timing settings work well out of the box and can be adjusted anytime under **Settings -> Devices & services -> Logic Group Matrix -> Configure** or **Reconfigure**:

| Option | Default | Description |
| :--- | :--- | :--- |
| `overlay_pacing_ms` | `25 ms` | Pause between consecutive button updates on the same switch during interactive overlays. |
| `status_pacing_ms` | `40 ms` | Pause between consecutive button updates on the same switch during background status LED updates. |
| `max_concurrent_nodes` | `2` | Maximum number of Matrix controllers transmitting Z-Wave traffic simultaneously. |
| `failsafe_timeout_seconds` | `300 s` | Automatic overlay unlock and status LED restore timeout if an automation exits unexpectedly. |
| `legacy_two_step_reset` | `false` | Optional compatibility mode for older firmware that needs a direct packet before permanent status registers after blinking. |

### Preparing a new wall controller

Run `logic_group_matrix.configure_device` once per new switch from **Developer Tools -> Actions** to enable Central Scene, enhanced CC 51 LEDs, and model-safe output decoupling:

```yaml
action: logic_group_matrix.configure_device
data:
  device_id: <your_matrix_zwave_device_id>
  decouple_outputs: true
  enable_central_scene: true
  enable_enhanced_led: true
  disable_local_led_indication: true
```

## Companion blueprints

Import any of the six companion blueprints directly into Home Assistant. To get future updates, open **Settings -> Automations & scenes -> Blueprints**, open the menu next to a blueprint, and select **Re-import blueprint**.

| Blueprint | Purpose | Import |
| :--- | :--- | :--- |
| **Matrix router** (`matrix_router.yaml`) | Per-switch Central Scene button router with automatic overlay gatekeeping and hold-repeat loops | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmathias-jakobsen%2Fmj-ha-logic-group-matrix%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fmatrix_router.yaml) |
| **Matrix status LED** (`matrix_status_led.yaml`) | 8-mode priority status LED orchestrator using single-pass RAM batching | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmathias-jakobsen%2Fmj-ha-logic-group-matrix%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fmatrix_status_led.yaml) |
| **Matrix overlay - Generic** (`matrix_overlay_generic.yaml`) | Customizable 4-button transient overlay supporting picker and persistent panel modes | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmathias-jakobsen%2Fmj-ha-logic-group-matrix%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fmatrix_overlay_generic.yaml) |
| **Matrix overlay - Playlist picker** (`matrix_overlay_playlist_picker.yaml`) | Color-coded 4-slot media playlist selector with playback control | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmathias-jakobsen%2Fmj-ha-logic-group-matrix%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fmatrix_overlay_playlist_picker.yaml) |
| **Matrix overlay - Speaker group** (`matrix_overlay_speaker_group.yaml`) | Peer-to-peer multi-room speaker grouping controller with queue transfer | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmathias-jakobsen%2Fmj-ha-logic-group-matrix%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fmatrix_overlay_speaker_group.yaml) |
| **Matrix overlay - Energy prices** (`matrix_overlay_energy_prices.yaml`) | 4-hour electricity spot price indicator for [Danish Energy Prices](https://github.com/mathias-jakobsen/mj-ha-danish-energy-prices) | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmathias-jakobsen%2Fmj-ha-logic-group-matrix%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fmatrix_overlay_energy_prices.yaml) |

## Entities

- **Central hub (`Logic Group Matrix`)**:
  - `sensor.logic_group_matrix_active_overlays` — count of active overlays, with an `overlays` attribute mapping each active Z-Wave `device_id` to its session details.
- **Per discovered Matrix controller (ZRB5120 / ZDB5100)**:
  - `binary_sensor.<device>_overlay_active` — `on` while an overlay is active on that controller, with `overlay_type`, `active_buttons`, `model`, and `zwave_device_id` attributes.
  - `button.<device>_sync_leds` (Diagnostic) — flushes the device's LED cache and pushes cached permanent status LEDs to hardware.

## Actions and examples

<details>
<summary>Available service actions (10 actions)</summary>

- `logic_group_matrix.set_led` — direct or status register LED updates with caching and diffing.
- `logic_group_matrix.activate_overlay` — atomic button lock, failsafe timer, and high-priority overlay LEDs.
- `logic_group_matrix.update_overlay` — update metadata, active buttons, and/or live LEDs of an active overlay.
- `logic_group_matrix.deactivate_overlay` — release button lock, immediately restore cached status LEDs on touched buttons, and optionally fire `logic_group_matrix_overlay`.
- `logic_group_matrix.clear_overlays` — release all active overlays across all controllers.
- `logic_group_matrix.begin_status_batch` / `claim_status_buttons` / `commit_status_batch` — in-memory priority status LED batching.
- `logic_group_matrix.configure_device` — model-safe hardware parameter setup (ZRB5120 Params `1–4`; ZDB5100 Param `1` only; plus Params `7`, `10`, `11–13`, and `20/28/36/44`).
- `logic_group_matrix.set_global_rgb_level` — single-packet Parameter `14` global RGB brightness scaling.

</details>

## Data updates

- Runs purely locally (`local_push`) with zero polling.
- Automatically invalidates the LED cache when LEDs are modified externally via `zwave_js.invoke_cc_api`, `light.turn_on`/`light.turn_off`, or after Z-Wave node recovery.
- On Home Assistant restart, active overlays and the LED cache start clean so stale locks never persist and the first status LED pass synchronizes hardware cleanly.

## Known limitations

- Requires the official **Z-Wave JS** integration with Matrix ZRB5120 or ZDB5100 nodes already interviewed.
- Older switch firmware revisions may ignore permanent register updates immediately after blinking; enable `legacy_two_step_reset` in **Configure** if affected.

## Troubleshooting

- **LEDs do not change color or ignore blinking**: Run `logic_group_matrix.configure_device` with `enable_enhanced_led: true` (Parameter `10 = 1`), and verify Parameter `14` global RGB level is not `0, 0, 0`.
- **Relays or dimmer still toggle during overlays**: Run `logic_group_matrix.configure_device` with `decouple_outputs: true`.
- **LEDs out of sync after a power outage**: Press `button.<device>_sync_leds` or call `logic_group_matrix.set_led` with `force: true`.
- **Download diagnostics**: Open **Settings -> Devices & services -> Logic Group Matrix** (three-dot menu -> **Download diagnostics**) to inspect discovered models, active overlays, cache state, and Z-Wave packet savings (`commands_sent` vs. `commands_skipped_cache`).

## Removal

1. Go to **Settings -> Devices & services -> Logic Group Matrix** and delete the entry.
2. Uninstall the integration in HACS (or delete `/config/custom_components/logic_group_matrix/`) and restart Home Assistant.

## License

Licensed under the [MIT License](LICENSE).
