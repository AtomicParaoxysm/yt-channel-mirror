from __future__ import annotations

import logging
import os
from dataclasses import dataclass

from playwright.sync_api import sync_playwright

logger = logging.getLogger(__name__)

LOGIN_URL = "https://www.terabox.com/login"
HOME_URL = "https://www.terabox.com/main"

# Terabox has no public API for free accounts, so this drives the actual
# web UI with a real browser instead of reverse-engineering private
# endpoints. The selectors below match the site as of when this was written;
# Terabox changes its frontend periodically without notice, so if uploads
# start failing, re-inspect the page (F12 > Elements) and update the
# selectors here.

# reason_code distinguishes "this account is out of space" (the pipeline
# should rotate to a different/new account) from any other failure (the
# pipeline just skips Terabox for this one video rather than burning the
# account, since e.g. a login hiccup isn't evidence the account is full).
OK = "ok"
INSUFFICIENT_SPACE = "insufficient_space"
ERROR = "error"


@dataclass
class TeraboxResult:
    uploaded: bool
    reason: str
    reason_code: str = ERROR


class TeraboxClient:
    def __init__(self, username: str, password: str, headless: bool = True):
        self.username = username
        self.password = password
        self.headless = headless
        self._pw = None
        self._browser = None
        self._page = None

    def __enter__(self) -> "TeraboxClient":
        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch(headless=self.headless)
        self._page = self._browser.new_page()
        self._login()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self._browser:
            self._browser.close()
        if self._pw:
            self._pw.stop()

    def _login(self) -> None:
        page = self._page
        page.goto(LOGIN_URL, wait_until="domcontentloaded")
        page.fill("input[name='email'], input[type='email']", self.username)
        page.fill("input[name='password'], input[type='password']", self.password)
        page.click("button[type='submit']")
        page.wait_for_url("**/main**", timeout=30000)

    def get_free_space_mb(self) -> float:
        """Best-effort parse of the account's remaining storage from the
        storage/quota widget. Returns a very large number if it can't be
        determined, so a parsing hiccup doesn't needlessly block uploads --
        callers should still treat upload failures as authoritative.
        """
        page = self._page
        try:
            page.goto(HOME_URL, wait_until="domcontentloaded")
            text = page.inner_text("[class*='quota'], [class*='storage']")
            return _parse_free_mb(text)
        except Exception as exc:
            logger.warning("Could not read Terabox quota, assuming space is available: %s", exc)
            return float("inf")

    def upload(self, file_path: str, dest_folder: str = "/") -> None:
        page = self._page
        page.goto(HOME_URL, wait_until="domcontentloaded")
        with page.expect_file_chooser() as fc_info:
            page.click("[class*='upload-btn'], button:has-text('Upload')")
        file_chooser = fc_info.value
        file_chooser.set_files(file_path)
        page.wait_for_selector("text=Upload successful, text=100%", timeout=15 * 60 * 1000)


def _parse_free_mb(quota_text: str) -> float:
    """Parses strings like '120 GB used of 1024 GB' into remaining MB."""
    import re

    nums = re.findall(r"([\d.]+)\s*(GB|MB|TB)", quota_text, re.IGNORECASE)
    if len(nums) < 2:
        return float("inf")

    def to_mb(value: str, unit: str) -> float:
        value = float(value)
        unit = unit.upper()
        if unit == "TB":
            return value * 1024 * 1024
        if unit == "GB":
            return value * 1024
        return value

    used_mb = to_mb(*nums[0])
    total_mb = to_mb(*nums[1])
    return max(total_mb - used_mb, 0)


def upload_with_space_check(
    username: str,
    password: str,
    file_path: str,
    min_free_mb: int,
    headless: bool = True,
) -> TeraboxResult:
    file_mb = os.path.getsize(file_path) / (1024 * 1024)
    try:
        with TeraboxClient(username, password, headless=headless) as client:
            free_mb = client.get_free_space_mb()
            if free_mb < max(min_free_mb, file_mb):
                return TeraboxResult(
                    uploaded=False,
                    reason=f"insufficient space ({free_mb:.0f} MB free)",
                    reason_code=INSUFFICIENT_SPACE,
                )
            client.upload(file_path)
            return TeraboxResult(uploaded=True, reason="ok", reason_code=OK)
    except Exception as exc:
        logger.warning("Terabox upload failed: %s", exc)
        return TeraboxResult(uploaded=False, reason=f"error: {exc}", reason_code=ERROR)
