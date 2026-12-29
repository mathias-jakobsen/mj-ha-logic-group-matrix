# Logic Group Matrix hardware reference

Technical reference compiled for **Logic Group Matrix ZRB5120** (dual relay, firmware 0.05) and **Logic Group Matrix ZDB5100** (dimmer, firmware 1.08) Z-Wave Plus wall controllers.

## Device identification and endpoints

| Property | Matrix ZRB5120 | Matrix ZDB5100 |
| :--- | :--- | :--- |
| Manufacturer | Logic Group A/S | Logic Group A/S |
| Manufacturer ID | `0x0234` | `0x0234` |
| Product Type ID | `0x0003` | `0x0003` |
| Product ID | `0x0325` | `0x0321` |
| Z-Wave security | Security S0, Security S2, SmartStart | Security S0, Security S2 |
| Radio | EU 868.4 MHz (Z-Wave Plus, 500 series) | EU 868.4 MHz (Z-Wave Plus, 500 series) |
| Internal load output | 2 relays (total max 5 A / 1150 W combined) | 1 dimmer (trailing or leading edge, T2A fuse) |

### Multi-channel endpoints

| Endpoint | Matrix ZRB5120 | Matrix ZDB5100 | Supported LED / scene classes |
| :--- | :--- | :--- | :--- |
| `0` (root) | Root controller | Root controller | Central Scene (V3), Configuration (V3), Switch Color (V1) |
| `1` | Pushbutton 1 (top left) | Pushbutton 1 (top left) | Basic, Switch Binary, Switch Color (CC 51) |
| `2` | Pushbutton 2 (top right) | Pushbutton 2 (top right) | Basic, Switch Binary, Switch Color (CC 51) |
| `3` | Pushbutton 3 (bottom left) | Pushbutton 3 (bottom left) | Basic, Switch Binary, Switch Color (CC 51) |
| `4` | Pushbutton 4 (bottom right) | Pushbutton 4 (bottom right) | Basic, Switch Binary, Switch Color (CC 51) |
| `5` | Relay output 1 | Built-in dimmer output | ZRB5120: Switch Binary; ZDB5100: Switch Multilevel + Binary |
| `6` | Relay output 2 | Not present | ZRB5120: Switch Binary |

## Enhanced LED control (Command Class 51 / Switch Color)

Enable **Parameter 10 = 1** (`enable_enhanced_led: true` in `logic_group_matrix.configure_device`) to unlock enhanced RGB LED control and hardware blinking on endpoints `1` to `4`.

Send `Command Class Switch Color Set` (`command_class: 51`, `method_name: "set"`) with `red`, `green`, `blue` (`0`–`255`) and encode the target register and blink behavior inside the **warmWhite** channel (`ID: 0`):

| Bit | Value | Name | Meaning |
| :--- | :---: | :--- | :--- |
| `7` | `128` | Blink | Enable hardware blinking using the RGB levels and half-period in bits `0`–`3`. |
| `6` | `64` | OFF status | Write color to the passive / OFF status register. |
| `5` | `32` | ON status | Write color to the active / ON status register. |
| `4` | `16` | Direct control | Apply color immediately as direct display until next press or Z-Wave command. |
| `0`–`3` | `1`–`15` | Blink time | Half-period in `0.1 s` units (e.g. `5` = `0.5 s` on, `0.5 s` off = `1 Hz`). Only active when Bit `7` is set. |

### Integration LED mode mapping

To make LED changes appear immediately in a single Z-Wave packet without requiring a physical button press, all permanent status modes include **Bit 4 (`16`)**:

| Integration `mode` | Base `warmWhite` value | Bits set | Hardware effect |
| :--- | :---: | :--- | :--- |
| `override` | `16` | Bit `4` | Temporary direct override; does not alter permanent ON/OFF status registers. |
| `status_on` | `48` | Bits `5 + 4` | Updates permanent ON register and displays immediately. |
| `status_off` | `80` | Bits `6 + 4` | Updates permanent OFF register and displays immediately. |
| `status_both` | `112` | Bits `6 + 5 + 4` | Updates both ON and OFF status registers and displays immediately. |
| `off` | `112` | Bits `6 + 5 + 4` | Sets RGB `(0, 0, 0)` across both permanent registers and displays immediately (never blinks). |

When `blink: true` is enabled on a non-`off` command, `128 | blink_interval` (`1`–`15`) is ORed into `warmWhite` (for example `override` + `blink_interval: 5` = `149`; `status_both` + `blink_interval: 5` = `245`).

## Configuration parameters (ZRB5120 vs. ZDB5100)

> [!CAUTION]
> **Critical hardware difference on Parameters 1–4**:
> - On **ZRB5120**, Parameters `1`–`4` map pushbuttons 1–4 to the two relays (`0` = decoupled).
> - On **ZDB5100**, **ONLY Parameter `1`** controls which buttons operate the internal dimmer (`0` = decoupled). Parameters `2`–`3` are dimming/on-off durations and **Parameter `4` controls dimmer mode (`0` = on/off, `1` = trailing edge, `2` = leading edge)**. Never write `0` to Parameter `4` on a ZDB5100 unless you intentionally want to disable dimming.

### Model-specific parameters (`1`–`9`)

| Param | Size | Matrix ZRB5120 (Dual Relay) | Matrix ZDB5100 (Dimmer) |
| :---: | :---: | :--- | :--- |
| `1` | 1 B | Pushbutton 1 relay bitmask (`0`=none, `1`=on R1, `2`=on R2, `16`=off R1, `32`=off R2; default `17`) | Local dimmer buttons bitmask (`0`=none, `1`=B1, `2`=B2, `4`=B3, `8`=B4; default `1`) |
| `2` | 1 B | Pushbutton 2 relay bitmask (default `34`) | Dimming duration 0–100% (`0`=immediate, `1`–`127`=seconds [default `5`], `128`–`255`=minutes) |
| `3` | 1 B | Pushbutton 3 relay bitmask (default `0`) | On/off transition duration (`0`=immediate [default], `1`–`127`=seconds, `128`–`255`=minutes) |
| `4` | 1 B | Pushbutton 4 relay bitmask (default `0`) | Dimmer mode (`0`=on/off only, `1`=trailing edge [default], `2`=leading edge) |
| `5` | 1 B | Relay 1 state after power-up (`0`=off [default], `1`=on) | Dimmer minimum level (`0`–`99`%, default `0`) |
| `6` | 1 B | Relay 2 state after power-up (`0`=off [default], `1`=on) | Dimmer maximum level (`1`–`99`%, default `99`) |
| `7` | 1 B | Central Scene notifications (`0`=disabled, `1`=enabled [default]) | Central Scene notifications (`0`=disabled, `1`=enabled [default]) |
| `8` | 1 B | Not used | Double-activation to 100% (`0`=disabled, `1`=enabled [default]) |
| `9` | 1 B | Not used | Light level at switch-on (`0`=last level [default], `1`–`99`=next only, `129`–`228`=every switch-on) |

### Shared controller parameters (`10`–`15`)

| Param | Size | Description |
| :---: | :---: | :--- |
| `10` | 1 B | Enhanced LED control (`0`=disabled [default], `1`=enabled — required for CC 51 `warmWhite` bitmask & blinking). |
| `11` | 1 B | Pushbutton debounce filter in `0.01 s` units (`1`–`255`, ZRB5120 also accepts `0`; default `5` = `50 ms`). |
| `12` | 1 B | Pushbutton press threshold in `0.01 s` units (`1`–`255`, ZRB5120 also accepts `0`; default `20` = `200 ms`). |
| `13` | 1 B | Pushbutton hold threshold in `0.01 s` units (`1`–`255`, ZRB5120 also accepts `0`; default `50` = `500 ms`). |
| `14` | 4 B | Global RGB master brightness across all 4 buttons: Byte 1 = Red (`0`–`255`), Byte 2 = Green (`0`–`255`), Byte 3 = Blue (`0`–`255`), Byte 4 = `0` (default `255, 255, 255, 0`). Packed unsigned 32-bit integer: `(R << 24) \| (G << 16) \| (B << 8)`. |
| `15` | 2 B | Association group secure transmission bitmask (ZRB5120 default `16383` for groups 2–15; ZDB5100 default `8191` for groups 2–14). |

### Per-button parameters (`16`–`47`, identical on both models)

Each button uses an 8-parameter block (`base = 16 + (button - 1) * 8`):

| Offset | Button 1 / 2 / 3 / 4 | Size | Description |
| :---: | :---: | :---: | :--- |
| `+0` | `16` / `24` / `32` / `40` | 1 B | Button mode (`0`=toggle/dim [default], `1`=auto-off timer, `2`=auto-on timer, `3`=always off/dim down, `4`=always on/dim up). |
| `+1` | `17` / `25` / `33` / `41` | 2 B | Timer duration in seconds (`0`–`43200`, default `300`). |
| `+2` | `18` / `26` / `34` / `42` | 4 B | Multi-Level Switch Set values: Byte 1 enable (`0`/`1`), Byte 2 upper (`0`–`99`, `255`), Byte 3 lower (`0`–`99`), Byte 4 `0`. |
| `+3` | `19` / `27` / `35` / `43` | 1 B | Incoming Binary Switch Set behavior (`0`=LED only [default], `1`=internal state + LED, `2`=act like physical press). |
| `+4` | `20` / `28` / `36` / `44` | 1 B | Local LED indication (`0`=disabled / external control only, `1`/`3`=follow switch, `2`/`4`=inverted switch, `5`=follow dimmer, `6`=inverted dimmer, `7`=5 s flash on press [default]). Set to `0` for clean Home Assistant LED control. |
| `+5` | `21` / `29` / `37` / `45` | 1 B | Default Switch Color interpretation when Parameter `10 = 0` (`0`=direct, `1`=OFF color [default], `2`=ON color). |
| `+6` | `22` / `30` / `38` / `46` | 4 B | ON indication RGB saturation: Byte 1 R (`0`), Byte 2 G (`0`), Byte 3 B (`127`), Byte 4 LED control (`0`). |
| `+7` | `23` / `31` / `39` / `47` | 4 B | OFF indication RGB saturation: Byte 1 R (`47`), Byte 2 G (`47`), Byte 3 B (`47`), Byte 4 LED control (`0`). |

## Association groups and factory reset

- **Root Endpoint (`0`), Group `1`**: Lifeline (Device Reset Locally + Central Scene notifications, max 5 nodes).
- **Endpoints `1`–`4`**: Group `1` Lifeline (`Basic Report`), Group `2` (`Basic Report` for multi-way sync), Group `3` (`Binary Switch Set`), Group `4` (`Multi-Level Switch Set / Start / Stop Level Change`).
- **Endpoint `5` (and `6` on ZRB5120)**: Group `1` Lifeline (`Binary Switch Report` on ZRB5120, `Multi-Level Switch Report` on ZDB5100), Group `2` (`Basic Report` for multi-way sync).
- **Inclusion / exclusion**: Press center button `(I)` under the cover once.
- **Factory reset**: Hold center button `(I)` under the cover for at least 10 seconds (only when the primary controller is missing or inoperable).
