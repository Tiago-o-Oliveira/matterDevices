"""Check physical PDF page targets independently using layout extraction."""
import json
import re
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[1]
pages = subprocess.check_output([
    "pdftotext", "-layout", str(root / "Matter/Matter-1.5-Device-Library-Specification.pdf"), "-"
], text=True).split("\f")
devices = json.loads((root / "src/data/devices.json").read_text())
for device in devices:
    page = device["pdfPage"]
    assert 1 <= page <= len(pages), device["name"]
    assert re.search(rf"^{re.escape(device['section'])}\.\s+{re.escape(device['name'])}\b", pages[page - 1], re.M), device["name"]
print(f"Verified physical PDF page targets for all {len(devices)} catalog devices.")
