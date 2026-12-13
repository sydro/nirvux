#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Keep an elogind session open while running the B8000 Phosh session."""

import os
import subprocess
import sys
import time
from pathlib import Path

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib

BACKLIGHT = Path("/sys/class/backlight/mt6589-bls/brightness")
STATE = Path("/var/lib/b8000-phosh/brightness")
SAVE_DELAY = 3


def read_brightness():
    try:
        value = int(BACKLIGHT.read_text().strip())
        maximum = int((BACKLIGHT.parent / "max_brightness").read_text().strip())
        return value if 0 < value <= maximum else None
    except (OSError, ValueError):
        return None


def saved_brightness():
    try:
        value = int(STATE.read_text().strip())
        maximum = int((BACKLIGHT.parent / "max_brightness").read_text().strip())
        return value if 0 < value <= maximum else None
    except (OSError, ValueError):
        return None


def save_brightness(value):
    temporary = STATE.with_name(STATE.name + ".new")
    with temporary.open("w") as stream:
        stream.write(f"{value}\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, STATE)


def try_save_brightness(value):
    try:
        save_brightness(value)
        return True
    except OSError as error:
        print(f"B8000_BRIGHTNESS_SAVE_FAILED: {error}", file=sys.stderr, flush=True)
        return False


def run_session(command):
    saved = saved_brightness()
    if saved is not None:
        try:
            BACKLIGHT.write_text(f"{saved}\n")
        except OSError as error:
            print(f"B8000_BRIGHTNESS_RESTORE_FAILED: {error}", file=sys.stderr, flush=True)

    session_id, fd = create_session(os.getpid())
    print("B8000_ELOGIND_SESSION=" + session_id, flush=True)
    try:
        child = subprocess.Popen(command)
        candidate = None
        changed_at = time.monotonic()
        while child.poll() is None:
            level = read_brightness()
            if level != candidate:
                candidate = level
                changed_at = time.monotonic()
            if candidate is not None and candidate != saved and time.monotonic() - changed_at >= SAVE_DELAY:
                if try_save_brightness(candidate):
                    saved = candidate
                changed_at = time.monotonic()
            try:
                child.wait(timeout=1)
            except subprocess.TimeoutExpired:
                pass
        if candidate is not None and candidate != saved:
            try_save_brightness(candidate)
        return child.returncode
    finally:
        os.close(fd)


def create_session(pid):
    bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
    args = GLib.Variant(
        "(uusssssussbssa(sv))",
        (0, pid, "b8000-phosh", "wayland", "user", "Phosh", "seat0", 1,
         "tty1", "", False, "", "", []),
    )
    result, fd_list = bus.call_with_unix_fd_list_sync(
        "org.freedesktop.login1", "/org/freedesktop/login1",
        "org.freedesktop.login1.Manager", "CreateSession", args,
        GLib.VariantType("(soshusub)"), Gio.DBusCallFlags.NONE, 15000,
        None, None,
    )
    session_id, _, _, handle, _, _, _, _ = result.unpack()
    fd = fd_list.get(handle)
    return session_id, fd


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--attach":
        pid = int(sys.argv[2])
        session_id, fd = create_session(pid)
        print("B8000_ELOGIND_SESSION=" + session_id, flush=True)
        try:
            while os.path.exists(f"/proc/{pid}"):
                time.sleep(1)
        finally:
            os.close(fd)
        return

    if len(sys.argv) < 2:
        raise SystemExit("usage: b8000-elogind-session.py COMMAND [ARG ...]")

    return run_session(sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
