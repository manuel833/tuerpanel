#!/bin/sh
# Prüft die Firmware, kompiliert sie mit ESPHome und legt sie je Board und Displaygröße ab:
#   firmware/<Board>/<Displaygröße>/Tuerpanel-<Board>-<Displaygröße>-<Version>-<Neuinstallation|Update>.bin
# Die Update-Abbilder der WLAN-Modelle landen zusätzlich in der Integration, die sie per WLAN verteilt.
# Aufruf: sh tools/build.sh [Modell ...] [Display ...]
#   Modelle: h2 esp32 esp32s3 esp32c6    Displays: 4.0 2.8    Ohne Angabe werden alle gebaut.
# ESPHOME kann auf einen eigenen esphome-Befehl zeigen.
set -e
cd "$(dirname "$0")/.."
VERSION=$(sed -n 's/.*version: "\(.*\)".*/\1/p' firmware/esphome/tuerpanel.yaml)
DATA=${ESPHOME_DATA_DIR:-firmware/esphome/.esphome}
BUNDLE=custom_components/tuerpanel/firmware
MODELS=""; DISPLAYS=""
for ARG in "$@"; do
  case $ARG in
    h2|esp32|esp32s3|esp32c6) MODELS="$MODELS $ARG" ;;
    4.0|2.8) DISPLAYS="$DISPLAYS $ARG" ;;
    *) echo "Unbekannt: $ARG (Modelle: h2 esp32 esp32s3 esp32c6, Displays: 4.0 2.8)" >&2; exit 1 ;;
  esac
done
MODELS=${MODELS:-h2 esp32 esp32s3 esp32c6}
DISPLAYS=${DISPLAYS:-4.0 2.8}

for f in firmware/esphome/tuerpanel-*.yaml; do
  grep -q "version: \"$VERSION\"" "$f" || { echo "$f hat nicht die Version $VERSION" >&2; exit 1; }
done

python3 tools/catalog.py
python3 tests/test_model.py
python3 tests/test_firmware.py

mkdir -p "$BUNDLE"
for MODEL in $MODELS; do
  case $MODEL in
    h2) CONF=tuerpanel; BOARD=ESP32-H2 ;;
    esp32) CONF=tuerpanel-esp32; BOARD=ESP32 ;;
    esp32s3) CONF=tuerpanel-esp32s3; BOARD=ESP32-S3 ;;
    esp32c6) CONF=tuerpanel-esp32c6; BOARD=ESP32-C6 ;;
  esac
  for DISPLAY_SIZE in $DISPLAYS; do
    case $DISPLAY_SIZE in
      4.0) DRIVER=ST7796; RATE=16MHz; FLAG=-DPANEL_LARGE; ID="" ;;
      2.8) DRIVER=ILI9341; RATE=8MHz; FLAG=-DPANEL_SMALL; ID=d28 ;;
    esac
    DIR="firmware/$BOARD/$DISPLAY_SIZE-Zoll"
    NAME="Tuerpanel-$BOARD-$DISPLAY_SIZE-Zoll-$VERSION"
    ${ESPHOME:-esphome} -s display_driver "$DRIVER" -s display_rate "$RATE" -s display_flag "$FLAG" \
      -s display_id "$(echo $DISPLAY_SIZE | tr -d .)" compile "firmware/esphome/$CONF.yaml"

    BIN=$(find "$DATA/build/$CONF" -name firmware.factory.bin | head -n 1)
    [ -n "$BIN" ] || { echo "firmware.factory.bin nicht gefunden" >&2; exit 1; }
    OTA="$(dirname "$BIN")/firmware.ota.bin"
    [ -f "$OTA" ] || { echo "firmware.ota.bin nicht gefunden" >&2; exit 1; }
    if [ "$MODEL" != h2 ]; then
      grep -aq "TUERPANEL-FW:$MODEL$ID:$VERSION;" "$OTA" || { echo "Kennung fehlt in $NAME" >&2; exit 1; }
      cp "$OTA" "$BUNDLE/$MODEL$ID.bin"
    fi
    mkdir -p "$DIR"
    rm -f "$DIR"/*.bin
    cp "$BIN" "$DIR/$NAME-Neuinstallation.bin"
    cp "$OTA" "$DIR/$NAME-Update.bin"
    echo "Fertig: $DIR"
  done
done
rm -f firmware/Tuerpanel-*.factory.bin firmware/Tuerpanel-*.update.bin
python3 tools/bundle.py
(cd firmware && (sha256sum ESP32*/*/*.bin 2>/dev/null || shasum -a 256 ESP32*/*/*.bin) > SHA256.txt)
