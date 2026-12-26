# Logic Group Matrix for Home Assistant

High-performance Home Assistant custom integration and companion blueprints for **Logic Group Matrix ZRB5120** (dual relay) and **Matrix ZDB5100** (dimmer) Z-Wave wall controllers.

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=mathias-jakobsen&repository=mj-ha-logic-group-matrix&category=integration)

---

## Supported devices

| Model | Type | Product ID | Local output decoupling | Enhanced CC 51 LEDs | Global RGB level (Param 14) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Logic Group Matrix ZRB5120** | 4-button wall switch with dual relay | `0x0325` | Parameters `1, 2, 3, 4 = 0` | Yes (Param `10 = 1`) | Yes |
| **Logic Group Matrix ZDB5100** | 4-button wall switch with dimmer | `0x0321` | Parameter `1 = 0` only (Params `2–4` untouched) | Yes (Param `10 = 1`) | Yes |

---

## Key features

- **Optimized Z-Wave 500-series LED engine**:
  - Single-packet CC 51 Switch Color transmission (`warmWhite` bitmask encoding per the Logic Group specification).
  - Per-device, per-button LED state caching and diffing (zero Z-Wave packets sent when a button already displays the requested color and blink state).
  - Per-node `asyncio.Lock` with priority queueing (interactive overlays immediately preempt coalesced background status LED updates) and a configurable global concurrency limit to prevent saturating Z-Wave USB controllers.
  - Automatic external cache invalidation when LEDs are changed via `zwave_js.invoke_cc_api` (CC 51), `light.turn_on`/`light.turn_off`, physical button presses on standalone overrides, or after Z-Wave node recovery.
- **Central overlay management & shadow status LED cache**:
  - Atomic `logic_group_matrix.activate_overlay` locks target buttons in memory (<1 ms), starts a failsafe watchdog timer, and sends high-priority overlay LEDs in one call.
  - Background status LED updates during an active overlay silently update the shadow status cache without transmitting to Z-Wave.
  - `logic_group_matrix.deactivate_overlay` unlocks buttons immediately and restores cached permanent status LEDs only on touched buttons without dark intermediate flashes.
- **RAM status LED batching**:
  - `begin_status_batch`, `claim_status_buttons`, and `commit_status_batch` evaluate priority modes once in memory across all target wall controllers without `input_text` helpers or per-device YAML loops.
- **Model-safe hardware provisioning**:
  - `logic_group_matrix.configure_device` automatically resolves each controller's hardware profile (Parameters `1–4` on ZRB5120; Parameter `1` only on ZDB5100 so dimmer mode Parameter `4` is never overwritten).
  - `logic_group_matrix.set_global_rgb_level` updates Parameter 14 across all 4 buttons in one Z-Wave packet per switch.

---

## Installation

### Via HACS (recommended)
1. Click the **Open in HACS** badge above (or add `https://github.com/mathias-jakobsen/mj-ha-logic-group-matrix` as a custom integration repository in HACS).
2. Install **Logic Group Matrix** and restart Home Assistant.
3. Go to **Settings -> Devices & services -> Add integration -> Logic Group Matrix**.
4. Ensure **Z-Wave JS** is running. All paired Matrix ZRB5120 and ZDB5100 devices are discovered automatically.

### Manual installation
Copy `custom_components/logic_group_matrix/` into your Home Assistant `config/custom_components/` directory, restart Home Assistant, and add **Logic Group Matrix** via the UI.

---

## Companion blueprints

Import any of the six companion blueprints directly into Home Assistant. To receive future blueprint updates, open **Settings -> Automations & scenes -> Blueprints**, click the menu next to the blueprint, and choose **Re-import blueprint**.

| Blueprint | Purpose | Import |
| :--- | :--- | :--- |
| **Matrix router** (`matrix_router.yaml`) | Per-switch Central Scene button router with automatic overlay gatekeeping and hold-repeat loops | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmathias-jakobsen%2Fmj-ha-logic-group-matrix%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fmatrix_router.yaml) |
| **Matrix status LED** (`matrix_status_led.yaml`) | 8-mode priority status LED orchestrator using single-pass RAM batching | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmathias-jakobsen%2Fmj-ha-logic-group-matrix%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fmatrix_status_led.yaml) |
| **Matrix overlay - Generic** (`matrix_overlay_generic.yaml`) | Customizable 4-button transient overlay supporting picker and persistent panel modes | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmathias-jakobsen%2Fmj-ha-logic-group-matrix%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fmatrix_overlay_generic.yaml) |
| **Matrix overlay - Playlist picker** (`matrix_overlay_playlist_picker.yaml`) | Color-coded 4-slot media playlist selector with playback control | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmathias-jakobsen%2Fmj-ha-logic-group-matrix%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fmatrix_overlay_playlist_picker.yaml) |
| **Matrix overlay - Speaker group** (`matrix_overlay_speaker_group.yaml`) | Peer-to-peer multi-room speaker grouping controller with queue transfer | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmathias-jakobsen%2Fmj-ha-logic-group-matrix%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fmatrix_overlay_speaker_group.yaml) |
| **Matrix overlay - Energy prices** (`matrix_overlay_energy_prices.yaml`) | 4-hour electricity spot price indicator for [Danish Energy Prices](https://github.com/mathias-jakobsen/mj-ha-danish-energy-prices) | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmathias-jakobsen%2Fmj-ha-logic-group-matrix%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fmatrix_overlay_energy_prices.yaml) |

---

## Configuration parameters

Configurable during initial setup, **Options**, or **Reconfigure**:

| Option | Default | Description |
| :--- | :--- | :--- |
| `overlay_pacing_ms` | `25` ms | Pause between consecutive button endpoints on the same device during interactive overlays. |
| `status_pacing_ms` | `40` ms | Pause between consecutive button endpoints on the same device during background status LED updates. |
| `max_concurrent_nodes` | `2` | Maximum number of Matrix controllers transmitting Z-Wave traffic simultaneously. |
| `failsafe_timeout_seconds` | `300` s | Automatic overlay unlock and status LED restore timeout if an automation exits unexpectedly. |
| `legacy_two_step_reset` | `false` | Optional compatibility mode sending a direct override packet before permanent status registers when leaving an overlay or blink state. |

---

## Entities created

- **Central hub (`Logic Group Matrix`)**:
  - `sensor.logic_group_matrix_active_overlays` — count of active overlays; `overlays` attribute maps each active Z-Wave `device_id` to its session details.
- **Per discovered Matrix controller (ZRB5120 / ZDB5100)**:
  - `binary_sensor.<device>_overlay_active` — `on` while an overlay is active on that controller, with `overlay_type`, `active_buttons`, `model`, and `zwave_device_id` attributes.
  - `button.<device>_sync_leds` (Diagnostic) — flushes the device's LED cache and pushes cached permanent status LEDs to hardware.

---

## Actions

- `logic_group_matrix.set_led` — direct or status register LED updates with caching and diffing.
- `logic_group_matrix.activate_overlay` — atomic lock, failsafe timer, and high-priority overlay LEDs.
- `logic_group_matrix.update_overlay` — update metadata, active buttons, and/or live LEDs of an active overlay.
- `logic_group_matrix.deactivate_overlay` — release lock, immediately restore cached status LEDs on touched buttons, and optionally fire `logic_group_matrix_overlay`.
- `logic_group_matrix.clear_overlays` — release all active overlays across all controllers.
- `logic_group_matrix.begin_status_batch` / `claim_status_buttons` / `commit_status_batch` — in-memory priority status LED batching.
- `logic_group_matrix.configure_device` — model-safe hardware parameter setup (ZRB5120 Params 1-4; ZDB5100 Param 1 only; plus Params 7, 10, 11-13, and 20/28/36/44).
- `logic_group_matrix.set_global_rgb_level` — single-packet Parameter 14 global RGB brightness scaling.

---

## Hardware preparation example

Run once per new wall controller from **Developer Tools -> Actions**:

```yaml
action: logic_group_matrix.configure_device
data:
  device_id: <your_matrix_zwave_device_id>
  decouple_outputs: true
  enable_central_scene: true
  enable_enhanced_led: true
  disable_local_led_indication: true
```

---

## Data updates & Home Assistant restarts

- Purely local push (`local_push`) with zero polling.
- On Home Assistant restart, active overlays and the `last_sent_leds` cache initialize empty so stale locks never persist and the first status LED run cleanly synchronizes hardware.

## Known limitations & troubleshooting

- **LEDs do not change color or ignore blinking**: Run `logic_group_matrix.configure_device` with `enable_enhanced_led: true` (Parameter 10 = `1`). Also ensure Parameter 14 global RGB level is not set to `0, 0, 0`.
- **Relays or dimmer still toggle during overlays**: Run `logic_group_matrix.configure_device` with `decouple_outputs: true`.
- **LEDs out of sync after a circuit breaker outage**: Press `button.<device>_sync_leds` or call `logic_group_matrix.set_led` with `force: true`.
- **Older firmware ignoring permanent register updates after blinking**: Enable `legacy_two_step_reset` under **Settings -> Devices & services -> Logic Group Matrix -> Configure**.
- **Diagnostics**: Download diagnostics from the integration page to inspect discovered models, active overlays, cache state, and Z-Wave packet savings (`commands_sent` vs. `commands_skipped_cache`).

## Removal

1. Delete the **Logic Group Matrix** entry under **Settings -> Devices & services**.
2. Remove the repository in HACS (or delete `config/custom_components/logic_group_matrix/`) and restart Home Assistant.
