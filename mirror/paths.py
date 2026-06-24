from __future__ import annotations

import os
import sys

APP_NAME = "ChannelMirror"


def user_data_dir() -> str:
    """Per-user, always-writable location for config/state/scratch files --
    kept separate from the install directory since that may be a read-only
    location like Program Files on Windows or /Applications on macOS.
    """
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
    elif sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Application Support")
    else:
        base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    path = os.path.join(base, APP_NAME)
    os.makedirs(path, exist_ok=True)
    return path


GUIDE_FILENAME = "Channel Mirror - User Guide.pdf"


def guide_pdf_path() -> str | None:
    """Locates the bundled user guide PDF, or None if it can't be found.

    Checked in order: next to a PyInstaller-frozen exe (where Inno Setup
    also places a standalone copy), inside PyInstaller's onefile extraction
    dir, then the project root when running from source.
    """
    candidates = []
    if getattr(sys, "frozen", False):
        candidates.append(os.path.join(os.path.dirname(sys.executable), GUIDE_FILENAME))
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            candidates.append(os.path.join(meipass, GUIDE_FILENAME))
    else:
        candidates.append(os.path.join(os.path.dirname(os.path.dirname(__file__)), GUIDE_FILENAME))

    for path in candidates:
        if os.path.exists(path):
            return path
    return None


ICON_FILENAME = "icon.ico"


def icon_path() -> str | None:
    """Locates the bundled app icon (for the GUI window/taskbar icon),
    checked in the same order as guide_pdf_path()."""
    candidates = []
    if getattr(sys, "frozen", False):
        candidates.append(os.path.join(os.path.dirname(sys.executable), ICON_FILENAME))
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            candidates.append(os.path.join(meipass, ICON_FILENAME))
    else:
        candidates.append(os.path.join(os.path.dirname(os.path.dirname(__file__)), ICON_FILENAME))

    for path in candidates:
        if os.path.exists(path):
            return path
    return None
