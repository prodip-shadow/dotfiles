#!/usr/bin/env python3
"""Waybar notification indicator for Noctalia using D-Bus Notify monitoring."""

import json
import os
import signal
import subprocess
import sys
import threading
import time

PID_FILE = "/tmp/waybar-notif-indicator.pid"

state_lock = threading.Lock()
unread = False
dnd = False


def check_dnd():
    try:
        res = subprocess.run(
            ["noctalia", "msg", "notification-dnd-status"],
            capture_output=True,
            text=True,
            timeout=2,
        )
        return res.stdout.strip().lower() in ("true", "on", "enabled", "1")
    except Exception:
        return False


def emit():
    with state_lock:
        is_dnd = dnd
        has_unread = unread

    if is_dnd:
        payload = {"text": "󰂛", "class": "dnd", "tooltip": "Notifications: Do Not Disturb"}
    elif has_unread:
        payload = {"text": "󱅫", "class": "notification", "tooltip": "Unread notifications"}
    else:
        payload = {"text": "󰂚", "class": "none", "tooltip": "Notifications"}

    sys.stdout.write(json.dumps(payload) + "\n")
    sys.stdout.flush()


def on_sigusr1(_signum, _frame):
    global unread
    with state_lock:
        unread = False
    emit()


def on_sigusr2(_signum, _frame):
    global dnd
    new_dnd = check_dnd()
    with state_lock:
        dnd = new_dnd
    emit()


def monitor_dbus():
    global unread
    while True:
        try:
            proc = subprocess.Popen(
                [
                    "stdbuf",
                    "-oL",
                    "dbus-monitor",
                    "--session",
                    "interface='org.freedesktop.Notifications',member='Notify'",
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                bufsize=1,
            )
            for line in proc.stdout:
                if "member=Notify" in line:
                    with state_lock:
                        unread = True
                    emit()
            proc.wait()
        except Exception:
            pass
        time.sleep(2)


def main():
    global dnd
    with open(PID_FILE, "w", encoding="utf-8") as f:
        f.write(str(os.getpid()))

    signal.signal(signal.SIGUSR1, on_sigusr1)
    signal.signal(signal.SIGUSR2, on_sigusr2)

    dnd = check_dnd()
    emit()

    t = threading.Thread(target=monitor_dbus, daemon=True)
    t.start()

    while True:
        signal.pause()


if __name__ == "__main__":
    main()
