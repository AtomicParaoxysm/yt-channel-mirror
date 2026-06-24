from __future__ import annotations

import json
import os
import re
import shutil

from .paths import user_data_dir

PROFILES_DIRNAME = "profiles"
LAST_PROFILE_FILENAME = "last_profile.json"
CONFIG_FILENAME = "config.yaml"
DEFAULT_PROFILE_NAME = "Default"


def profiles_root() -> str:
    path = os.path.join(user_data_dir(), PROFILES_DIRNAME)
    os.makedirs(path, exist_ok=True)
    return path


def _slugify(name: str) -> str:
    """Keeps profile names filesystem-safe across Windows/macOS/Linux."""
    slug = re.sub(r'[\\/:*?"<>|]', "", name).strip()
    return slug or "Profile"


def profile_dir(name: str) -> str:
    return os.path.join(profiles_root(), name)


def profile_config_path(name: str) -> str:
    return os.path.join(profile_dir(name), CONFIG_FILENAME)


def list_profiles() -> list[str]:
    root = profiles_root()
    names = []
    for entry in sorted(os.listdir(root), key=str.lower):
        if os.path.isdir(os.path.join(root, entry)):
            names.append(entry)
    return names


def profile_exists(name: str) -> bool:
    return os.path.isdir(profile_dir(name))


def profile_is_configured(name: str) -> bool:
    return os.path.exists(profile_config_path(name))


def _last_profile_path() -> str:
    return os.path.join(user_data_dir(), LAST_PROFILE_FILENAME)


def get_last_profile_name() -> str | None:
    path = _last_profile_path()
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return (json.load(f) or {}).get("name")
    except Exception:
        return None


def set_last_profile_name(name: str) -> None:
    with open(_last_profile_path(), "w", encoding="utf-8") as f:
        json.dump({"name": name}, f)


def create_profile(name: str) -> str:
    """Creates an empty profile directory (no config.yaml yet -- the Setup
    Wizard writes that once the user fills it in). Returns the actual name
    used, disambiguated with a "(2)", "(3)", ... suffix if `name` collides
    with an existing profile.
    """
    base = _slugify(name)
    candidate = base
    existing = set(list_profiles())
    n = 2
    while candidate in existing:
        candidate = f"{base} ({n})"
        n += 1
    os.makedirs(profile_dir(candidate), exist_ok=True)
    return candidate


def delete_profile(name: str) -> None:
    shutil.rmtree(profile_dir(name), ignore_errors=True)
    if get_last_profile_name() == name:
        remaining = list_profiles()
        if remaining:
            set_last_profile_name(remaining[0])


def rename_profile(old_name: str, new_name: str) -> str:
    new_name = _slugify(new_name)
    if new_name == old_name:
        return old_name
    old_path = profile_dir(old_name)
    new_path = profile_dir(new_name)
    if os.path.exists(new_path):
        raise ValueError(f"A profile named '{new_name}' already exists.")
    os.rename(old_path, new_path)
    if get_last_profile_name() == old_name:
        set_last_profile_name(new_name)
    return new_name


def migrate_legacy_config() -> str | None:
    """Older versions of this app kept a single config.yaml directly under
    the app data dir. On upgrade, that config (plus its sibling state/
    workdir/oauth files) is moved into a new 'Default' profile so existing
    installs keep working unmodified. Returns the migrated profile's name,
    or None if there was nothing to migrate.
    """
    base = user_data_dir()
    legacy_config = os.path.join(base, CONFIG_FILENAME)
    if not os.path.exists(legacy_config) or list_profiles():
        return None

    target_dir = profile_dir(DEFAULT_PROFILE_NAME)
    os.makedirs(target_dir, exist_ok=True)

    skip = {PROFILES_DIRNAME, LAST_PROFILE_FILENAME}
    for entry in os.listdir(base):
        if entry in skip:
            continue
        src = os.path.join(base, entry)
        dst = os.path.join(target_dir, entry)
        if os.path.exists(dst):
            continue
        shutil.move(src, dst)

    set_last_profile_name(DEFAULT_PROFILE_NAME)
    return DEFAULT_PROFILE_NAME


def ensure_at_least_one_profile() -> str:
    """Returns a usable profile name, migrating a legacy single-config
    install or creating a fresh 'Default' profile if none exist yet."""
    migrated = migrate_legacy_config()
    if migrated:
        return migrated
    existing = list_profiles()
    if existing:
        return existing[0]
    return create_profile(DEFAULT_PROFILE_NAME)
