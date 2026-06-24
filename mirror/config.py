from __future__ import annotations

import os
from dataclasses import dataclass, field

import yaml


def _resolve(path: str, base_dir: str) -> str:
    """Relative paths are resolved against the directory the config.yaml
    itself lives in (i.e. the profile's own directory), not the current
    working directory -- a double-clicked GUI app's cwd can be unpredictable
    (e.g. whatever a Start Menu shortcut sets it to). This also means each
    profile's workdir/state/oauth files naturally live side by side with
    its config.yaml, with no extra bookkeeping."""
    return path if os.path.isabs(path) else os.path.join(base_dir, path)


@dataclass
class TeraboxAccount:
    username: str
    password: str
    full: bool = False


@dataclass
class TeraboxConfig:
    enabled: bool
    accounts: list[TeraboxAccount] = field(default_factory=list)
    min_free_mb: int = 200


@dataclass
class PathsConfig:
    work_dir: str
    state_db: str


@dataclass
class Config:
    source_channel_url: str
    dest_channel_id: str
    youtube_upload_enabled: bool
    process_order: str
    youtube_client_secret_file: str
    youtube_oauth_token_file: str
    upload_privacy: str
    terabox: TeraboxConfig
    paths: PathsConfig
    delay_between_videos_sec: int
    source_path: str  # where this was loaded from, so account rotation can be persisted back

    @staticmethod
    def load(path: str) -> "Config":
        if not os.path.exists(path):
            raise FileNotFoundError(
                f"Config file not found: {path}\n"
                f"Copy config.example.yaml to {path} and fill in your values."
            )
        with open(path, "r", encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}

        # Defaults to True so existing config.yaml files (written before this
        # option existed) keep uploading to the destination channel exactly
        # as before -- this is purely opt-out.
        youtube_upload_enabled = raw.get("youtube_upload_enabled", True)

        required = ["source_channel_url"]
        if youtube_upload_enabled:
            required.append("dest_channel_id")
        missing = [key for key in required if not raw.get(key)]
        if missing:
            raise ValueError(f"{path} is missing required field(s): {', '.join(missing)}")

        terabox_raw = raw.get("terabox", {})
        terabox_enabled = terabox_raw.get("enabled", True)
        if not youtube_upload_enabled and not terabox_enabled:
            raise ValueError(
                f"{path}: youtube_upload_enabled and terabox.enabled can't both be false -- "
                "nothing would happen to each downloaded video."
            )

        paths_raw = raw.get("paths", {})
        base_dir = os.path.dirname(os.path.abspath(path))

        cfg = Config(
            source_channel_url=raw["source_channel_url"],
            dest_channel_id=raw.get("dest_channel_id", ""),
            youtube_upload_enabled=youtube_upload_enabled,
            process_order=raw.get("process_order", "oldest"),
            youtube_client_secret_file=_resolve(raw.get("youtube_client_secret_file", "client_secret.json"), base_dir),
            youtube_oauth_token_file=_resolve(raw.get("youtube_oauth_token_file", "oauth_token.json"), base_dir),
            upload_privacy=raw.get("upload_privacy", "private"),
            terabox=TeraboxConfig(
                enabled=terabox_enabled,
                accounts=_load_terabox_accounts(terabox_raw),
                min_free_mb=terabox_raw.get("min_free_mb", 200),
            ),
            paths=PathsConfig(
                work_dir=_resolve(paths_raw.get("work_dir", "workdir"), base_dir),
                state_db=_resolve(paths_raw.get("state_db", os.path.join("state", "mirror.db")), base_dir),
            ),
            delay_between_videos_sec=raw.get("delay_between_videos_sec", 5),
            source_path=path,
        )

        if cfg.process_order not in ("oldest", "newest"):
            raise ValueError("process_order must be 'oldest' or 'newest'")
        if cfg.upload_privacy not in ("private", "unlisted", "public"):
            raise ValueError("upload_privacy must be 'private', 'unlisted', or 'public'")

        os.makedirs(cfg.paths.work_dir, exist_ok=True)
        os.makedirs(os.path.dirname(cfg.paths.state_db) or ".", exist_ok=True)
        return cfg


def _load_terabox_accounts(terabox_raw: dict) -> list[TeraboxAccount]:
    accounts_raw = terabox_raw.get("accounts")
    if accounts_raw:
        return [
            TeraboxAccount(username=a.get("username", ""), password=a.get("password", ""), full=a.get("full", False))
            for a in accounts_raw
        ]
    # Older config format had a single username/password pair directly
    # under `terabox:` -- migrate it into a one-account list transparently.
    if terabox_raw.get("username"):
        return [TeraboxAccount(username=terabox_raw["username"], password=terabox_raw.get("password", ""), full=False)]
    return []


def save_terabox_accounts(config_path: str, accounts: list[TeraboxAccount]) -> None:
    """Persists the current Terabox account list (including newly added
    accounts and updated `full` flags) back to config.yaml."""
    with open(config_path, "r", encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}
    terabox_raw = raw.setdefault("terabox", {})
    terabox_raw.pop("username", None)
    terabox_raw.pop("password", None)
    terabox_raw["accounts"] = [
        {"username": a.username, "password": a.password, "full": a.full} for a in accounts
    ]
    with open(config_path, "w", encoding="utf-8") as f:
        yaml.safe_dump(raw, f, sort_keys=False)
