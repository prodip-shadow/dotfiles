#!/usr/bin/env python3
"""macOS-style horizontal GTK4 app switcher for a single Hyprland workspace (daemonized for instant response)."""

import ctypes
import json
import os
import socket
import subprocess
import sys
import threading

ctypes.CDLL("libgtk4-layer-shell.so", mode=ctypes.RTLD_GLOBAL)

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Gio", "2.0")
gi.require_version("Pango", "1.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Gtk4LayerShell, Pango

SOCK_PATH = "/tmp/ws_switcher.sock"
COLORS_CSS = os.path.expanduser("~/.config/waybar/colors.css")

CSS_TEMPLATE = """
__COLOR_IMPORT__

window, .switcher-root {
    background-color: transparent;
}

.switcher-shell {
    background-color: alpha(@background, 0.92);
    border: 1.5px solid alpha(@primary, 0.55);
    border-radius: 22px;
    padding: 18px 20px;
    box-shadow: 0 18px 48px rgba(0, 0, 0, 0.55);
    color: @on_surface;
    font-family: "Inter", "SF Pro Display", "Noto Sans", sans-serif;
}

.app-card {
    background-color: transparent;
    border: 2px solid transparent;
    border-radius: 16px;
    padding: 12px 10px;
    min-width: 112px;
}

.app-card:hover {
    background-color: alpha(@surface_variant, 0.45);
}

.app-card-selected {
    background-color: alpha(@primary, 0.22);
    border: 2px solid @primary;
    border-radius: 16px;
    padding: 12px 10px;
    min-width: 112px;
}

.app-label {
    color: @on_surface;
    font-size: 12.5px;
    font-weight: 500;
    margin-top: 8px;
}

.app-card-selected .app-label {
    color: @primary;
    font-weight: 700;
}
"""


def hypr_json(*args):
    res = subprocess.run(["hyprctl", "-j", *args], capture_output=True, text=True)
    if res.returncode != 0 or not res.stdout:
        return None
    try:
        return json.loads(res.stdout)
    except json.JSONDecodeError:
        return None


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
    clients = hypr_json("clients") or []
    h_name = f"special:hidden_{ws_id}"
    matched = [
        c for c in clients
        if c.get("workspace", {}).get("id") == ws_id
        or c.get("workspace", {}).get("name") == h_name
    ]
    matched.sort(key=lambda c: c.get("focusHistoryID", 9999))
    return matched


def build_desktop_lookup():
    """Build lookup maps from Gio.DesktopAppInfo once at startup."""
    by_id = {}
    by_wm = {}
    for info in Gio.AppInfo.get_all():
        if not isinstance(info, Gio.DesktopAppInfo):
            continue
        app_id = (info.get_id() or "").removesuffix(".desktop").lower()
        name = info.get_display_name() or info.get_name() or ""
        icon = info.get_icon()
        entry = (name, icon)
        if app_id:
            by_id[app_id] = entry
        wm = (info.get_startup_wm_class() or "").strip().lower()
        if wm:
            by_wm[wm] = entry
    return by_id, by_wm


def resolve_app_info(client, by_id, by_wm):
    """Return (display_name, Gio.Icon) for a Hyprland client."""
    for raw in (client.get("class", ""), client.get("initialClass", "")):
        key = raw.strip().lower()
        if not key:
            continue
        if key in by_wm:
            name, icon = by_wm[key]
            return (name or raw, icon)
        if key in by_id:
            name, icon = by_id[key]
            return (name or raw, icon)
        short = key.split(".")[-1]
        if short in by_wm:
            name, icon = by_wm[short]
            return (name or raw, icon)
        if short in by_id:
            name, icon = by_id[short]
            return (name or raw, icon)

    raw = client.get("class") or client.get("initialClass") or "App"
    fallback_name = raw.split(".")[-1].replace("-", " ").strip()
    if fallback_name.islower():
        fallback_name = fallback_name.capitalize()
    return (fallback_name, Gio.ThemedIcon.new(raw.lower()))


def activate_client(client, ws_id):
    """Un-hide (if needed) and focus the selected client on ws_id."""
    addr = client.get("address")
    if not addr:
        return
    win_ref = json.dumps(f"address:{addr}")
    h_name = f"special:hidden_{ws_id}"
    if client.get("workspace", {}).get("name") == h_name:
        lua = (
            f"hl.dispatch(hl.dsp.window.move({{ workspace = {ws_id}, silent = true, follow = false, window = {win_ref} }})); "
            f"hl.dispatch(hl.dsp.focus({{ window = {win_ref} }}))"
        )
    else:
        lua = f"hl.dispatch(hl.dsp.focus({{ window = {win_ref} }}))"
    subprocess.run(["hyprctl", "eval", lua], capture_output=True, text=True)


class SwitcherDaemon(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="dev.ashborn.ws_switcher", flags=Gio.ApplicationFlags.NON_UNIQUE)
        self.ws_id = None
        self.clients = []
        self.selected = 0
        self.cards = []
        self.win = None
        self.shell = None
        self.by_id = {}
        self.by_wm = {}

    def do_activate(self):
        # Keep app alive when window is hidden
        self.hold()
        self.by_id, self.by_wm = build_desktop_lookup()

        color_import = f'@import url("file://{COLORS_CSS}");' if os.path.exists(COLORS_CSS) else ""
        css = CSS_TEMPLATE.replace("__COLOR_IMPORT__", color_import)
        provider = Gtk.CssProvider()
        provider.load_from_data(css.encode("utf-8"))
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(),
            provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )

        self.win = Gtk.ApplicationWindow(application=self)
        self.win.add_css_class("switcher-root")
        self.win.set_decorated(False)
        self.win.set_resizable(False)

        Gtk4LayerShell.init_for_window(self.win)
        Gtk4LayerShell.set_layer(self.win, Gtk4LayerShell.Layer.OVERLAY)
        Gtk4LayerShell.set_keyboard_mode(self.win, Gtk4LayerShell.KeyboardMode.EXCLUSIVE)
        Gtk4LayerShell.set_namespace(self.win, "ws-switcher")

        self.shell = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.shell.add_css_class("switcher-shell")
        self.win.set_child(self.shell)

        key_ctrl = Gtk.EventControllerKey()
        key_ctrl.connect("key-pressed", self._on_key_pressed)
        self.win.add_controller(key_ctrl)

        self._start_socket_server()

    def _start_socket_server(self):
        if os.path.exists(SOCK_PATH):
            try:
                os.remove(SOCK_PATH)
            except OSError:
                pass
        srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        srv.bind(SOCK_PATH)
        srv.listen(8)

        def accept_loop():
            while True:
                try:
                    conn, _ = srv.accept()
                    data = conn.recv(64).decode("utf-8", errors="ignore").strip()
                    conn.close()
                    GLib.idle_add(self._handle_command, data)
                except Exception:
                    break

        t = threading.Thread(target=accept_loop, daemon=True)
        t.start()

    def _handle_command(self, cmd):
        delta = -1 if cmd == "prev" else 1
        if self.win.is_visible() and self.clients:
            self.step(delta)
            return GLib.SOURCE_REMOVE

        ws_id = get_active_workspace_id()
        if ws_id is None:
            return GLib.SOURCE_REMOVE
        clients = get_ws_clients(ws_id)
        if not clients:
            return GLib.SOURCE_REMOVE

        self.ws_id = ws_id
        self.clients = clients
        active = hypr_json("activewindow") or {}
        active_addr = active.get("address")
        if len(clients) > 1 and clients[0].get("address") == active_addr:
            self.selected = (len(clients) - 1) if delta < 0 else 1
        else:
            self.selected = 0

        self._rebuild_cards()
        self.win.present()
        return GLib.SOURCE_REMOVE

    def _rebuild_cards(self):
        while child := self.shell.get_first_child():
            self.shell.remove(child)
        self.cards.clear()

        for idx, client in enumerate(self.clients):
            name, gicon = resolve_app_info(client, self.by_id, self.by_wm)

            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            card.set_valign(Gtk.Align.START)
            card.add_css_class("app-card")

            if gicon is not None:
                img = Gtk.Image.new_from_gicon(gicon)
            else:
                img = Gtk.Image.new_from_icon_name("application-x-executable")
            img.set_pixel_size(56)
            img.set_halign(Gtk.Align.CENTER)

            label = Gtk.Label(label=name)
            label.add_css_class("app-label")
            label.set_halign(Gtk.Align.CENTER)
            label.set_justify(Gtk.Justification.CENTER)
            label.set_wrap(True)
            label.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
            label.set_max_width_chars(14)
            label.set_lines(2)
            label.set_ellipsize(Pango.EllipsizeMode.END)

            card.append(img)
            card.append(label)

            click = Gtk.GestureClick()
            click.connect("released", lambda _g, _n, _x, _y, i=idx: self.confirm(i))
            card.add_controller(click)

            self.cards.append(card)
            self.shell.append(card)

        self._update_selection()

    def _update_selection(self):
        for idx, card in enumerate(self.cards):
            if idx == self.selected:
                card.remove_css_class("app-card")
                card.add_css_class("app-card-selected")
            else:
                card.remove_css_class("app-card-selected")
                card.add_css_class("app-card")

    def step(self, delta):
        if not self.clients:
            return
        self.selected = (self.selected + delta) % len(self.clients)
        self._update_selection()

    def _on_key_pressed(self, _ctrl, keyval, _keycode, _state):
        if keyval in (Gdk.KEY_Right, Gdk.KEY_Tab):
            self.step(1)
            return True
        if keyval in (Gdk.KEY_Left, Gdk.KEY_ISO_Left_Tab):
            self.step(-1)
            return True
        if keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_space):
            self.confirm(self.selected)
            return True
        if keyval == Gdk.KEY_Escape:
            self.win.hide()
            return True
        return False

    def confirm(self, idx):
        if 0 <= idx < len(self.clients):
            target = self.clients[idx]
            ws_id = self.ws_id
            self.win.hide()
            activate_client(target, ws_id)
        else:
            self.win.hide()


def main():
    app = SwitcherDaemon()
    app.run(None)


if __name__ == "__main__":
    main()
