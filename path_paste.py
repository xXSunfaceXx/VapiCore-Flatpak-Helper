# SPDX-License-Identifier: GPL-3.0-only
"""Read the desktop clipboard only on an explicit paste in the file field."""

import os
import select
import shutil
import subprocess
import sys
import time

# A path can contain up to 4096 characters plus a trailing newline from the reader.
MAX_BYTES = 4096 * 4 + 2
TK_READ = """import sys, tkinter
root = tkinter.Tk()
root.withdraw()
sys.stdout.buffer.write(root.clipboard_get().encode("utf-8"))
root.destroy()
"""


def readers():
    if os.getenv("WAYLAND_DISPLAY") and shutil.which("wl-paste"):
        yield ["wl-paste", "--no-newline", "--type", "text"]
    if "KDE" in os.getenv("XDG_CURRENT_DESKTOP", "").upper().split(":"):
        for name in ("qdbus-qt6", "qdbus6", "qdbus"):
            if shutil.which(name):
                yield [name, "org.kde.klipper", "/klipper", "org.kde.klipper.klipper.getClipboardContents"]
                break
    if os.getenv("DISPLAY"):
        if shutil.which("xclip"):
            yield ["xclip", "-selection", "clipboard", "-out"]
        if shutil.which("xsel"):
            yield ["xsel", "--clipboard", "--output"]
        # Also works on desktops with XWayland and no clipboard command.
        yield [sys.executable, "-IS", "-c", TK_READ]


def read_text(command, deadline):
    with subprocess.Popen(
        command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
    ) as proc:
        try:
            data = bytearray()
            while len(data) <= MAX_BYTES:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not select.select([proc.stdout], [], [], remaining)[0]:
                    return None
                chunk = os.read(proc.stdout.fileno(), MAX_BYTES + 1 - len(data))
                if not chunk:
                    if proc.wait(timeout=max(0, deadline - time.monotonic())) == 0:
                        return data.decode("utf-8")
                    return None
                data.extend(chunk)
            return ""
        finally:
            if proc.poll() is None:
                proc.kill()


def clipboard_text():
    deadline = time.monotonic() + 2
    for command in readers():
        now = time.monotonic()
        if now >= deadline:
            break
        try:
            result = read_text(command, min(now + 1, deadline))
        except (OSError, UnicodeError, subprocess.TimeoutExpired):
            continue
        if result is not None:
            return result
    return None
