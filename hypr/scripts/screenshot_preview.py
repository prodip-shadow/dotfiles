#!/usr/bin/env python3
"""macOS-style bottom-right draggable screenshot preview for Hyprland + Noctalia."""

import ctypes
import os
import sys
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

CSS_TEMPLATE = """
__COLOR_IMPORT__

window, .preview-root {
    background-color: transparent;
}

.preview-card {
    background-color: alpha(@background, 0.94);
    border: 1.5px solid alpha(@primary, 0.55);
    border-radius: 16px;
    padding: 8px;
    box-shadow: 0 14px 38px rgba(0, 0, 0, 0.55);
}

.preview-image {
    border-radius: 10px;
}

button.close-btn {
    all: unset;
    background-color: alpha(@surface, 0.92);
    color: @on_surface;
    border: 1px solid alpha(@on_surface, 0.25);
    border-radius: 999px;
    min-width: 24px;
    min-height: 24px;
    font-size: 13px;
    font-weight: 700;
    margin-top: 2px;
    margin-right: 2px;
}

button.close-btn:hover {
    background-color: @error;
    color: @on_error;
    border-color: @error;
}
"""


class ScreenshotPreviewDaemon(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="dev.ashborn.screenshot_preview", flags=Gio.ApplicationFlags.NON_UNIQUE)
        self.win = None
        self.picture = None
        self.current_path = None
        self.current_texture = None
        self.hide_timer_id = None
        self.pending_show_timers = {}
        self.monitors = []
        self.hovering = False
        self.dragging = False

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

        self.win = Gtk.ApplicationWindow(application=self)
        self.win.add_css_class("preview-root")
        self.win.set_decorated(False)
        self.win.set_resizable(False)

        Gtk4LayerShell.init_for_window(self.win)
        Gtk4LayerShell.set_layer(self.win, Gtk4LayerShell.Layer.OVERLAY)
        Gtk4LayerShell.set_keyboard_mode(self.win, Gtk4LayerShell.KeyboardMode.NONE)
        Gtk4LayerShell.set_anchor(self.win, Gtk4LayerShell.Edge.BOTTOM, True)
        Gtk4LayerShell.set_anchor(self.win, Gtk4LayerShell.Edge.RIGHT, True)
        Gtk4LayerShell.set_margin(self.win, Gtk4LayerShell.Edge.BOTTOM, 24)
        Gtk4LayerShell.set_margin(self.win, Gtk4LayerShell.Edge.RIGHT, 24)
        Gtk4LayerShell.set_namespace(self.win, "screenshot-preview")

        overlay = Gtk.Overlay()

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        card.add_css_class("preview-card")

        self.picture = Gtk.Picture()
        self.picture.add_css_class("preview-image")
        self.picture.set_can_shrink(True)
        self.picture.set_content_fit(Gtk.ContentFit.CONTAIN)
        self.picture.set_size_request(260, 155)
        card.append(self.picture)

        overlay.set_child(card)

        close_btn = Gtk.Button(label="✕")
        close_btn.add_css_class("close-btn")
        close_btn.set_halign(Gtk.Align.END)
        close_btn.set_valign(Gtk.Align.START)
        close_btn.set_tooltip_text("Dismiss")
        close_btn.connect("clicked", lambda _b: self.dismiss())
        overlay.add_overlay(close_btn)

        # Drag & drop support (text/uri-list + Gio.File for maximum app compatibility)
        drag = Gtk.DragSource()
        drag.set_actions(Gdk.DragAction.COPY)
        drag.connect("prepare", self._on_drag_prepare)
        drag.connect("drag-begin", self._on_drag_begin)
        drag.connect("drag-end", self._on_drag_end)
        card.add_controller(drag)

        # Pause auto-hide while hovering
        motion = Gtk.EventControllerMotion()
        motion.connect("enter", self._on_hover_enter)
        motion.connect("leave", self._on_hover_leave)
        overlay.add_controller(motion)

        self.win.set_child(overlay)
        self._setup_directory_monitors()

    def _setup_directory_monitors(self):
        watch_dirs = [
            (os.path.expanduser("~/Pictures"), True),
            (os.path.expanduser("~/Pictures/Screenshots"), False),
        ]
        for path, require_screenshot_prefix in watch_dirs:
            if not os.path.isdir(path):
                continue
            gdir = Gio.File.new_for_path(path)
            mon = gdir.monitor_directory(Gio.FileMonitorFlags.NONE, None)
            mon.connect(
                "changed",
                lambda _m, file, _other, ev, req=require_screenshot_prefix: self._on_dir_changed(file, ev, req),
            )
            self.monitors.append(mon)

    def _on_dir_changed(self, gfile, event_type, require_screenshot_prefix):
        if event_type not in (
            Gio.FileMonitorEvent.CREATED,
            Gio.FileMonitorEvent.CHANGES_DONE_HINT,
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
            220, lambda p=path: self._load_and_show(p)
        )

    def _load_and_show(self, path):
        self.pending_show_timers.pop(path, None)
        if not os.path.isfile(path) or os.path.getsize(path) == 0:
            return GLib.SOURCE_REMOVE
        try:
            pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, 260, 155, True)
            texture = Gdk.Texture.new_for_pixbuf(pixbuf)
        except Exception:
            return GLib.SOURCE_REMOVE

        self.current_path = path
        self.current_texture = texture
        self.picture.set_paintable(texture)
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
            self.win.hide()
        return GLib.SOURCE_REMOVE

    def dismiss(self):
        self._cancel_timer()
        self.win.hide()

    def _on_hover_enter(self, _ctrl, _x, _y):
        self.hovering = True
        self._cancel_timer()

    def _on_hover_leave(self, _ctrl):
        self.hovering = False
        if self.win.is_visible():
            self._reset_timer()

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
        if self.current_texture is not None:
            source.set_icon(self.current_texture, 0, 0)

    def _on_drag_end(self, _source, _drag, _delete_data):
        self.dragging = False
        self.dismiss()


def main():
    if len(sys.argv) >= 2 and sys.argv[1] != "--daemon":
        # Allow testing directly with an image path: screenshot_preview.py /path/to/img.png
        path = os.path.abspath(sys.argv[1])
        app = ScreenshotPreviewDaemon()
        GLib.idle_add(lambda: app._load_and_show(path) and False)
        app.run(None)
        return
    app = ScreenshotPreviewDaemon()
    app.run(None)


if __name__ == "__main__":
    main()
