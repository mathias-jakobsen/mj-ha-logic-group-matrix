# Logic Group Matrix Guidelines (Master Rulebook)

All AI interactions, Python modules, blueprints, translations, workflows, and documentation in this repository MUST strictly adhere to this Master Rulebook.

---

## 1. Core mandates (Mandatory across all files)

### 1.1 Casing: Sentence case everywhere
- All documentation, README text, UI labels, config flow titles, descriptions, service fields, blueprint inputs, option labels, changelog entries, and comments MUST use **Sentence case**.
- **Exceptions**: Proper nouns, brand names (`Home Assistant`, `HACS`, `Logic Group`, `Matrix`, `ZRB5120`, `ZDB5100`, `Z-Wave`, `Z-Wave JS`, `RGB`, `LED`, `CC 51`, `GitHub`), and integration display names in `manifest.json` follow standard capitalization.

### 1.2 Strict prohibition of emojis (NO EMOJIS)
- Do NOT use emojis anywhere in Python, YAML, JSON, Markdown, commit messages, release notes, or code comments. Use Material Design Icons (`mdi:`) for all UI icons.

### 1.3 100% generic & shareable (Zero personal data)
- NEVER hardcode personal entity IDs, device IDs, area names, private addresses, or installation-specific identifiers anywhere in code, blueprints, docs, or `services.yaml` examples.

### 1.4 Hardware safety across Matrix models
- **Matrix ZRB5120 (Dual Relay)**: Hardware relay decoupling uses Parameters `1, 2, 3, 4 = 0`.
- **Matrix ZDB5100 (Dimmer)**: Hardware dimmer decoupling uses **ONLY Parameter `1 = 0`**. NEVER write to Parameters `2, 3, 4` when decoupling a ZDB5100 (Parameter 4 controls dimmer mode: on/off, trailing edge, leading edge).
- Always resolve the device's `MatrixDeviceProfile` before sending hardware configuration parameters.

### 1.5 Architectural soundness & anti-patch mandate
- **Zero symptom treatment**: Fix root causes cleanly (Z-Wave pacing, per-device locking, cache invalidation, shadow state restoration); never add ad-hoc fallback patches.

---

## 2. Home Assistant Platinum Quality Scale & brand assets

This integration targets Home Assistant **Integration Quality Scale Platinum** (`quality_scale: "platinum"` in `manifest.json` and documented in `custom_components/logic_group_matrix/quality_scale.yaml`).

- **Local brand icons (mandatory)**: Maintain transparent lossless PNGs in `custom_components/logic_group_matrix/brand/icon.png` (`256x256`) and `brand/icon@2x.png` (`512x512`).
- **Pure async I/O (`async-dependency`)**: Zero blocking calls on the Home Assistant event loop.
- **Strict typing (`strict-typing`)**: Every Python module MUST start with `from __future__ import annotations` and include complete type annotations including typed `ConfigEntry.runtime_data`.
- **Service action standards (`action-setup`, `action-exceptions`, `exception-translations`)**: Register actions in `async_setup`, validate inputs strictly, and raise translated `HomeAssistantError` / `ServiceValidationError` exceptions.
- **Full EN + DA translation parity**: Keep `strings.json`, `translations/en.json`, and `translations/da.json` 100 % aligned on every key.

---

## 3. Validation, SemVer & HACS release workflow

- **Mandatory local validation before every commit**:
  ```bash
  python3 scripts/validate.py
  python3 -m unittest discover -s tests -v
  ```
- **Release**: Use `python3 scripts/release.py` (`patch|minor|major [--beta]`, `beta`, `rc`, `stable`) with matching entries in `CHANGELOG.md`.
- **Blueprint `source_url` stability**: Never rename or move published blueprint YAML paths under `blueprints/automation/`, and always provide defaults for any newly added blueprint inputs so Home Assistant's **Re-import blueprint** works safely without breaking existing automations.
