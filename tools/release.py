"""Stellt Browser-Installer und Release-Dateien zusammen: python3 tools/release.py [Zielordner]

Zielordner (Standard dist) enthält danach site/ für einen Webserver und assets/ für das Release.
"""

import hashlib
import json
import os
import re
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMPONENT = ROOT / "custom_components/tuerpanel"
# Chipfamilie (zugleich Ordnername) und Modell des mitgelieferten Updates
MODELS = [("ESP32-H2", ""), ("ESP32", "esp32"), ("ESP32-S3", "esp32s3"), ("ESP32-C6", "esp32c6")]
# Displaygröße, Zusatz der Update-Kennung, Manifest im Installer
DISPLAYS = [("4.0", "", "manifest.json"), ("2.8", "d28", "manifest-2.8.json")]


def version():
    yaml = (ROOT / "firmware/esphome/tuerpanel.yaml").read_text(encoding="utf-8")
    found = re.search(r'version: "([^"]+)"', yaml)
    manifest = json.loads((COMPONENT / "manifest.json").read_text(encoding="utf-8"))["version"]
    if not found or found.group(1) != manifest:
        sys.exit(f"Versionen unterscheiden sich: tuerpanel.yaml {found and found.group(1)}, manifest.json {manifest}")
    for other in sorted((ROOT / "firmware/esphome").glob("tuerpanel-*.yaml")):
        if f'version: "{manifest}"' not in other.read_text(encoding="utf-8"):
            sys.exit(f"{other.name} hat nicht die Version {manifest}")
    return manifest


def pack(target, folder, prefix=""):
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(folder.rglob("*")):
            rel = path.relative_to(folder)
            if path.is_file() and "__pycache__" not in rel.parts and not path.name.startswith("."):
                z.write(path, prefix + rel.as_posix())


def main():
    v = version()
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "dist").resolve()
    images, remote = [], {}
    for size, suffix, manifest_name in DISPLAYS:
        for chip, model in MODELS:
            folder = ROOT / f"firmware/{chip}/{size}-Zoll"
            name = f"Tuerpanel-{chip}-{size}-Zoll-{v}"
            factory, update = folder / f"{name}-Neuinstallation.bin", folder / f"{name}-Update.bin"
            for f in (factory, update):
                if not f.is_file():
                    sys.exit(f"{f.name} fehlt. Zuerst sh tools/build.sh ausführen.")
            bundled = COMPONENT / f"firmware/{model}{suffix}.bin"
            if model and (not bundled.is_file() or bundled.read_bytes() != update.read_bytes()):
                sys.exit(f"firmware/{bundled.name} in der Integration passt nicht zu {update.name}. Zuerst sh tools/build.sh ausführen.")
            if model:
                remote[model + suffix] = {"file": update.name, "size": update.stat().st_size,
                                          "sha256": hashlib.sha256(update.read_bytes()).hexdigest()}
            images.append((factory, update, chip, manifest_name))

    site, assets = out / "site", out / "assets"
    for d in (site, assets):
        shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(ROOT / "installer", site)
    assets.mkdir(parents=True)

    for factory, *_ in images:
        shutil.copy(factory, site)
    repo = os.environ.get("GITHUB_REPOSITORY")
    for size, _, manifest_name in DISPLAYS:
        manifest = {
            "name": f"Türpanel {size}\"",
            "version": v,
            # Ohne Löschen bleiben Schlüssel, PINs und Einstellungen erhalten.
            "new_install_prompt_erase": True,
            # Zeit, in der WLAN-Modelle nach der Installation ihre Zugangsdaten annehmen.
            "new_install_improv_wait_time": 10,
            # Der Installer wählt die Firmware passend zum erkannten Chip.
            "builds": [{"chipFamily": chip, "parts": [{"path": factory.name, "offset": 0}]}
                       for factory, _, chip, m in images if m == manifest_name],
        }
        if repo:
            manifest["project_url"] = f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/{repo}"
        (site / manifest_name).write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    for factory, update, *_ in images:
        shutil.copy(factory, assets)
        shutil.copy(update, assets)
    pack(assets / "tuerpanel.zip", COMPONENT)
    pack(assets / f"Tuerpanel-{v}-installer.zip", site)
    pack(assets / "sd-karte.zip", ROOT / "firmware/sd-karte")
    shutil.copy(ROOT / "firmware/Anschlussplan.pdf", assets)
    # Daraus erfährt die Integration, welche Firmware es gibt und ob sie damit arbeiten kann.
    protocol = int(re.search(r"^VERSION = (\d+)", (COMPONENT / "protocol.py").read_text(encoding="utf-8"), re.M)[1])
    (assets / "updates.json").write_text(json.dumps({"version": v, "protocol": protocol, "images": remote}, indent=1) + "\n",
                                         encoding="utf-8")
    sums = [f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.name}\n" for f in sorted(assets.iterdir())]
    (assets / "SHA256.txt").write_text("".join(sums), encoding="utf-8")
    print(f"Version {v}: {site} und {assets}")


if __name__ == "__main__":
    main()
