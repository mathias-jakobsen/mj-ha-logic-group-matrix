<img src="custom_components/logic_group_matrix/brand/icon.png" alt="Logic Group Matrix icon" width="64" height="64">

# Logic Group Matrix

[![Latest release](https://img.shields.io/github/v/release/mathias-jakobsen/mj-ha-logic-group-matrix)](https://github.com/mathias-jakobsen/mj-ha-logic-group-matrix/releases)
[![Validate](https://github.com/mathias-jakobsen/mj-ha-logic-group-matrix/actions/workflows/validate.yaml/badge.svg)](https://github.com/mathias-jakobsen/mj-ha-logic-group-matrix/actions/workflows/validate.yaml)
[![License](https://img.shields.io/github/license/mathias-jakobsen/mj-ha-logic-group-matrix)](LICENSE)

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=mathias-jakobsen&repository=mj-ha-logic-group-matrix&category=integration)

Unlock fast, flicker-free LED status indicators, interactive button overlays, and ready-to-use blueprints for **Logic Group Matrix ZRB5120** and **Matrix ZDB5100** Z-Wave wall controllers in Home Assistant. Automatically minimizes Z-Wave traffic while keeping your switches safe and responsive.

## Features

- **Fast, traffic-saving LED engine**: Uses single-packet CC 51 Switch Color updates with per-button caching and diffing so zero Z-Wave packets are sent when a button already shows the right color and blink state.
- **Interactive overlays with instant restore**: Temporarily take over a wall switch's buttons and LEDs (for example to pick a playlist, group speakers, or preview electricity prices) with automatic button locking, failsafe timeout, and flash-free restoration of permanent status LEDs when done.
- **Priority status LED batching**: Evaluates multi-mode house status LEDs in memory across all wall switches without helper entities or YAML loops.
- **Model-safe hardware setup**: Provisions relays, dimmers, Central Scene, and enhanced LEDs safely per model (never touching ZDB5100 dimmer mode Parameter 4) plus single-packet Parameter 14 global RGB brightness scaling.
- **Seven ready-to-import companion blueprints**: Covers button routing, 8-mode status LEDs, generic overlays, modular weather and vehicle climate dashboard, playlist picker, speaker grouping, and a universal electricity price preview overlay.

## Supported devices

| Model | Type | Product ID | Local output decoupling | Enhanced CC 51 LEDs | Global RGB level (Param 14) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Logic Group Matrix ZRB5120** | 4-button wall switch with dual relay | `0x0325` | Parameters `1, 2, 3, 4 = 0` | Yes (Param `10 = 1`) | Yes |
| **Logic Group Matrix ZDB5100** | 4-button wall switch with dimmer | `0x0321` | Parameter `1 = 0` only (Params `2–4` untouched) | Yes (Param `10 = 1`) | Yes |

For full endpoint tables, CC 51 `warmWhite` bitmask math, and Parameters `1`–`47` across both models, see the [hardware reference](docs/hardware-reference.md).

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

Run `logic_group_matrix.configure_device` once per new switch from **Tools -> Actions** (or **Developer Tools -> Actions**) to enable Central Scene, enhanced CC 51 LEDs, disabled local press flash, and model-safe output decoupling:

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

Import any of the seven companion blueprints directly into Home Assistant. To get future updates, open **Settings -> Automations & scenes -> Blueprints**, open the menu next to a blueprint, and select **Re-import blueprint**.

| Blueprint | Purpose | Import |
| :--- | :--- | :--- |
| **Logic Group Matrix - Wall controller router** (`matrix_router.yaml`) | Per-switch Central Scene button router with automatic overlay gatekeeping and hold-repeat loops | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmathias-jakobsen%2Fmj-ha-logic-group-matrix%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fmatrix_router.yaml) |
| **Logic Group Matrix - Status LED** (`matrix_status_led.yaml`) | 8-mode priority status LED orchestrator using single-pass RAM batching | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmathias-jakobsen%2Fmj-ha-logic-group-matrix%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fmatrix_status_led.yaml) |
| **Logic Group Matrix - Overlay - Generic** (`matrix_overlay_generic.yaml`) | Customizable 4-button transient overlay supporting picker and persistent panel modes | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmathias-jakobsen%2Fmj-ha-logic-group-matrix%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fmatrix_overlay_generic.yaml) |
| **Logic Group Matrix - Overlay - Modular dashboard** (`matrix_overlay_dashboard.yaml`) | Modular 4-button morning weather and dual-vehicle climate preconditioning dashboard with standalone mobile push notifications | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmathias-jakobsen%2Fmj-ha-logic-group-matrix%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fmatrix_overlay_dashboard.yaml) |
| **Logic Group Matrix - Overlay - Playlist picker** (`matrix_overlay_playlist_picker.yaml`) | Color-coded 4-slot media playlist selector with playback control | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmathias-jakobsen%2Fmj-ha-logic-group-matrix%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fmatrix_overlay_playlist_picker.yaml) |
| **Logic Group Matrix - Overlay - Peer-to-peer speaker group controller** (`matrix_overlay_speaker_group.yaml`) | Peer-to-peer multi-room speaker grouping controller with queue transfer | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmathias-jakobsen%2Fmj-ha-logic-group-matrix%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fmatrix_overlay_speaker_group.yaml) |
| **Logic Group Matrix - Overlay - Energy prices** (`matrix_overlay_energy_prices.yaml`) | Universal 4-slot electricity price indicator (hourly or 15-minute slots) supporting Nord Pool, Danish Energy Prices, Energi Data Service, ENTSO-E, Amber, Tibber, and custom sensors | [![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmathias-jakobsen%2Fmj-ha-logic-group-matrix%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fmatrix_overlay_energy_prices.yaml) |

## Entities

- **Central hub (`Logic Group Matrix`)**:
  - `sensor.logic_group_matrix_active_overlays` — count of active overlays, with an `overlays` attribute mapping each active Z-Wave `device_id` to its session details.
- **Per discovered Matrix controller (ZRB5120 / ZDB5100)**:
  - `binary_sensor.<device>_overlay_active` — `on` while an overlay is active on that controller, with `overlay_type`, `active_buttons`, `model`, and `zwave_device_id` attributes. Automatically becomes `unavailable` when the Z-Wave node reports `dead` or `unavailable`.
  - `button.<device>_sync_leds` (Diagnostic) — flushes the device's LED cache and pushes cached permanent status LEDs to hardware.

## Actions and examples

All 10 service actions can be called from **Tools -> Actions** (or **Developer Tools -> Actions**), automations, or scripts. Multi-device actions accept either a single device ID string or a list of device IDs in `device_id`. Click any action below to expand its full parameter table, response data, and ready-to-paste YAML example.

| Action | Response | Purpose |
| :--- | :--- | :--- |
| `logic_group_matrix.set_led` | Optional | Set RGB colors, brightness, mode, or hardware blinking on one or more switches. |
| `logic_group_matrix.activate_overlay` | Optional | Lock buttons, start a failsafe watchdog, and display high-priority overlay LEDs on one switch. |
| `logic_group_matrix.update_overlay` | Optional | Update locked buttons, metadata, or live LEDs on an active overlay. |
| `logic_group_matrix.deactivate_overlay` | Optional | Unlock active overlays on one or more switches and restore cached permanent status LEDs. |
| `logic_group_matrix.clear_overlays` | None | Release all active overlays across all Matrix controllers. |
| `logic_group_matrix.begin_status_batch` | Required | Start an in-memory priority status LED staging batch (`batch_id`). |
| `logic_group_matrix.claim_status_buttons` | None | Assign unclaimed buttons inside an active status LED batch. |
| `logic_group_matrix.commit_status_batch` | Optional | Update the shadow status cache and transmit only changed unlocked buttons. |
| `logic_group_matrix.configure_device` | Optional | Apply model-safe Z-Wave hardware parameters (ZRB5120 / ZDB5100). |
| `logic_group_matrix.set_global_rgb_level` | None | Set Parameter 14 master RGB brightness across all 4 buttons in one packet. |

<details>
<summary><code>logic_group_matrix.set_led</code> — Set LED colors, mode, and hardware blinking</summary>

Controls RGB LED colors, permanent status registers, direct overrides, brightness, and hardware blinking via Z-Wave CC 51 with automatic caching and diffing. All permanent modes (`status_both`, `status_on`, `status_off`, `off`) also set Bit 4 (`WW_BIT_DIRECT`) so physical LEDs update immediately in a single Z-Wave packet without waiting for a button press.

| Parameter | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `device_id` | Yes | — | Single Matrix Z-Wave device ID or a list of Matrix Z-Wave device IDs. |
| `leds` | No | — | Per-button map (`"1"`–`"4"`) to color preset names, `[r, g, b]` lists, or objects (`color`, `brightness`, `mode`, `blink`, `blink_interval`). |
| `buttons` | No | `["1","2","3","4"]` | Buttons (`"1"`–`"4"`) to update when not using `leds`. |
| `color` | No | — | Flexible color value for YAML/templates: preset name, `[r, g, b]` list, or `false` to turn off. Takes precedence over `color_preset` and `rgb_color`. |
| `color_preset` | No | — | Named preset: `red`, `green`, `blue`, `yellow`, `cyan`, `magenta`, `purple`, `white`, `orange`, `off`, or `custom`. |
| `rgb_color` | No | — | Custom `[red, green, blue]` list (`0`–`255` each) when `color_preset` is `custom` or omitted. |
| `brightness` | No | `100` | LED brightness percentage (`0`–`100`). |
| `mode` | No | `status_both` | Target CC 51 register: `status_both` (`112`), `status_on` (`48`), `status_off` (`80`), `override` (`16`), or `off` (`112`). |
| `blink` | No | `false` | Enable hardware-level LED blinking. |
| `blink_interval` | No | `5` | Blink half-period in `0.1 s` units (`1`–`15`, default `0.5 s`). |
| `clear_unselected` | No | `false` | Turn off buttons not included in `buttons` or `leds`. |
| `force` | No | `false` | Bypass LED cache diffing and always transmit. |

**Response data** *(optional)*: Returns `{"success", "devices_updated", "commands_sent", "commands_skipped", "commands_failed", "failed_devices"}`. Raises a translated `HomeAssistantError` if all targeted devices fail transmission.

```yaml
action: logic_group_matrix.set_led
data:
  device_id:
    - <your_matrix_zwave_device_id_1>
    - <your_matrix_zwave_device_id_2>
  leds:
    "1":
      color: green
      brightness: 60
      mode: status_both
    "2":
      color: [255, 140, 0]
      brightness: 80
      blink: true
      blink_interval: 5
```

</details>

<details>
<summary><code>logic_group_matrix.activate_overlay</code> — Start an interactive button overlay</summary>

Atomically locks buttons in the overlay registry on a single switch, starts a failsafe timeout watchdog, and sends temporary high-priority overlay LEDs.

| Parameter | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `device_id` | Yes | — | Single target Matrix Z-Wave device ID. |
| `overlay_type` | No | `default` | Identifier for the overlay session (for example `playlist_picker` or `generic`). |
| `active_buttons` | No | Buttons in `leds` (or all 4) | Buttons (`"1"`–`"4"`) locked by this overlay. |
| `leds` | No | — | Per-button temporary override LED map (`"1"`–`"4"`). |
| `brightness` | No | `80` | Default LED brightness percentage (`0`–`100`) for overlay buttons. |
| `blink` | No | `false` | Default hardware blink flag for overlay buttons. |
| `blink_interval` | No | `5` | Default blink half-period in `0.1 s` units (`1`–`15`). |
| `metadata` | No | `{}` | Optional key-value dictionary stored with the active overlay session. |
| `failsafe_timeout` | No | Integration default (`300 s`) | Per-overlay failsafe unlock timeout in seconds (`0`–`3600`; `0` disables watchdog). |
| `fire_event` | No | `false` | Emit a `logic_group_matrix_overlay` lifecycle event with `action: activate`. |

**Response data** *(optional)*: Returns `{"success", "device_id", "is_active", "overlay_type", "active_buttons", "commands_sent", "commands_skipped"}`.

```yaml
action: logic_group_matrix.activate_overlay
data:
  device_id: <your_matrix_zwave_device_id>
  overlay_type: playlist_picker
  active_buttons: ["1", "2", "3", "4"]
  leds:
    "1": blue
    "2": green
    "3": purple
    "4": orange
  brightness: 80
  failsafe_timeout: 60
```

</details>

<details>
<summary><code>logic_group_matrix.update_overlay</code> — Update an active overlay</summary>

Updates metadata, locked buttons, or live LEDs on an already active overlay session on a single switch without releasing the lock.

| Parameter | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `device_id` | Yes | — | Single target Matrix Z-Wave device ID. |
| `overlay_type` | No | Unchanged | Optional updated overlay type identifier. |
| `active_buttons` | No | Unchanged | Optional updated list of locked buttons (`"1"`–`"4"`). |
| `leds` | No | — | Optional per-button override LED updates sent at high priority. |
| `brightness` | No | `80` | Default brightness percentage (`0`–`100`) for updated LEDs. |
| `blink` | No | `false` | Default hardware blink flag for updated LEDs. |
| `blink_interval` | No | `5` | Default blink half-period in `0.1 s` units (`1`–`15`). |
| `metadata` | No | — | Optional dictionary merged into the active overlay metadata. |
| `force` | No | `false` | Bypass LED cache diffing for this update. |

**Response data** *(optional)*: Returns `{"success", "device_id", "is_active", "overlay_type", "active_buttons", "commands_sent", "commands_skipped"}` (or `{"success": false, "is_active": false, ...}` when no overlay is active).

```yaml
action: logic_group_matrix.update_overlay
data:
  device_id: <your_matrix_zwave_device_id>
  leds:
    "2":
      color: green
      blink: true
  metadata:
    selected_slot: 2
```

</details>

<details>
<summary><code>logic_group_matrix.deactivate_overlay</code> — Exit overlays and restore status LEDs</summary>

Releases the overlay button lock on one or more controllers and immediately restores cached permanent status LEDs on touched buttons without dark flashes.

| Parameter | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `device_id` | Yes | — | Single Matrix Z-Wave device ID or list of Matrix Z-Wave device IDs. |
| `restore_status_leds` | No | `true` | Immediately restore cached permanent status LEDs on endpoints touched by the overlay. |
| `event_action` | No | `deactivate` | Action string emitted in `logic_group_matrix_overlay` (for example `deactivate`, `timeout`, or `playing`). |
| `event_data` | No | `{}` | Optional extra key-value fields merged into the lifecycle event. |
| `fire_event` | No | `true` | Emit a `logic_group_matrix_overlay` completion event. |

**Response data** *(optional)*: For a single device, returns `{"success", "was_active", "device_id", "overlay_type", "commands_sent", "commands_skipped"}`. For multiple devices, returns `{"success", "deactivated_count", "commands_sent", "commands_skipped", "devices": {<device_id>: ...}}`.

```yaml
action: logic_group_matrix.deactivate_overlay
data:
  device_id: <your_matrix_zwave_device_id>
  restore_status_leds: true
  event_action: deactivate
```

</details>

<details>
<summary><code>logic_group_matrix.clear_overlays</code> — Clear all active overlays</summary>

Releases every active overlay session across all Matrix controllers (useful on cleanup or mode changes).

| Parameter | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `restore_status_leds` | No | `true` | Immediately restore cached permanent status LEDs on all cleared controllers. |
| `fire_event` | No | `true` | Emit `logic_group_matrix_overlay` deactivate events for each cleared controller. |

```yaml
action: logic_group_matrix.clear_overlays
data:
  restore_status_leds: true
  fire_event: true
```

</details>

<details>
<summary><code>logic_group_matrix.begin_status_batch</code> — Start a priority status LED batch</summary>

Starts a temporary in-memory, first-claim-wins staging batch for evaluating multi-mode status LEDs cleanly without helper entities. Takes no parameters and requires `response_variable`.

**Response data**: Returns `{"batch_id": "<id>"}` to pass into `claim_status_buttons` and `commit_status_batch`.

```yaml
action: logic_group_matrix.begin_status_batch
response_variable: led_batch
```

</details>

<details>
<summary><code>logic_group_matrix.claim_status_buttons</code> — Claim buttons inside a status LED batch</summary>

Assigns unclaimed buttons (`"1"`–`"4"`) in an active status LED staging batch. Higher-priority calls claim buttons first; later calls skip already-claimed buttons.

| Parameter | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `batch_id` | Yes | — | Batch identifier returned by `logic_group_matrix.begin_status_batch`. |
| `buttons` | No | — | Buttons (`"1"`–`"4"`) to claim for this priority mode. |
| `color` | No | `off` | Color preset name (for example `red`, `green`, `blue`) or `[red, green, blue]` list. |
| `brightness` | No | `50` | LED brightness percentage (`0`–`100`). |
| `mode` | No | `status_both` | Hardware register mode: `status_both`, `status_on`, `status_off`, `override`, or `off`. |
| `blink` | No | `false` | Enable hardware blinking for claimed buttons. |
| `blink_interval` | No | `5` | Blink half-period in `0.1 s` units (`1`–`15`). |
| `clear_unselected` | No | `false` | Claim all remaining unclaimed buttons as `off` (typically used on the final fallback step). |

```yaml
action: logic_group_matrix.claim_status_buttons
data:
  batch_id: "{{ led_batch.batch_id }}"
  buttons: ["1", "2"]
  color: red
  brightness: 70
  blink: true
```

</details>

<details>
<summary><code>logic_group_matrix.commit_status_batch</code> — Commit and transmit a status LED batch</summary>

Updates the shadow status LED cache for all target Matrix controllers and transmits only changed, unlocked buttons (buttons held by an active overlay are updated silently in shadow cache and restored when the overlay exits).

| Parameter | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `batch_id` | Yes | — | Batch identifier returned by `logic_group_matrix.begin_status_batch`. |
| `device_id` | Yes | — | Single target Matrix Z-Wave device ID or a list of Matrix Z-Wave device IDs. |
| `force` | No | `false` | Bypass LED cache diffing and transmit all unlocked claimed buttons. |

**Response data** *(optional)*: Returns `{"success", "devices_updated", "commands_sent", "commands_skipped", "commands_failed", "failed_devices"}`.

```yaml
action: logic_group_matrix.commit_status_batch
data:
  batch_id: "{{ led_batch.batch_id }}"
  device_id:
    - <your_matrix_zwave_device_id_1>
    - <your_matrix_zwave_device_id_2>
```

</details>

<details>
<summary><code>logic_group_matrix.configure_device</code> — Model-safe Z-Wave hardware provisioning</summary>

Applies safe Z-Wave configuration parameters per detected Matrix model (Parameters `1–4` on ZRB5120; Parameter `1` only on ZDB5100 so dimmer mode Parameter `4` is never overwritten).

| Parameter | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `device_id` | Yes | — | Single target Matrix Z-Wave device ID or a list of Matrix Z-Wave device IDs. |
| `decouple_outputs` | No | `true` | Decouple pushbuttons from internal relays (ZRB5120 Params `1–4`) or dimmer (ZDB5100 Param `1` only). |
| `enable_central_scene` | No | `true` | Set Parameter `7 = 1` so button presses emit Central Scene events. |
| `enable_enhanced_led` | No | `true` | Set Parameter `10 = 1` to unlock extended CC 51 `warmWhite` bitmask and hardware blinking. |
| `disable_local_led_indication` | No | `true` | Set Parameters `20`, `28`, `36`, `44 = 0` to disable the built-in 5-second local press flash. |
| `debounce_ms` | No | Unchanged (`50 ms`) | Optional Parameter `11` button debounce filter in ms (`10`–`2550`, step `10`). |
| `press_threshold_ms` | No | Unchanged (`200 ms`) | Optional Parameter `12` press threshold in ms (`10`–`2550`, step `10`). |
| `hold_threshold_ms` | No | Unchanged (`500 ms`) | Optional Parameter `13` hold threshold in ms (`10`–`2550`, step `10`). |

**Response data** *(optional)*: Returns `{"success": true, "devices": {<device_id>: {"model": ..., "parameters_applied": [...]}}}`.

```yaml
action: logic_group_matrix.configure_device
data:
  device_id: <your_matrix_zwave_device_id>
  decouple_outputs: true
  enable_central_scene: true
  enable_enhanced_led: true
  disable_local_led_indication: true
```

</details>

<details>
<summary><code>logic_group_matrix.set_global_rgb_level</code> — Set master RGB brightness (Parameter 14)</summary>

Sets Parameter `14` (master red, green, and blue LED brightness across all 4 buttons) in a single Z-Wave packet per controller — ideal for day/night LED dimming.

| Parameter | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `device_id` | Yes | — | Single target Matrix Z-Wave device ID or a list of Matrix Z-Wave device IDs. |
| `red` | Yes | `255` | Global red channel scaling (`0`–`255`). |
| `green` | Yes | `255` | Global green channel scaling (`0`–`255`). |
| `blue` | Yes | `255` | Global blue channel scaling (`0`–`255`). |

```yaml
action: logic_group_matrix.set_global_rgb_level
data:
  device_id:
    - <your_matrix_zwave_device_id_1>
    - <your_matrix_zwave_device_id_2>
  red: 60
  green: 60
  blue: 60
```

</details>

## Data updates

- Runs purely locally (`local_push`) with zero polling.
- Automatically invalidates the LED cache when LEDs are modified externally via `zwave_js.invoke_cc_api`, `light.turn_on`/`light.turn_off`, or after Z-Wave node recovery.
- Tracks Z-Wave `node_status` entities live so per-controller entities reflect `unavailable` when a node drops offline.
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
