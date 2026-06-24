# -*- mode: python ; coding: utf-8 -*-
# Builds a single windowed executable. Double-clicking it launches the GUI;
# run from a terminal with a subcommand (run/scan/status) it behaves like a
# normal CLI, except stdout/print() output is discarded since this is a
# windowed (console=False) build -- logging is shown in the GUI window
# instead. Power users who want CLI output should run from source (`python
# main.py run`) rather than this build.
import sys
from pathlib import Path

# SPECPATH is injected into this namespace by PyInstaller at exec time.
root = Path(SPECPATH).resolve().parent

a = Analysis(
    [str(root / "main.py")],
    pathex=[str(root)],
    binaries=[],
    datas=[
        (str(root / "config.example.yaml"), "."),
        (str(root / "Channel Mirror - User Guide.pdf"), "."),
        (str(root / "icon.ico"), "."),
    ],
    hiddenimports=[
        "googleapiclient.discovery_cache",
        "yt_dlp.extractor",
    ],
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="ChannelMirror",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=str(root / "icon.ico"),
)

if sys.platform == "darwin":
    # macOS app bundles need a .icns, not .ico -- generate one from icon.svg
    # with `iconutil` on an actual Mac (PyInstaller can't convert this for
    # you), then point icon= at it here.
    app = BUNDLE(
        exe,
        name="ChannelMirror.app",
        icon=None,
        bundle_identifier="com.channelmirror.app",
    )
