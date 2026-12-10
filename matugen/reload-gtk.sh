#!/usr/bin/env bash

command -v gsettings >/dev/null 2>&1 || exit 0

current=$(gsettings get org.gnome.desktop.interface color-scheme 2>/dev/null || true)
[[ -n "$current" ]] || exit 0

if [[ "$current" == "'prefer-dark'" ]]; then
    gsettings set org.gnome.desktop.interface color-scheme prefer-light 2>/dev/null || true
    gsettings set org.gnome.desktop.interface color-scheme prefer-dark 2>/dev/null || true
else
    gsettings set org.gnome.desktop.interface color-scheme prefer-dark 2>/dev/null || true
    gsettings set org.gnome.desktop.interface color-scheme prefer-light 2>/dev/null || true
fi
