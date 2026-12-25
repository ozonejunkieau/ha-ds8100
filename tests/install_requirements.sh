#!/bin/sh
# Install what the tests need into the active Python environment.
# Usage: install_requirements.sh [pytest-homeassistant-custom-component version]
# Each version of that package installs one matching Home Assistant version.
set -e
python -m pip install "pytest-homeassistant-custom-component${1:+==$1}"
# Home Assistant doesn't install the requirements of its own integrations.
requirements=$(mktemp)
python - <<'PY' > "$requirements"
import json, pathlib, homeassistant
root = pathlib.Path(homeassistant.__file__).parent / "components"
for name in ("bluetooth", "bluetooth_adapters", "http", "tag", "usb"):
    manifest = json.loads((root / name / "manifest.json").read_text())
    print(*manifest.get("requirements", []), sep="\n")
PY
python -m pip install -r "$requirements"
