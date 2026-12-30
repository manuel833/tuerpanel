"""Beschreibt die Update-Abbilder, die mit der Integration ausgeliefert werden."""

import hashlib
import json
import re
from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent / "custom_components/tuerpanel/firmware"
MARKER = re.compile(rb"TUERPANEL-FW:([a-z0-9]+):(\d+\.\d+\.\d+);")


def main():
    index = {}
    for path in sorted(FOLDER.glob("*.bin")):
        data = path.read_bytes()
        found = MARKER.search(data)
        if not found or found[1].decode() != path.stem:
            raise SystemExit(f"{path.name} enthält keine passende Kennung")
        index[path.stem] = {"version": found[2].decode(), "file": path.name, "size": len(data),
                            "sha256": hashlib.sha256(data).hexdigest()}
    (FOLDER / "index.json").write_text(json.dumps(index, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
