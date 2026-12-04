#!/usr/bin/env python3
"""Waybar custom workspace module that includes per-workspace hidden windows."""

import json
import os
import re
import socket
import subprocess
import sys
import time

ICON_RULES = [
    (re.compile(r".*[Bb]rave.*"), "󰖟"),
    (re.compile(r".*[Ff]irefox.*"), "󰈹"),
    (re.compile(r".*[Cc]hrome.*"), ""),
    (re.compile(r".*[Zz]en.*"), "󰖟"),
    (re.compile(r".*[Gg]hostty.*"), "󰊠"),
    (re.compile(r".*[Kk]itty.*"), "󰄛"),
    (re.compile(r".*[Aa]lacritty.*"), ""),
    (re.compile(r".*[Cc]ode.*"), "󰨞"),
    (re.compile(r".*[Vv][Ss][Cc]odium.*"), "󰨞"),
    (re.compile(r".*[Aa]ntigravity.*"), "󰚩"),
    (re.compile(r"^org\.gnome\.Nautilus$"), "󰉋"),
    (re.compile(r".*[Tt]hunar.*"), "󰉋"),
    (re.compile(r"^org\.kde\.dolphin$"), "󰉋"),
    (re.compile(r".*[Dd]iscord.*"), "󰙯"),
    (re.compile(r".*[Vv]esktop.*"), "󰙯"),
    (re.compile(r"^org\.telegram\.desktop$"), ""),
    (re.compile(r".*[Ss]potify.*"), ""),
    (re.compile(r"^vlc$"), "󰕼"),
    (re.compile(r"^mpv$"), ""),
    (re.compile(r"^com\.obsproject\.Studio$"), "󰑋"),
    (re.compile(r"^ONLYOFFICE.*"), "󰈙"),
]
DEFAULT_ICON = "󰣆"

RELEVANT_EVENTS = (
    "workspace",
    "focusedmon",
    "openwindow",
    "closewindow",
    "movewindow",
    "activewindow",
    "activespecial",
    "urgent",
)


def hypr_json(*args):
    res = subprocess.run(["hyprctl", "-j", *args], capture_output=True, text=True)
    if res.returncode != 0 or not res.stdout:
        return None
    try:
        return json.loads(res.stdout)
    except json.JSONDecodeError:
        return None


def icon_for_class(cls):
    for pattern, icon in ICON_RULES:
        if pattern.match(cls):
            return icon
    return DEFAULT_ICON


def norm_addr(addr):
    return (addr or "").lower().removeprefix("0x")


def render(ws_id, urgent_addrs):
    active_ws = hypr_json("activeworkspace") or {}
    active_id = active_ws.get("id")
    active_name = active_ws.get("name", "")
    is_active = (active_id == ws_id) or (active_name == f"special:hidden_{ws_id}")

    clients = hypr_json("clients") or []
    h_name = f"special:hidden_{ws_id}"
    ws_clients = [
        c for c in clients
        if c.get("workspace", {}).get("id") == ws_id
        or c.get("workspace", {}).get("name") == h_name
    ]

    if is_active:
        for c in ws_clients:
            urgent_addrs.discard(norm_addr(c.get("address")))

    is_urgent = (not is_active) and any(
        norm_addr(c.get("address")) in urgent_addrs for c in ws_clients
    )

    icons = [icon_for_class(c.get("class") or c.get("initialClass") or "") for c in ws_clients]

    if ws_id > 4 and not is_active and not icons and not is_urgent:
        sys.stdout.write(json.dumps({"text": "", "class": "hidden"}) + "\n")
        sys.stdout.flush()
        return

    text = f"{ws_id} {' '.join(icons)}" if icons else str(ws_id)

    if is_urgent:
        css_class = "urgent"
    elif is_active:
        css_class = "active"
    elif icons:
        css_class = "occupied"
    else:
        css_class = "empty"

    sys.stdout.write(json.dumps({"text": text, "class": css_class}) + "\n")
    sys.stdout.flush()


def socket2_path():
    runtime = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    sig = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE", "")
    if not sig:
        instances = hypr_json("instances") or []
        if instances:
            sig = instances[0].get("instance", "")
    return os.path.join(runtime, "hypr", sig, ".socket2.sock")


def main():
    if len(sys.argv) < 2:
        sys.exit(1)
    ws_id = int(sys.argv[1])
    urgent_addrs = set()
    render(ws_id, urgent_addrs)

    while True:
        sock_file = socket2_path()
        if not os.path.exists(sock_file):
            time.sleep(1)
            continue
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
                s.connect(sock_file)
                buf = ""
                while True:
                    chunk = s.recv(4096)
                    if not chunk:
                        break
                    buf += chunk.decode("utf-8", errors="ignore")
                    lines = buf.split("\n")
                    buf = lines.pop()
                    should_render = False
                    for line in lines:
                        if line.startswith("urgent>>"):
                            urgent_addrs.add(norm_addr(line.split(">>", 1)[1]))
                            should_render = True
                        elif line.startswith("closewindow>>"):
                            urgent_addrs.discard(norm_addr(line.split(">>", 1)[1]))
                            should_render = True
                        elif line.startswith("activewindowv2>>"):
                            urgent_addrs.discard(norm_addr(line.split(">>", 1)[1]))
                            should_render = True
                        elif line.startswith(RELEVANT_EVENTS):
                            should_render = True
                    if should_render:
                        render(ws_id, urgent_addrs)
        except Exception:
            time.sleep(0.5)


if __name__ == "__main__":
    main()
