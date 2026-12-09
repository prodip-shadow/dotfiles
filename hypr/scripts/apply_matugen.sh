#!/usr/bin/env bash
# Generate full Matugen system theme from the selected wallpaper image.

set -euo pipefail

SELECTED="${1:-}"
[[ -z "$SELECTED" || ! -f "$SELECTED" ]] && exit 0

if command -v matugen >/dev/null 2>&1; then
    SCHEME="scheme-fidelity"
    if command -v magick >/dev/null 2>&1; then
        SAT=$(magick "$SELECTED" -resize 64x64 -colorspace HSL -channel G -separate +channel -format "%[fx:mean*100]" info: 2>/dev/null || echo "50")
        if awk "BEGIN { exit !($SAT < 22) }"; then
            SCHEME="scheme-monochrome"
        fi
    fi
    matugen -c "${HOME}/.config/matugen/config.toml" image "$SELECTED" -t "$SCHEME" -m dark --source-color-index 0 >/dev/null 2>&1 || true
fi

notify-send "Wallpaper & Theme Updated" "$(basename "$SELECTED")" 2>/dev/null || true
