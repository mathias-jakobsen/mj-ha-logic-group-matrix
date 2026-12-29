#!/usr/bin/env python3
"""Validate Home Assistant custom integration syntax, metadata, translations, blueprints, and brand assets."""

from __future__ import annotations

import json
import pathlib
import py_compile
import re
import struct

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+(?:-(?:beta|rc)\d{2})?$")
EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\U00002600-\U000027BF]")
QUOTED_PLACEHOLDER_RE = re.compile(r"'\{[a-zA-Z0-9_]+\}'")
EXPECTED_SOURCE_PREFIX = (
    "https://github.com/mathias-jakobsen/mj-ha-logic-group-matrix/blob/main/"
)
REQUIRED_README_SECTIONS = [
    "Features",
    "Installation",
    "Configuration",
    "Data updates",
    "Known limitations",
    "Troubleshooting",
    "Removal",
    "License",
]
HEADING_PROPER_NOUNS = {
    "Home", "Assistant", "HACS", "GitHub", "ESPHome", "YAML", "UI", "CI", "MIT",
    "LED", "LEDs", "RGB", "UV", "API", "URL", "EV", "TV", "TVs", "CC", "RS485",
    "RTU", "UART", "ESP8266", "ESP32", "DK1", "DK2", "DMI", "CAP", "GPS", "PEM",
    "DER", "SHA-256", "HTTP", "HTTPS", "TLS", "VAT", "LRU", "Modbus", "Wavin",
    "AHC9000", "Jablotron", "AC-116", "Logic", "Group", "Matrix", "ZRB5120",
    "ZDB5100", "Z-Wave", "Zigbee", "Zigbee2MQTT", "Matter", "Hue", "IKEA",
    "Govee", "Tesla", "Danish", "Denmark", "Dynamic", "Lighting", "Weather",
    "Energinet", "DataHub", "Nord", "Pool", "Open-Meteo", "MeteoAlarm",
    "OpenStreetMap", "Nominatim", "MJ", "Bento", "Compact",
}


def validate_heading_sentence_case(heading: str) -> None:
    """Verify a Markdown heading uses Sentence case."""
    cleaned = re.sub(r"`[^`]+`", "", heading)
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cleaned).strip()
    if not cleaned:
        return
    for segment in re.split(r"\s+-\s+|:\s+|\s+/\s+", cleaned):
        words = re.findall(r"[A-Za-z][A-Za-z0-9-]*", segment)
        if not words:
            continue
        for word in words[1:]:
            if word[0].isupper() and not word.isupper() and word not in HEADING_PROPER_NOUNS:
                raise SystemExit(
                    f"ERROR: README.md heading '{heading}' appears to use Title Case "
                    f"(unexpected capitalized word '{word}'); use Sentence case."
                )


def validate_documentation(domain_dir: pathlib.Path, manifest: dict[str, object]) -> None:
    """Enforce the workspace GitHub documentation standard on README.md and LICENSE."""
    domain = domain_dir.name
    readme_path = ROOT / "README.md"
    license_path = ROOT / "LICENSE"
    if not readme_path.is_file():
        raise SystemExit("ERROR: Missing README.md in repository root.")
    if not license_path.is_file() or "MIT License" not in license_path.read_text(encoding="utf-8"):
        raise SystemExit("ERROR: Missing or non-MIT LICENSE file in repository root.")
    nested_readme = domain_dir / "README.md"
    if nested_readme.exists():
        raise SystemExit(
            f"ERROR: Duplicate {nested_readme.relative_to(ROOT)} found; "
            "root README.md must be the single source of truth."
        )

    doc_url = str(manifest.get("documentation", "")).rstrip("/")
    repo_match = re.search(r"github\.com/([^/]+/[^/]+)$", doc_url)
    if not repo_match:
        raise SystemExit(f"ERROR: Cannot extract GitHub owner/repo from manifest documentation URL '{doc_url}'.")
    owner_repo = repo_match.group(1)
    owner, repo_name = owner_repo.split("/", 1)

    readme = readme_path.read_text(encoding="utf-8")
    required_snippets = [
        (f"custom_components/{domain}/brand/icon.png", "brand icon"),
        (f"img.shields.io/github/v/release/{owner_repo}", "latest release badge"),
        (f"github.com/{owner_repo}/actions/workflows/validate.yaml/badge.svg", "CI validation badge"),
        (f"img.shields.io/github/license/{owner_repo}", "license badge"),
        (
            f"my.home-assistant.io/redirect/hacs_repository/?owner={owner}&repository={repo_name}&category=integration",
            "Open in HACS button",
        ),
    ]
    for snippet, label in required_snippets:
        if snippet not in readme:
            raise SystemExit(f"ERROR: README.md is missing required {label} ({snippet}).")

    in_code_block = False
    h2_headings: list[str] = []
    for line in readme.splitlines():
        if line.strip().startswith("```"):
            in_code_block = not in_code_block
            continue
        if in_code_block:
            continue
        if line.startswith("## "):
            title = line[3:].strip()
            h2_headings.append(title)
            validate_heading_sentence_case(title)
        elif line.startswith("### "):
            validate_heading_sentence_case(line[4:].strip())

    last_idx = -1
    for required in REQUIRED_README_SECTIONS:
        if required not in h2_headings:
            raise SystemExit(f"ERROR: README.md is missing required section '## {required}'.")
        idx = h2_headings.index(required)
        if idx < last_idx:
            raise SystemExit(
                f"ERROR: README.md section '## {required}' is out of canonical order."
            )
        last_idx = idx

    validate_services_documentation(domain_dir, readme)


def parse_services_yaml(services_path: pathlib.Path) -> dict[str, list[str]]:
    """Extract service names and parameter field names from services.yaml without external deps."""
    services: dict[str, list[str]] = {}
    current_service: str | None = None
    in_fields = False
    for raw_line in services_path.read_text(encoding="utf-8").splitlines():
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            continue
        top_match = re.match(r"^([a-z0-9_]+):(?:\s*\{\})?\s*$", raw_line)
        if top_match:
            current_service = top_match.group(1)
            services[current_service] = []
            in_fields = False
            continue
        if current_service is None:
            continue
        if re.match(r"^  fields:\s*$", raw_line):
            in_fields = True
            continue
        if re.match(r"^  [a-z0-9_]+:", raw_line):
            in_fields = False
            continue
        if in_fields:
            field_match = re.match(r"^    ([a-z0-9_]+):", raw_line)
            if field_match:
                services[current_service].append(field_match.group(1))
    return services


def validate_services_documentation(domain_dir: pathlib.Path, readme: str) -> None:
    """Verify every action and parameter in services.yaml is documented with examples in README.md."""
    services_path = domain_dir / "services.yaml"
    if not services_path.is_file():
        return
    services = parse_services_yaml(services_path)
    if not services:
        return

    section_match = re.search(
        r"^## Actions and examples\s*$([\s\S]*?)(?=^## |\Z)",
        readme,
        flags=re.MULTILINE,
    )
    if not section_match:
        raise SystemExit(
            "ERROR: services.yaml defines actions, so README.md must include '## Actions and examples'."
        )
    section_body = section_match.group(1)
    if "```yaml" not in section_body:
        raise SystemExit(
            "ERROR: '## Actions and examples' in README.md must include YAML syntax examples."
        )

    domain = domain_dir.name
    for service_name, fields in services.items():
        full_action = f"{domain}.{service_name}"
        if full_action not in section_body:
            raise SystemExit(
                f"ERROR: Action '{full_action}' from services.yaml is not documented in README.md."
            )
        if f"action: {full_action}" not in section_body:
            raise SystemExit(
                f"ERROR: Action '{full_action}' is missing a YAML example ('action: {full_action}') in README.md."
            )
        for field_name in fields:
            if f"`{field_name}`" not in section_body:
                raise SystemExit(
                    f"ERROR: Parameter '{field_name}' of action '{full_action}' is not documented in README.md."
                )


class _BlueprintYamlLoader(yaml.SafeLoader):
    """YAML SafeLoader supporting Home Assistant !input tags."""


def _construct_input(loader: yaml.Loader, node: yaml.Node) -> str:
    """Parse Home Assistant !input tag as a string placeholder."""
    return f"!input {loader.construct_scalar(node)}"


_BlueprintYamlLoader.add_constructor("!input", _construct_input)


def collect_keys(obj: object, prefix: str = "") -> set[str]:
    """Recursively collect dotted dictionary keys."""
    keys: set[str] = set()
    if isinstance(obj, dict):
        for key, value in obj.items():
            full = f"{prefix}.{key}" if prefix else str(key)
            keys.add(full)
            keys |= collect_keys(value, full)
    return keys


def find_domain_dir() -> pathlib.Path:
    """Locate the single integration directory under custom_components/."""
    base = ROOT / "custom_components"
    if not base.is_dir():
        raise SystemExit("ERROR: Missing custom_components/ directory.")
    domains = [p for p in base.iterdir() if p.is_dir() and not p.name.startswith(".")]
    if len(domains) != 1:
        raise SystemExit(
            f"ERROR: HACS requires exactly 1 integration under custom_components/, found {len(domains)}."
        )
    return domains[0]


def _collect_declared_inputs(input_tree: object) -> set[str]:
    """Recursively collect all declared blueprint input keys (including nested sections)."""
    declared: set[str] = set()
    if isinstance(input_tree, dict):
        for key, value in input_tree.items():
            if isinstance(value, dict) and isinstance(value.get("input"), dict):
                declared |= _collect_declared_inputs(value["input"])
            else:
                declared.add(str(key))
    return declared


def _collect_used_inputs(node: object) -> set[str]:
    """Recursively collect all !input references parsed as '!input <key>'."""
    used: set[str] = set()
    if isinstance(node, str) and node.startswith("!input "):
        used.add(node[7:].strip())
    elif isinstance(node, dict):
        for value in node.values():
            used |= _collect_used_inputs(value)
    elif isinstance(node, list):
        for item in node:
            used |= _collect_used_inputs(item)
    return used


def validate_blueprints() -> int:
    """Validate YAML syntax, metadata, and !input integrity of all bundled blueprints."""
    blueprints_dir = ROOT / "blueprints" / "automation"
    if not blueprints_dir.is_dir():
        return 0
    blueprint_files = sorted(blueprints_dir.glob("*.yaml"))
    for bp_file in blueprint_files:
        data = yaml.load(bp_file.read_text(encoding="utf-8"), Loader=_BlueprintYamlLoader)
        if not isinstance(data, dict) or not isinstance(data.get("blueprint"), dict):
            raise SystemExit(f"ERROR: Invalid blueprint structure in {bp_file.name}.")
        bp_meta = data["blueprint"]
        for required in ("name", "author", "description", "domain", "source_url"):
            if not bp_meta.get(required):
                raise SystemExit(f"ERROR: Blueprint {bp_file.name} is missing '{required}'.")
        expected_url = f"{EXPECTED_SOURCE_PREFIX}blueprints/automation/{bp_file.name}"
        if bp_meta["source_url"] != expected_url:
            raise SystemExit(
                f"ERROR: Blueprint {bp_file.name} source_url mismatch:\n"
                f"  got:      {bp_meta['source_url']}\n"
                f"  expected: {expected_url}"
            )
        declared_inputs = _collect_declared_inputs(bp_meta.get("input", {}))
        used_inputs = _collect_used_inputs(data)
        missing_inputs = used_inputs - declared_inputs
        if missing_inputs:
            raise SystemExit(
                f"ERROR: Blueprint {bp_file.name} references undeclared !input keys: "
                f"{sorted(missing_inputs)}"
            )
    return len(blueprint_files)


def main() -> int:
    domain_dir = find_domain_dir()
    domain = domain_dir.name

    # 1. Python syntax and strict future annotations
    py_files = sorted(domain_dir.glob("*.py"))
    if not py_files:
        raise SystemExit(f"ERROR: No Python files found in {domain_dir}.")
    for py_file in py_files:
        py_compile.compile(str(py_file), doraise=True)
        content = py_file.read_text(encoding="utf-8")
        if "from __future__ import annotations" not in content:
            raise SystemExit(f"ERROR: Missing 'from __future__ import annotations' in {py_file.name}.")

    # 2. manifest.json, hacs.json, and services.yaml
    manifest_path = domain_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("domain") != domain:
        raise SystemExit(f"ERROR: manifest.json domain '{manifest.get('domain')}' != '{domain}'.")
    version = str(manifest.get("version", "")).strip()
    if not SEMVER_RE.match(version):
        raise SystemExit(f"ERROR: Invalid SemVer version in manifest.json: '{version}'.")
    if manifest.get("quality_scale") != "platinum":
        raise SystemExit("ERROR: manifest.json must declare quality_scale 'platinum'.")
    for required_key in ("codeowners", "documentation", "issue_tracker"):
        if not manifest.get(required_key):
            raise SystemExit(f"ERROR: manifest.json is missing '{required_key}'.")

    hacs_path = ROOT / "hacs.json"
    hacs = json.loads(hacs_path.read_text(encoding="utf-8"))
    if not hacs.get("name"):
        raise SystemExit("ERROR: hacs.json must define 'name'.")

    services_path = domain_dir / "services.yaml"
    if services_path.is_file():
        services_data = yaml.safe_load(services_path.read_text(encoding="utf-8"))
        if not isinstance(services_data, dict) or not services_data:
            raise SystemExit("ERROR: services.yaml must define a non-empty mapping.")

    # 3. Translations parity (strings.json == en.json == da.json)
    strings = json.loads((domain_dir / "strings.json").read_text(encoding="utf-8"))
    en = json.loads((domain_dir / "translations" / "en.json").read_text(encoding="utf-8"))
    da = json.loads((domain_dir / "translations" / "da.json").read_text(encoding="utf-8"))
    s_keys = collect_keys(strings)
    en_keys = collect_keys(en)
    da_keys = collect_keys(da)
    if s_keys != en_keys:
        raise SystemExit(f"ERROR: strings.json and en.json keys differ: {sorted(s_keys ^ en_keys)}")
    if s_keys != da_keys:
        raise SystemExit(f"ERROR: strings.json and da.json keys differ: {sorted(s_keys ^ da_keys)}")

    def _check_quoted_placeholders(label: str, node: object, path: str = "") -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                next_path = f"{path}.{key}" if path else str(key)
                _check_quoted_placeholders(label, value, next_path)
        elif isinstance(node, str) and QUOTED_PLACEHOLDER_RE.search(node):
            raise SystemExit(
                f"ERROR: {label} contains quoted placeholder at '{path}': {node}"
            )

    for translation_label, translation_obj in (
        ("strings.json", strings),
        ("translations/en.json", en),
        ("translations/da.json", da),
    ):
        _check_quoted_placeholders(translation_label, translation_obj)

    icons_path = domain_dir / "icons.json"
    if icons_path.exists():
        json.loads(icons_path.read_text(encoding="utf-8"))

    # 4. Quality scale and local brand PNG assets
    if not (domain_dir / "quality_scale.yaml").is_file():
        raise SystemExit("ERROR: Missing quality_scale.yaml.")

    for filename, expected_dim in (("icon.png", 256), ("icon@2x.png", 512)):
        icon_path = domain_dir / "brand" / filename
        if not icon_path.is_file():
            raise SystemExit(f"ERROR: Missing brand/{filename}.")
        raw = icon_path.read_bytes()
        if raw[:8] != b"\x89PNG\r\n\x1a\n":
            raise SystemExit(f"ERROR: brand/{filename} is not a valid PNG file.")
        width, height, _, color_type = struct.unpack(">IIBB", raw[16:26])
        if (width, height, color_type) != (expected_dim, expected_dim, 6):
            raise SystemExit(
                f"ERROR: brand/{filename} must be {expected_dim}x{expected_dim} RGBA PNG "
                f"(got {width}x{height}, color_type={color_type})."
            )

    # 5. Blueprints validation
    blueprint_count = validate_blueprints()

    # 6. Documentation and LICENSE compliance
    validate_documentation(domain_dir, manifest)

    # 7. Zero emojis across repository text files
    for text_file in ROOT.rglob("*"):
        if ".git" in text_file.parts or not text_file.is_file():
            continue
        if text_file.suffix in {".py", ".json", ".yaml", ".yml", ".md"}:
            text = text_file.read_text(encoding="utf-8")
            if EMOJI_RE.search(text):
                raise SystemExit(f"ERROR: Emoji detected in {text_file.relative_to(ROOT)}.")

    print(
        f"Validation passed for {domain} v{version} "
        f"({len(py_files)} Python files, {len(s_keys)} translation keys, "
        f"{blueprint_count} blueprints, brand PNGs verified)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
