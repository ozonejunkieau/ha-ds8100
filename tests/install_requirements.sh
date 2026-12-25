#!/bin/sh
# Install what the tests need into the active Python environment.
set -e
python -m pip install pytest-homeassistant-custom-component
# Home Assistant doesn't install the requirements of its own integrations.
python - <<'PY' > /tmp/ha-requirements.txt
import json, pathlib, homeassistant
root = pathlib.Path(homeassistant.__file__).parent / "components"
for name in ("bluetooth", "bluetooth_adapters", "http", "tag", "usb"):
    manifest = json.loads((root / name / "manifest.json").read_text())
    print(*manifest.get("requirements", []), sep="\n")
PY
python -m pip install -r /tmp/ha-requirements.txt
