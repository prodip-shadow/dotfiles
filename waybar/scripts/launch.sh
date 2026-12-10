#!/usr/bin/env bash

pkill -9 waybar 2>/dev/null || true
pkill -f "waybar/scripts/app-launcher.py" 2>/dev/null || true
pkill -f "waybar/scripts/keybinds-menu.py" 2>/dev/null || true

waybar &
~/.config/waybar/scripts/app-launcher.py --daemon &
~/.config/waybar/scripts/keybinds-menu.py --daemon &
