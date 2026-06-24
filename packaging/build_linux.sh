#!/usr/bin/env bash
# Builds dist/ChannelMirror. Must be run on Linux -- PyInstaller does not
# cross-compile, so this script cannot produce a working Linux binary from
# Windows or macOS.
#
# Requires: python3 -m pip install -r requirements.txt pyinstaller
# Tkinter is usually a separate OS package, not something pip installs:
#   Debian/Ubuntu: sudo apt install python3-tk
#   Fedora:        sudo dnf install python3-tkinter
#   Arch:          sudo pacman -S tk
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m PyInstaller --noconfirm --clean packaging/ChannelMirror.spec
echo "Built: $(pwd)/dist/ChannelMirror"
echo "Distribute as a tarball, or wrap it in an AppImage/.deb if you need a"
echo "native installer experience."
