#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Close Squeekboard on outside touch; reopen a field after manual hide."""

import fcntl
import glob
import os
import struct

import gi

gi.require_version("Atspi", "2.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Atspi, Gdk, Gio, GLib, Gtk

Gtk.init([])

BUS_NAME = "sm.puri.OSK0"
OBJECT_PATH = "/sm/puri/OSK0"
INTERFACE = "sm.puri.OSK0"
EVENT = struct.Struct("@llHHi")
ABSINFO = struct.Struct("@iiiiii")


def focused_editable(node, depth=0):
    """Return bounds of the focused text field without reading its contents."""
    try:
        state = node.get_state_set()
        if state.contains(Atspi.StateType.FOCUSED) and state.contains(Atspi.StateType.EDITABLE):
            component = node.get_component_iface()
            rect = component.get_extents(Atspi.CoordType.SCREEN) if component else None
            if rect and rect.width > 0 and rect.height > 0:
                return (rect.x, rect.y, rect.width, rect.height)
        if depth < 16:
            for i in range(min(node.get_child_count(), 120)):
                child = node.get_child_at_index(i)
                if child:
                    found = focused_editable(child, depth + 1)
                    if found:
                        return found
    except GLib.Error:
        pass
    return None


def keyboard_height():
    try:
        desktop = Atspi.get_desktop(0)
        for i in range(desktop.get_child_count()):
            app = desktop.get_child_at_index(i)
            if app and app.get_name() in ("squeekboard", "b8000-squeekboard-original") and app.get_child_count():
                frame = app.get_child_at_index(0)
                component = frame.get_component_iface()
                rect = component.get_extents(Atspi.CoordType.SCREEN)
                if 100 <= rect.height <= 500:
                    return rect.height
    except GLib.Error:
        pass
    return 266


def touchscreen_path():
    for path in glob.glob("/sys/class/input/event*/device/name"):
        try:
            with open(path, encoding="ascii") as name_file:
                if name_file.read().strip() == "Synaptics Blade10":
                    event = os.path.basename(os.path.dirname(os.path.dirname(path)))
                    return "/dev/input/" + event
        except OSError:
            continue
    raise FileNotFoundError("Synaptics Blade10 touchscreen not found")


class TouchMonitor:
    def __init__(self):
        self.proxy = None
        self.osk_visible = False
        self.hidden_manually = False
        self.entry_rect = None
        self.fd = None
        self.watch = None
        self.raw = {}
        self.abs_minmax = {}
        screen = Gdk.Screen.get_default()
        self.screen_width = screen.get_width()
        self.screen_height = screen.get_height()
        self.keyboard_top = self.screen_height - 306
        Gio.bus_watch_name(
            Gio.BusType.SESSION, BUS_NAME, Gio.BusNameWatcherFlags.NONE,
            self.on_name_appeared, self.on_name_vanished,
        )

    def on_name_appeared(self, connection, name, owner):
        try:
            self.proxy = Gio.DBusProxy.new_sync(
                connection, Gio.DBusProxyFlags.NONE, None,
                name, OBJECT_PATH, INTERFACE, None,
            )
            self.proxy.connect("g-properties-changed", self.on_properties_changed)
            self.keyboard_top = self.screen_height - keyboard_height() - 40
            self.start_touch_watch()
            self.update_visibility()
            print("B8000_OSK_TOUCH_READY", flush=True)
        except (GLib.Error, OSError) as error:
            print(f"B8000_OSK_TOUCH_START_ERROR: {error}", flush=True)

    def on_name_vanished(self, connection, name):
        self.proxy = None
        self.osk_visible = False
        self.hidden_manually = False
        self.stop_touch_watch()

    def on_properties_changed(self, proxy, changed, invalidated):
        was_visible = self.osk_visible
        self.update_visibility()
        if was_visible and not self.osk_visible:
            focused = focused_editable(Atspi.get_desktop(0))
            if focused:
                self.entry_rect = focused
                self.hidden_manually = True

    def update_visibility(self):
        visible = self.proxy.get_cached_property("Visible") if self.proxy else None
        shown = visible is not None and visible.get_boolean()
        self.osk_visible = shown
        if shown:
            self.entry_rect = focused_editable(Atspi.get_desktop(0)) or self.entry_rect
            self.hidden_manually = False

    def set_visible(self, visible):
        if not self.proxy:
            return False
        try:
            self.proxy.call_sync(
                "SetVisible", GLib.Variant("(b)", (visible,)),
                Gio.DBusCallFlags.NONE, 1500, None,
            )
            self.osk_visible = visible
            return True
        except GLib.Error as error:
            print(f"B8000_OSK_TOUCH_DBUS_ERROR: {error}", flush=True)
            return False

    def start_touch_watch(self):
        if self.fd is not None:
            return
        self.fd = os.open(touchscreen_path(), os.O_RDONLY | os.O_NONBLOCK)
        try:
            for code in (0, 1):
                data = fcntl.ioctl(self.fd, 0x80184540 + code, bytes(24))
                _, minimum, maximum, _, _, _ = ABSINFO.unpack(data)
                if maximum <= minimum:
                    raise ValueError(f"invalid touchscreen axis {code}")
                self.abs_minmax[code] = (minimum, maximum)
            self.watch = GLib.io_add_watch(
                self.fd, GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR, self.on_touch_event,
            )
        except Exception:
            self.stop_touch_watch()
            raise

    def stop_touch_watch(self):
        if self.watch is not None:
            GLib.source_remove(self.watch)
            self.watch = None
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None
        self.raw.clear()

    def on_touch_event(self, fd, condition):
        if condition & (GLib.IO_HUP | GLib.IO_ERR):
            self.stop_touch_watch()
            return False
        try:
            data = os.read(fd, EVENT.size * 64)
            for offset in range(0, len(data), EVENT.size):
                _, _, kind, code, value = EVENT.unpack_from(data, offset)
                if kind == 3 and code in (0, 1):
                    self.raw[code] = value
                elif kind == 1 and code == 330 and value == 0:
                    if 0 in self.raw and 1 in self.raw:
                        GLib.timeout_add(100, self.on_tap, self.raw[0], self.raw[1])
        except (OSError, struct.error) as error:
            print(f"B8000_OSK_TOUCH_READ_ERROR: {error}", flush=True)
            self.stop_touch_watch()
            return False
        return True

    def on_tap(self, raw_x, raw_y):
        if not (self.hidden_manually or self.osk_visible):
            return False
        xmin, xmax = self.abs_minmax[0]
        ymin, ymax = self.abs_minmax[1]
        x = (raw_x - xmin) * self.screen_width / (xmax - xmin)
        y = (raw_y - ymin) * self.screen_height / (ymax - ymin)
        if self.osk_visible and y >= self.keyboard_top:
            return False
        current = focused_editable(Atspi.get_desktop(0)) if self.osk_visible else None
        if current:
            self.entry_rect = current
        inside_entry = False
        if self.entry_rect:
            left, top, width, height = self.entry_rect
            inside_entry = left - 12 <= x <= left + width + 12 and top - 12 <= y <= top + height + 12
        if self.hidden_manually and inside_entry:
            print("B8000_OSK_TOUCH_REOPEN", flush=True)
            self.set_visible(True)
        elif self.osk_visible and self.entry_rect and not inside_entry:
            print("B8000_OSK_TOUCH_HIDE_OUTSIDE", flush=True)
            if self.set_visible(False):
                self.hidden_manually = True
        return False


TouchMonitor()
GLib.MainLoop().run()
