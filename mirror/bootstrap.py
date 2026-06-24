from __future__ import annotations

import sys


def install_chromium() -> int:
    """Downloads Playwright's bundled Chromium, used for Terabox automation.

    Runs in-process rather than shelling out to `python -m playwright`,
    because a PyInstaller-frozen build has no separate Python interpreter
    to `-m` into -- the exe itself is the only binary available.
    """
    from playwright.__main__ import main as playwright_main

    old_argv = sys.argv
    sys.argv = ["playwright", "install", "chromium"]
    try:
        playwright_main()
    except SystemExit as exc:
        return int(exc.code or 0)
    finally:
        sys.argv = old_argv
    return 0
