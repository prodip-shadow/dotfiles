#!/usr/bin/env python3
"""macOS-style animated bottom-right draggable screenshot preview for Hyprland + Noctalia."""

import ctypes
import os
import signal
import subprocess
import sys
import time
import urllib.parse

ctypes.CDLL("libgtk4-layer-shell.so", mode=ctypes.RTLD_GLOBAL)

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Gio", "2.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, Gtk4LayerShell

COLORS_CSS = os.path.expanduser("~/.config/waybar/colors.css")
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp")
AUTO_HIDE_SECONDS = 6
ENTER_DURATION = 0.34
EXIT_DURATION = 0.24
FRAME_MS = 16  # ~60fps

CSS_TEMPLATE = """
__COLOR_IMPORT__

window, .preview-root {
    background-color: transparent;
}

.preview-stage {
    padding: 18px;
}

.preview-card {
    background-color: alpha(@background, 0.90);
    border: 1.5px solid alpha(@primary, 0.50);
    border-radius: 15px;
    padding: 6px;
    box-shadow: 0 16px 40px rgba(0, 0, 0, 0.58), inset 0 1px 0 rgba(255, 255, 255, 0.12);
    transition: border-color 180ms ease, box-shadow 180ms ease;
}

.preview-stage:hover .preview-card {
    border-color: alpha(@primary, 0.85);
    box-shadow: 0 20px 46px rgba(0, 0, 0, 0.68), inset 0 1px 0 rgba(255, 255, 255, 0.18);
}

.preview-image {
    border-radius: 10px;
}

button.close-btn {
    all: unset;
    background-color: alpha(@surface, 0.94);
    color: @on_surface;
    border: 1px solid alpha(@on_surface, 0.28);
    border-radius: 999px;
    min-width: 24px;
    min-height: 24px;
    font-size: 12px;
    font-weight: 700;
    margin-top: -6px;
    margin-left: -6px;
    box-shadow: 0 3px 10px rgba(0, 0, 0, 0.45);
    opacity: 0;
    transition: opacity 150ms ease, background-color 150ms ease, color 150ms ease, transform 150ms ease;
}

.preview-stage:hover button.close-btn {
    opacity: 1;
}

button.close-btn:hover {
    background-color: @error;
    color: @on_error;
    border-color: @error;
    transform: scale(1.1);
}
"""


def ease_out_back(t: float) -> float:
    """Smooth macOS-like spring pop-in curve with subtle overshoot."""
    c1 = 1.35
    c3 = c1 + 1.0
    u = t - 1.0
    return 1.0 + c3 * (u ** 3) + c1 * (u ** 2)


def ease_out_cubic(t: float) -> float:
    u = 1.0 - t
    return 1.0 - (u ** 3)


def ease_in_cubic(t: float) -> float:
    return t ** 3


class ScreenshotPreviewDaemon(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="dev.ashborn.screenshot_preview", flags=Gio.ApplicationFlags.NON_UNIQUE)
        self.win = None
        self.stage = None
        self.overlay = None
        self.card = None
        self.picture = None
        self.anim_provider = None
        self.current_path = None
        self.current_texture = None
        self.hide_timer_id = None
        self.anim_timer_id = None
        self.pending_show_timers = {}
        self.monitors = []
        self.hovering = False
        self.dragging = False
        self.exiting = False

    def do_activate(self):
        self.hold()

        color_import = f'@import url("file://{COLORS_CSS}");' if os.path.exists(COLORS_CSS) else ""
        css = CSS_TEMPLATE.replace("__COLOR_IMPORT__", color_import)
        provider = Gtk.CssProvider()
        provider.load_from_data(css.encode("utf-8"))
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(),
            provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )

        self.anim_provider = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(),
            self.anim_provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1,
        )

        self.win = Gtk.ApplicationWindow(application=self)
        self.win.add_css_class("preview-root")
        self.win.set_decorated(False)
        self.win.set_resizable(False)

        Gtk4LayerShell.init_for_window(self.win)
        Gtk4LayerShell.set_layer(self.win, Gtk4LayerShell.Layer.OVERLAY)
        Gtk4LayerShell.set_keyboard_mode(self.win, Gtk4LayerShell.KeyboardMode.NONE)
        Gtk4LayerShell.set_anchor(self.win, Gtk4LayerShell.Edge.BOTTOM, True)
        Gtk4LayerShell.set_anchor(self.win, Gtk4LayerShell.Edge.RIGHT, True)
        Gtk4LayerShell.set_margin(self.win, Gtk4LayerShell.Edge.BOTTOM, 10)
        Gtk4LayerShell.set_margin(self.win, Gtk4LayerShell.Edge.RIGHT, 10)
        Gtk4LayerShell.set_namespace(self.win, "screenshot-preview")

        self.stage = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.stage.add_css_class("preview-stage")

        self.overlay = Gtk.Overlay()
        self.overlay.add_css_class("preview-anim")

        self.card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.card.add_css_class("preview-card")

        self.picture = Gtk.Picture()
        self.picture.add_css_class("preview-image")
        self.picture.set_can_shrink(True)
        self.picture.set_content_fit(Gtk.ContentFit.CONTAIN)
        self.picture.set_size_request(272, 162)
        self.card.append(self.picture)

        self.overlay.set_child(self.card)

        close_btn = Gtk.Button(label="✕")
        close_btn.add_css_class("close-btn")
        close_btn.set_halign(Gtk.Align.START)
        close_btn.set_valign(Gtk.Align.START)
        close_btn.set_tooltip_text("Dismiss")
        close_btn.connect("clicked", lambda _b: self.dismiss())
        self.overlay.add_overlay(close_btn)

        # Drag & drop support (text/uri-list + Gio.File for maximum app compatibility)
        drag = Gtk.DragSource()
        drag.set_actions(Gdk.DragAction.COPY)
        drag.connect("prepare", self._on_drag_prepare)
        drag.connect("drag-begin", self._on_drag_begin)
        drag.connect("drag-end", self._on_drag_end)
        self.card.add_controller(drag)

        # Click thumbnail to annotate / open (macOS Preview style)
        click = Gtk.GestureClick()
        click.set_button(1)
        click.connect("released", self._on_card_clicked)
        self.picture.add_controller(click)

        # Pause auto-hide while hovering + subtle macOS hover lift
        motion = Gtk.EventControllerMotion()
        motion.connect("enter", self._on_hover_enter)
        motion.connect("leave", self._on_hover_leave)
        self.stage.add_controller(motion)

        self.stage.append(self.overlay)
        self.win.set_child(self.stage)
        self._setup_directory_monitors()

    def _set_anim_state(self, tx: float, ty: float, scale: float, opacity: float):
        css = (
            f".preview-anim {{"
            f"  transform: translate({tx:.2f}px, {ty:.2f}px) scale({scale:.4f});"
            f"  opacity: {max(0.0, min(1.0, opacity)):.3f};"
            f"}}"
        )
        self.anim_provider.load_from_data(css.encode("utf-8"))

    def _stop_anim(self):
        if self.anim_timer_id is not None:
            GLib.source_remove(self.anim_timer_id)
            self.anim_timer_id = None

    def _animate_enter(self):
        self._stop_anim()
        self.exiting = False
        start = time.monotonic()
        self._set_anim_state(0.0, 34.0, 0.84, 0.0)

        def step():
            elapsed = time.monotonic() - start
            t = min(1.0, elapsed / ENTER_DURATION)
            spring = ease_out_back(t)
            fade = ease_out_cubic(min(1.0, t * 1.35))
            ty = 34.0 * (1.0 - spring)
            scale = 0.84 + 0.16 * spring
            self._set_anim_state(0.0, ty, scale, fade)
            if t >= 1.0:
                self._set_anim_state(0.0, 0.0, 1.0, 1.0)
                self.anim_timer_id = None
                return GLib.SOURCE_REMOVE
            return GLib.SOURCE_CONTINUE

        self.anim_timer_id = GLib.timeout_add(FRAME_MS, step)

    def _animate_exit(self):
        if self.exiting:
            return
        self._stop_anim()
        self.exiting = True
        start = time.monotonic()

        def step():
            elapsed = time.monotonic() - start
            t = min(1.0, elapsed / EXIT_DURATION)
            p = ease_in_cubic(t)
            tx = 110.0 * p
            scale = 1.0 - 0.08 * p
            opacity = 1.0 - p
            self._set_anim_state(tx, 0.0, scale, opacity)
            if t >= 1.0:
                self.anim_timer_id = None
                self.exiting = False
                self.win.hide()
                return GLib.SOURCE_REMOVE
            return GLib.SOURCE_CONTINUE

        self.anim_timer_id = GLib.timeout_add(FRAME_MS, step)

    def _setup_directory_monitors(self):
        home_pic = os.path.expanduser("~/Pictures")
        xdg_pic = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES)
        pic_dirs = [home_pic]
        if xdg_pic and os.path.abspath(xdg_pic) != os.path.abspath(home_pic):
            pic_dirs.append(xdg_pic)

        watch_dirs = []
        for p in pic_dirs:
            ss_dir = os.path.join(p, "Screenshots")
            os.makedirs(ss_dir, exist_ok=True)
            watch_dirs.append((p, True))
            watch_dirs.append((ss_dir, False))

        for path, require_screenshot_prefix in watch_dirs:
            if not os.path.isdir(path):
                continue
            gdir = Gio.File.new_for_path(path)
            mon = gdir.monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None)
            mon.connect(
                "changed",
                lambda _m, file, _other, ev, req=require_screenshot_prefix: self._on_dir_changed(file, ev, req),
            )
            self.monitors.append(mon)

    def _on_dir_changed(self, gfile, event_type, require_screenshot_prefix):
        if event_type not in (
            Gio.FileMonitorEvent.CREATED,
            Gio.FileMonitorEvent.CHANGED,
            Gio.FileMonitorEvent.CHANGES_DONE_HINT,
            Gio.FileMonitorEvent.MOVED_IN,
        ):
            return
        path = gfile.get_path()
        if not path:
            return
        name = os.path.basename(path).lower()
        if not name.endswith(IMAGE_EXTS):
            return
        if require_screenshot_prefix and not name.startswith("screenshot"):
            return

        # Debounce slightly so file write completes before reading pixbuf
        if path in self.pending_show_timers:
            GLib.source_remove(self.pending_show_timers[path])
        self.pending_show_timers[path] = GLib.timeout_add(
            200, lambda p=path: self._load_and_show(p)
        )

    def _load_and_show(self, path):
        self.pending_show_timers.pop(path, None)
        if not os.path.isfile(path) or os.path.getsize(path) == 0:
            return GLib.SOURCE_REMOVE
        try:
            pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, 272, 162, True)
            texture = Gdk.Texture.new_for_pixbuf(pixbuf)
        except Exception:
            return GLib.SOURCE_REMOVE

        self.hovering = False
        self.dragging = False
        self.current_path = path
        self.current_texture = texture
        self.picture.set_paintable(texture)
        self._animate_enter()
        self.win.present()
        self._reset_timer()
        return GLib.SOURCE_REMOVE

    def _cancel_timer(self):
        if self.hide_timer_id is not None:
            GLib.source_remove(self.hide_timer_id)
            self.hide_timer_id = None

    def _reset_timer(self):
        self._cancel_timer()
        if not self.hovering and not self.dragging:
            self.hide_timer_id = GLib.timeout_add_seconds(AUTO_HIDE_SECONDS, self._on_timeout)

    def _on_timeout(self):
        self.hide_timer_id = None
        if not self.hovering and not self.dragging:
            self._animate_exit()
        return GLib.SOURCE_REMOVE

    def dismiss(self):
        self._cancel_timer()
        self._animate_exit()

    def _on_hover_enter(self, _ctrl, _x, _y):
        self.hovering = True
        self._cancel_timer()
        if not self.exiting and self.anim_timer_id is None:
            self._set_anim_state(0.0, -2.0, 1.025, 1.0)

    def _on_hover_leave(self, _ctrl):
        self.hovering = False
        if not self.exiting and self.anim_timer_id is None:
            self._set_anim_state(0.0, 0.0, 1.0, 1.0)
        if self.win.is_visible():
            self._reset_timer()

    def _on_card_clicked(self, _gesture, n_press, _x, _y):
        if n_press == 1 and self.current_path and os.path.isfile(self.current_path):
            subprocess.Popen(
                ["noctalia", "msg", "annotate", self.current_path],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            self.dismiss()

    def _on_drag_prepare(self, _source, _x, _y):
        if not self.current_path or not os.path.isfile(self.current_path):
            return None
        uri = "file://" + urllib.parse.quote(self.current_path) + "\r\n"
        uri_provider = Gdk.ContentProvider.new_for_bytes(
            "text/uri-list", GLib.Bytes.new(uri.encode("utf-8"))
        )
        gfile = Gio.File.new_for_path(self.current_path)
        file_provider = Gdk.ContentProvider.new_for_value(gfile)
        return Gdk.ContentProvider.new_union([uri_provider, file_provider])

    def _on_drag_begin(self, source, _drag):
        self.dragging = True
        self._cancel_timer()
        self._stop_anim()
        # Hide the docked card visually while keeping the Wayland surface mapped for the drag session
        self._set_anim_state(0.0, 0.0, 0.92, 0.0)
        if self.current_texture is not None:
            hx = self.current_texture.get_width() // 2
            hy = self.current_texture.get_height() // 2
            source.set_icon(self.current_texture, hx, hy)

    def _on_drag_end(self, _source, _drag, _delete_data):
        self.dragging = False
        self.exiting = False
        self.win.hide()


def main():
    if len(sys.argv) >= 2 and sys.argv[1] != "--daemon":
        path = os.path.abspath(sys.argv[1])
        app = ScreenshotPreviewDaemon()
        GLib.idle_add(lambda: app._load_and_show(path) and False)
        app.run(None)
        return
    signal.signal(signal.SIGHUP, signal.SIG_IGN)
    app = ScreenshotPreviewDaemon()
    app.run(None)


if __name__ == "__main__":
    main()
