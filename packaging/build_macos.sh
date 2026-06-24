#!/usr/bin/env bash
# Builds dist/ChannelMirror.app. Must be run on macOS -- PyInstaller does
# not cross-compile, so this script cannot produce a working macOS binary
# from Windows or Linux.
#
# Requires: python3 -m pip install -r requirements.txt pyinstaller
# Note: macOS ships Python without Tk by default on some installs; if
# `python3 -c "import tkinter"` fails, install Python from python.org or
# via `brew install python-tk`.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m PyInstaller --noconfirm --clean packaging/ChannelMirror.spec
echo "Built: $(pwd)/dist/ChannelMirror.app"
echo "To distribute: zip the .app, or use 'hdiutil create' to wrap it in a .dmg."
echo "Unsigned builds will be blocked by Gatekeeper on other Macs unless the"
echo "user right-clicks > Open, or you sign+notarize with an Apple Developer ID."
