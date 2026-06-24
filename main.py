from __future__ import annotations

import argparse
import getpass
import logging
import sys

from mirror.bootstrap import install_chromium
from mirror.config import Config
from mirror.pipeline import run_forever, run_once_initial_scan
from mirror.profiles import (
    ensure_at_least_one_profile,
    get_last_profile_name,
    list_profiles,
    profile_config_path,
    set_last_profile_name,
)
from mirror.state import StateStore


def setup_logging(verbose: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )


def _config_path(args: argparse.Namespace) -> str:
    """Resolves which config.yaml to use for this invocation.

    --config always wins (an explicit path, unrelated to the profile
    system). Otherwise --profile NAME picks a named profile; with neither,
    the last-used profile is reused, falling back to migrating a legacy
    single-config install or creating a fresh 'Default' profile.
    """
    if args.config:
        return args.config

    name = args.profile or get_last_profile_name() or ensure_at_least_one_profile()
    set_last_profile_name(name)
    return profile_config_path(name)


def cmd_profiles(args: argparse.Namespace) -> None:
    names = list_profiles()
    if not names:
        print("No profiles yet. Run 'channel-mirror run' once (it creates a 'Default' profile "
              "automatically), or launch the GUI to create one with the Setup wizard.")
        return
    last = get_last_profile_name()
    for name in names:
        marker = "  (last used)" if name == last else ""
        print(f"  {name}{marker}")


def _prompt_terabox_account_cli() -> tuple[str, str] | None:
    print("\nAll known Terabox accounts are full.")
    username = input("Enter a new Terabox username/email (blank to skip Terabox for now): ").strip()
    if not username:
        return None
    password = getpass.getpass("Terabox password: ")
    return (username, password)


def cmd_run(args: argparse.Namespace) -> None:
    cfg = Config.load(_config_path(args))
    state = StateStore(cfg.paths.state_db)
    try:
        run_forever(cfg, state, request_new_terabox_account=_prompt_terabox_account_cli)
    finally:
        state.close()


def cmd_scan(args: argparse.Namespace) -> None:
    cfg = Config.load(_config_path(args))
    state = StateStore(cfg.paths.state_db)
    try:
        added = run_once_initial_scan(cfg, state)
        print(f"Discovered {added} new video(s).")
    finally:
        state.close()


def cmd_status(args: argparse.Namespace) -> None:
    cfg = Config.load(_config_path(args))
    state = StateStore(cfg.paths.state_db)
    try:
        snapshot = state.get_catalog_snapshot()
        if snapshot:
            import datetime

            when = datetime.datetime.fromtimestamp(snapshot.scanned_at).strftime("%Y-%m-%d %H:%M")
            parts = ", ".join(f"{kind}: {n}" for kind, n in snapshot.counts.items())
            print(f"Source catalog ({parts}, total: {snapshot.total}) -- last scanned {when}")
        else:
            print("Source catalog: never scanned yet. Run 'scan' first.")

        if cfg.youtube_upload_enabled:
            print(f"Uploaded to destination channel: {state.uploaded_count()}")
        else:
            print("YouTube upload: disabled for this profile (download + Terabox only, no upload quota limit)")

        counts = state.status_counts()
        if not counts:
            print("No videos tracked yet. Run 'scan' first.")
            return
        print("By pipeline stage:")
        for status, n in counts.items():
            print(f"  {status:<16} {n}")
    finally:
        state.close()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="channel-mirror",
        description="Mirror a YouTube channel's videos/shorts/streams to a second channel and Terabox.",
    )
    parser.add_argument(
        "-c", "--config", default=None, help="Path to a specific config.yaml, bypassing the profile system entirely"
    )
    parser.add_argument(
        "-p", "--profile", default=None, help="Profile name to use (see 'profiles' command); defaults to the last-used profile"
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Verbose logging")
    parser.add_argument(
        "--bootstrap",
        action="store_true",
        help="Install Playwright's Chromium browser (used for Terabox automation) and exit",
    )

    sub = parser.add_subparsers(dest="command", required=False)

    p_run = sub.add_parser("run", help="Process the queue: download, upload, mirror, repeat until caught up")
    p_run.set_defaults(func=cmd_run)

    p_scan = sub.add_parser("scan", help="Only scan the source channel and enqueue new videos, then exit")
    p_scan.set_defaults(func=cmd_scan)

    p_status = sub.add_parser("status", help="Show how many videos are in each pipeline stage")
    p_status.set_defaults(func=cmd_status)

    p_profiles = sub.add_parser("profiles", help="List saved configuration profiles")
    p_profiles.set_defaults(func=cmd_profiles)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    setup_logging(args.verbose)

    if args.bootstrap:
        return install_chromium()

    if not args.command:
        # No subcommand: this is how a double-clicked GUI build is launched.
        from mirror.gui import run_gui

        run_gui()
        return 0

    try:
        args.func(args)
    except Exception as exc:
        logging.getLogger(__name__).error(str(exc))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
