# Logic Group Matrix Guidelines (Master Rulebook)

All AI interactions, Python modules, blueprints, translations, workflows, tests, and documentation in this repository MUST strictly adhere to this Master Rulebook.

---

## 1. Core mandates (Mandatory across all files)

### 1.1 Casing: Sentence case everywhere
- All documentation, README text, UI labels, config flow titles, descriptions, service fields, blueprint inputs, option labels, changelog entries, and comments MUST use **Sentence case**.
- **Exceptions**: Proper nouns, brand names (`Home Assistant`, `HACS`, `Logic Group`, `Matrix`, `ZRB5120`, `ZDB5100`, `Z-Wave`, `Z-Wave JS`, `RGB`, `LED`, `CC 51`, `GitHub`), and integration display names in `manifest.json` follow standard capitalization.

### 1.2 Strict prohibition of emojis (NO EMOJIS)
- Do NOT use emojis anywhere in Python, YAML, JSON, Markdown, commit messages, release notes, or code comments. Use Material Design Icons (`mdi:`) for all UI icons.

### 1.3 100% generic and shareable (Zero personal data)
- NEVER hardcode personal entity IDs, device IDs, area names, private addresses, or installation-specific identifiers anywhere in code, blueprints, docs, tests, or `services.yaml` examples.

### 1.4 Mandatory approval before mutating audits or architectural shifts
- During reviews, audits, or design discussions, present findings and proposed changes first and execute edits only after explicit user approval.

### 1.5 Hardware safety across Matrix models
- **Matrix ZRB5120 (Dual Relay)**: Hardware relay decoupling uses Parameters `1, 2, 3, 4 = 0`.
- **Matrix ZDB5100 (Dimmer)**: Hardware dimmer decoupling uses **ONLY Parameter `1 = 0`**. NEVER write to Parameters `2, 3, 4` when decoupling a ZDB5100 (Parameter 4 controls dimmer mode: on/off, trailing edge, leading edge).
- Always resolve the device's `MatrixDeviceProfile` before sending hardware configuration parameters.

### 1.6 Architectural soundness and anti-patch mandate
- **Zero symptom treatment**: Fix root causes cleanly (Z-Wave pacing, per-device locking, cache invalidation, shadow state restoration); never add ad-hoc fallback patches.
- **Semantic purity**: Every variable, helper, and condition must have one clear, unambiguous responsibility.

---

## 2. Home Assistant Platinum Quality Scale and brand assets

This integration targets Home Assistant **Integration Quality Scale Platinum** (`quality_scale: "platinum"` in `manifest.json` and documented in `custom_components/logic_group_matrix/quality_scale.yaml`).

- **Local brand icons (mandatory)**: Maintain transparent lossless PNGs in `custom_components/logic_group_matrix/brand/icon.png` (`256x256`) and `brand/icon@2x.png` (`512x512`).
- **Pure async I/O (`async-dependency`)**: Zero blocking calls on the Home Assistant event loop.
- **Strict typing (`strict-typing`)**: Every Python module MUST start with `from __future__ import annotations` and include complete type annotations including typed `ConfigEntry.runtime_data`.
- **Entity and platform discipline**: Use `_attr_has_entity_name = True`, `_attr_translation_key`, deterministic `_attr_unique_id`, and clean unloading (`config-entry-unloading`) for all listeners, locks, and timers.
- **Service action standards (`action-setup`, `action-exceptions`, `exception-translations`)**: Register actions in `async_setup`, validate inputs strictly, and raise translated `HomeAssistantError` / `ServiceValidationError` exceptions.
- **Full EN + DA translation parity**: Keep `strings.json`, `translations/en.json`, and `translations/da.json` 100 % aligned on every key.

---

## 3. Variable naming conventions

- Use **full, clear English words** (`snake_case` in Python, YAML, and translation keys). Cryptic abbreviations (`cnt`, `tgt`, `cfg`, `val`, `res`) are forbidden in new or refactored code.
- Prefix boolean flags with `is_`, `has_`, or `should_`.
- Suffix counts and units clearly (`_count`, `_seconds`, `_ms`, `_index`).

---

## 4. Validation, SemVer, and HACS release workflow

- **Mandatory local validation before every commit**:
  ```bash
  python3 scripts/validate.py
  python3 -m unittest discover -s tests -v
  ```
  This verifies Python syntax and `from __future__ import annotations`, `manifest.json` and `hacs.json` metadata, 100 % EN/DA translation parity (`strings.json`, `translations/en.json`, `translations/da.json`), local `brand/` PNG dimensions (`256x256` and `512x512` RGBA), GitHub documentation compliance (`README.md` header/badges/HACS button/sections/Sentence case, root `LICENSE`, and no duplicate nested `README.md` per the workspace `.agents/rules/github-documentation.md` standard), zero emojis across the repository, and unit test regressions.
- **GitHub Actions**:
  - `.github/workflows/validate.yaml` enforces `hassfest`, `hacs/action`, `python3 scripts/validate.py`, and unit tests on pushes and pull requests.
  - `.github/workflows/release.yaml` automatically extracts the matching version section from `CHANGELOG.md` via `scripts/extract_release_notes.py` (including a compare link to the previous tag) and publishes the GitHub / HACS release on every `v*` tag (marking `*-*` tags such as `-beta01` or `-rc01` as pre-releases).
- **HACS-safe pre-release numbering**:
  - Pre-releases use 2-digit alphanumeric suffixes (`-beta01`..`-beta99`) managed automatically by `scripts/release.py` so every pre-release sorts strictly newest in both SemVer (`AwesomeVersion`) and GitHub's REST `/releases` API. Use `-betaNN` as the default pre-release track (use `-rcNN` only when the user explicitly requests a release candidate).
- **Semantic versioning policy (SemVer `MAJOR.MINOR.PATCH`)**:
  - The agent MUST evaluate the scope of changes since the last stable release and select the appropriate SemVer bump automatically:
    - **`PATCH` (`X.Y.Z`)**: Bug fixes, translation/copy polish, validation hardening, or internal reliability improvements with no new entities, options, or actions.
    - **`MINOR` (`X.Y.0`)**: Backwards-compatible new entities, options, blueprint inputs (with safe defaults), attributes, or service capabilities.
    - **`MAJOR` (`X.0.0`)**: Breaking entity ID, service schema, blueprint path, or configuration changes. Always obtain explicit user approval before starting or tagging a `MAJOR` bump.
- **Starting, escalating, and graduating beta cycles**:
  - First beta after a stable release: `python3 scripts/release.py patch --beta`, `minor --beta`, or `major --beta` (use `--dry-run` first to preview).
  - Subsequent betas in the same cycle: `python3 scripts/release.py beta` (`-beta02`, `-beta03`, ...).
  - Escalating a `PATCH` beta to `MINOR` when a new feature is added: `python3 scripts/release.py minor --beta`.
  - Graduating to stable (on explicit user request): review all accumulated changes since the last stable tag, write one cohesive stable entry in `CHANGELOG.md`, and run `python3 scripts/release.py stable`.
- **Changelog and HACS release notes standard (mandatory for every beta and stable release)**:
  - Maintain `CHANGELOG.md` in the repository root as the single source of truth. `scripts/release.py` enforces that `## [vX.Y.Z...] - YYYY-MM-DD` exists before bumping `manifest.json`, committing, tagging, or pushing.
  - **Language and tone**: Always write `CHANGELOG.md` in clear, user-facing **English**, using **Sentence case** and **zero emojis**.
  - **Section structure** (include only subsections that apply; never include empty headings):
    - `### Added` — new entities, blueprints, options, actions, or features
    - `### Improved` — reliability, UX, diagnostics, or workflow improvements
    - `### Fixed` — bug fixes
    - `### Breaking changes` — only when manual user action is required
  - **Bullet format**: Start every bullet with a bold feature or area prefix followed by what changed for the user (avoid internal variable names).
- **Blueprint `source_url` stability**: Never rename or move published blueprint YAML paths under `blueprints/automation/`, and always provide defaults for any newly added blueprint inputs so Home Assistant's **Re-import blueprint** works safely without breaking existing automations.
- **Multi-root development**: When opened alongside `mj-ha-config` in `mj-ha-ecosystem.code-workspace`, verify compatibility with Matrix router, status LED, and overlay automations before changing event contracts, blueprint inputs, or service schemas.
