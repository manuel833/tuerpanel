#!/bin/sh
# Übersetzt den Renderer der Firmware für die Vorschau in Home Assistant.
# Benötigt zig (pip install ziglang) oder einen anderen Compiler in WASM_CXX.
set -e
cd "$(dirname "$0")/.."
build() {
  ${WASM_CXX:-zig c++} -target wasm32-wasi -mexec-model=reactor -std=c++17 -Os -fno-exceptions \
    -Wl,--strip-all -Wl,--export-dynamic "$@" tools/preview.cpp
}
build -o custom_components/tuerpanel/frontend/preview.wasm
build -DPANEL_SMALL -o custom_components/tuerpanel/frontend/preview-small.wasm
echo "Vorschau gebaut"
