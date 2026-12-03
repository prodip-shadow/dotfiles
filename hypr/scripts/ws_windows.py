#!/usr/bin/env python3
"""Per-workspace window hiding, macOS-style horizontal switcher, and MRU toggle for Hyprland."""

import json
import os
import socket
import subprocess
import sys
import time

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
SWITCHER_UI = os.path.join(SCRIPT_DIR, "ws_switcher_ui.py")
SOCK_PATH = "/tmp/ws_switcher.sock"


def run_hyprctl(*args):
    """Run hyprctl and return stdout, or None on failure."""
    res = subprocess.run(["hyprctl", *args], capture_output=True, text=True)
    if res.returncode != 0:
        return None
    return res.stdout


def hypr_json(*args):
    """Run hyprctl with -j and parse JSON output."""
    out = run_hyprctl("-j", *args)
    if not out:
        return None
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        return None


def hidden_ws_name(ws_id):
    return f"special:hidden_{ws_id}"


def get_active_workspace_id():
    ws = hypr_json("activeworkspace")
    if not ws:
        return None
    ws_id = ws.get("id")
    ws_name = ws.get("name", "")
    if isinstance(ws_id, int) and ws_id > 0:
        return ws_id
    if ws_name.startswith("special:hidden_"):
        try:
            return int(ws_name.removeprefix("special:hidden_"))
        except ValueError:
            return None
    return None


def get_ws_clients(ws_id):
    """Return visible + hidden clients belonging to ws_id, sorted by MRU."""
    clients = hypr_json("clients") or []
    h_name = hidden_ws_name(ws_id)
    matched = []
    for c in clients:
        c_ws = c.get("workspace", {})
        c_ws_id = c_ws.get("id")
        c_ws_name = c_ws.get("name", "")
        if c_ws_id == ws_id or c_ws_name == h_name:
            matched.append(c)
    matched.sort(key=lambda c: c.get("focusHistoryID", 9999))
    return matched


def eval_lua(lua_code):
    """Execute Lua code via hyprctl eval (hyprlua) and log any errors."""
    res = subprocess.run(["hyprctl", "eval", lua_code], capture_output=True, text=True)
    if res.returncode != 0:
        with open("/tmp/ws_windows.log", "a", encoding="utf-8") as log:
            log.write(f"eval error ({lua_code}): rc={res.returncode} out={res.stdout!r} err={res.stderr!r}\n")
    return res.returncode == 0


def activate_client(client, ws_id):
    """Un-hide (if needed) and focus a client on ws_id."""
    addr = client.get("address")
    if not addr:
        return
    win_ref = json.dumps(f"address:{addr}")
    c_ws_name = client.get("workspace", {}).get("name", "")
    if c_ws_name == hidden_ws_name(ws_id):
        eval_lua(
            f"hl.dispatch(hl.dsp.window.move({{ workspace = {ws_id}, silent = true, follow = false, window = {win_ref} }})); "
            f"hl.dispatch(hl.dsp.focus({{ window = {win_ref} }}))"
        )
    else:
        eval_lua(f"hl.dispatch(hl.dsp.focus({{ window = {win_ref} }}))")


def cmd_hide():
    """Hide the currently focused window into its workspace's special hidden workspace."""
    ws_id = get_active_workspace_id()
    if ws_id is None:
        return
    active = hypr_json("activewindow")
    if not active or not active.get("address"):
        return
    # Only hide windows currently on this workspace (avoid double-hiding)
    if active.get("workspace", {}).get("id") != ws_id:
        return
    h_name = hidden_ws_name(ws_id)
    target_ws = json.dumps(h_name)
    eval_lua(f"hl.dispatch(hl.dsp.window.move({{ workspace = {target_ws}, silent = true, follow = false }}))")
    # Ensure the special workspace overlay is not left open on the monitor
    monitors = hypr_json("monitors") or []
    for m in monitors:
        if m.get("focused") and m.get("specialWorkspace", {}).get("name") == h_name:
            short_name = json.dumps(f"hidden_{ws_id}")
            eval_lua(f"hl.dispatch(hl.dsp.workspace.toggle_special({short_name}))")
            break


def cmd_toggle():
    """Toggle between the 2 most recently used windows on the current workspace (including hidden)."""
    ws_id = get_active_workspace_id()
    if ws_id is None:
        return
    clients = get_ws_clients(ws_id)
    if not clients:
        return

    active = hypr_json("activewindow") or {}
    active_addr = active.get("address")

    if active_addr and clients[0].get("address") == active_addr:
        if len(clients) < 2:
            return
        target = clients[1]
    else:
        target = clients[0]

    activate_client(target, ws_id)


def send_switcher_cmd(cmd):
    """Send a command to the running switcher daemon; returns True if delivered."""
    if not os.path.exists(SOCK_PATH):
        return False
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(0.5)
            s.connect(SOCK_PATH)
            s.sendall(cmd.encode("utf-8"))
        return True
    except OSError:
        return False


def cmd_switcher(cmd="next"):
    """Show the macOS-style horizontal switcher via daemon, or spawn daemon on first use."""
    if send_switcher_cmd(cmd):
        return

    subprocess.Popen(
        [sys.executable, SWITCHER_UI, "--daemon"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    for _ in range(50):
        time.sleep(0.03)
        if send_switcher_cmd(cmd):
            return


def main():
    if len(sys.argv) < 2:
        sys.exit(1)
    action = sys.argv[1]
    if action == "hide":
        cmd_hide()
    elif action == "toggle":
        cmd_toggle()
    elif action == "switcher":
        cmd_switcher("next")
    elif action == "switcher-prev":
        cmd_switcher("prev")
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()
