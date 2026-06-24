from __future__ import annotations

import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, ttk

import yaml

from .paths import icon_path

GOOGLE_CLOUD_CREDENTIALS_URL = "https://console.cloud.google.com/apis/credentials"
GOOGLE_YOUTUBE_API_DOCS_URL = "https://developers.google.com/youtube/registering_an_application"
YOUTUBE_TUTORIAL_SEARCH_URL = (
    "https://www.youtube.com/results?search_query=how+to+get+youtube+data+api+v3+key+and+oauth+credentials"
)
TERABOX_SIGNUP_URL = "https://www.terabox.com/"

NAVY = "#182947"
ACCENT = "#1a73e8"
MUTED = "#666666"


def _set_icon(window: tk.Toplevel) -> None:
    path = icon_path()
    if path:
        try:
            window.iconbitmap(path)
        except tk.TclError:
            pass


def _load_existing(path: str) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except FileNotFoundError:
        return {}


def _existing_terabox_accounts(existing: dict) -> list[dict]:
    terabox = existing.get("terabox", {})
    accounts = terabox.get("accounts", [])
    if not accounts and terabox.get("username"):
        # Migrates the older single-account config format transparently.
        accounts = [{"username": terabox["username"], "password": terabox.get("password", ""), "full": False}]
    return accounts


class SetupWizard(tk.Toplevel):
    """First-run (and editable later) configuration form. Replaces hand-
    editing config.yaml so the app is usable without a text editor or
    terminal.
    """

    def __init__(self, master: tk.Tk, config_path: str, profile_name: str, on_saved=None):
        super().__init__(master)
        self.title(f"Channel Mirror -- Setup ({profile_name})")
        self.resizable(False, False)
        self.configure(background="#ffffff")
        _set_icon(self)
        self.on_saved = on_saved
        self.config_path = config_path
        existing = _load_existing(self.config_path)

        existing_accounts = _existing_terabox_accounts(existing)
        primary_account = existing_accounts[0] if existing_accounts else {}
        # Any accounts beyond the first (added automatically at runtime once
        # the first one fills up) are preserved on save rather than dropped.
        self._extra_terabox_accounts = existing_accounts[1:]

        header = tk.Frame(self, background=NAVY)
        header.grid(row=0, column=0, columnspan=3, sticky="ew")
        tk.Label(
            header, text=f"Setup -- {profile_name}", background=NAVY, foreground="white",
            font=("", 13, "bold"), padx=14, pady=10,
        ).pack(side="left")

        self.vars: dict[str, tk.Variable] = {}
        self.widgets: dict[str, tk.Widget] = {}
        row = 1
        row = self._section(row, "Channels")
        row = self._field(row, "source_channel_url", "Source channel URL", existing.get("source_channel_url", ""))

        self.youtube_upload_enabled = tk.BooleanVar(value=existing.get("youtube_upload_enabled", True))
        ttk.Checkbutton(
            self, text="Also upload to a second YouTube channel", variable=self.youtube_upload_enabled,
            command=self._on_youtube_toggle,
        ).grid(row=row, column=0, columnspan=3, sticky="w", padx=12, pady=(6, 0))
        row += 1
        ttk.Label(
            self,
            text="Untick to only download and back up to Terabox -- this also removes YouTube's ~6\n"
                 "uploads/day limit, since nothing gets uploaded to YouTube at all.",
            font=("", 8), foreground=MUTED, justify="left",
        ).grid(row=row, column=0, columnspan=3, sticky="w", padx=12, pady=(0, 6))
        row += 1

        row = self._field(row, "dest_channel_id", "Destination channel ID", existing.get("dest_channel_id", ""))

        row = self._section(row, "YouTube OAuth (Google Cloud Console)")
        row = self._file_field(
            row,
            "youtube_client_secret_file",
            "OAuth client secret JSON",
            existing.get("youtube_client_secret_file", ""),
        )
        row = self._hyperlink(row, "Get your OAuth client ID/secret (Google Cloud Console) →", GOOGLE_CLOUD_CREDENTIALS_URL)
        row = self._hyperlink(row, "Official step-by-step guide (Google docs) →", GOOGLE_YOUTUBE_API_DOCS_URL)
        row = self._hyperlink(row, "New to this? Search YouTube for a video walkthrough →", YOUTUBE_TUTORIAL_SEARCH_URL)

        row = self._section(row, "Terabox backup (optional)")
        self.terabox_enabled = tk.BooleanVar(value=existing.get("terabox", {}).get("enabled", True))
        ttk.Checkbutton(self, text="Back up each video to Terabox", variable=self.terabox_enabled).grid(
            row=row, column=0, columnspan=3, sticky="w", padx=12
        )
        row += 1
        row = self._field(row, "terabox_username", "Terabox username/email", primary_account.get("username", ""))
        row = self._field(row, "terabox_password", "Terabox password", primary_account.get("password", ""), secret=True)
        row = self._hyperlink(row, "Don't have an account? Sign up free at terabox.com →", TERABOX_SIGNUP_URL)
        if self._extra_terabox_accounts:
            ttk.Label(
                self,
                text=f"({len(self._extra_terabox_accounts)} additional account(s) added automatically, kept on save)",
                font=("", 8),
                foreground=MUTED,
            ).grid(row=row, column=0, columnspan=3, sticky="w", padx=12)
            row += 1

        row = self._section(row, "Options")
        self.privacy = tk.StringVar(value=existing.get("upload_privacy", "private"))
        ttk.Label(self, text="Upload privacy on destination channel").grid(row=row, column=0, sticky="w", padx=12)
        ttk.Combobox(
            self, textvariable=self.privacy, values=["private", "unlisted", "public"], state="readonly", width=20
        ).grid(row=row, column=1, sticky="w", pady=4)
        row += 1

        self.order = tk.StringVar(value=existing.get("process_order", "oldest"))
        ttk.Label(self, text="Process order").grid(row=row, column=0, sticky="w", padx=12)
        ttk.Combobox(
            self, textvariable=self.order, values=["oldest", "newest"], state="readonly", width=20
        ).grid(row=row, column=1, sticky="w", pady=4)
        row += 1

        btns = ttk.Frame(self)
        btns.grid(row=row, column=0, columnspan=3, pady=12)
        ttk.Button(btns, text="Save", command=self._save).pack(side="left", padx=5)
        ttk.Button(btns, text="Cancel", command=self.destroy).pack(side="left", padx=5)

        self._on_youtube_toggle()
        self.transient(master)
        self.grab_set()

    def _on_youtube_toggle(self) -> None:
        state = "normal" if self.youtube_upload_enabled.get() else "disabled"
        self.widgets["dest_channel_id"].configure(state=state)
        self.widgets["youtube_client_secret_file"].configure(state=state)
        browse = self.widgets.get("youtube_client_secret_file_browse")
        if browse is not None:
            browse.configure(state=state)

    def _section(self, row: int, label: str) -> int:
        ttk.Label(self, text=label, font=("", 10, "bold"), foreground=ACCENT).grid(
            row=row, column=0, columnspan=3, sticky="w", padx=12, pady=(14, 0)
        )
        row += 1
        ttk.Separator(self, orient="horizontal").grid(
            row=row, column=0, columnspan=3, sticky="ew", padx=12, pady=(2, 6)
        )
        return row + 1

    def _hyperlink(self, row: int, text: str, url: str) -> int:
        link = tk.Label(self, text=text, fg=ACCENT, cursor="hand2", font=("", 8, "underline"))
        link.grid(row=row, column=0, columnspan=3, sticky="w", padx=12, pady=(0, 4))
        link.bind("<Button-1>", lambda _event: webbrowser.open(url))
        return row + 1

    def _field(self, row: int, key: str, label: str, value: str, secret: bool = False) -> int:
        ttk.Label(self, text=label).grid(row=row, column=0, sticky="w", padx=12)
        var = tk.StringVar(value=value)
        entry = ttk.Entry(self, textvariable=var, width=45, show="*" if secret else "")
        entry.grid(row=row, column=1, columnspan=2, sticky="w", pady=4)
        self.vars[key] = var
        self.widgets[key] = entry
        return row + 1

    def _file_field(self, row: int, key: str, label: str, value: str) -> int:
        ttk.Label(self, text=label).grid(row=row, column=0, sticky="w", padx=12)
        var = tk.StringVar(value=value)
        entry = ttk.Entry(self, textvariable=var, width=35)
        entry.grid(row=row, column=1, sticky="w", pady=4)
        browse_btn = ttk.Button(self, text="Browse...", command=lambda: self._browse(var))
        browse_btn.grid(row=row, column=2, padx=5)
        self.vars[key] = var
        self.widgets[key] = entry
        self.widgets[key + "_browse"] = browse_btn
        return row + 1

    def _browse(self, var: tk.StringVar) -> None:
        path = filedialog.askopenfilename(title="Select OAuth client secret JSON", filetypes=[("JSON", "*.json")])
        if path:
            var.set(path)

    def _save(self) -> None:
        source_url = self.vars["source_channel_url"].get().strip()
        dest_id = self.vars["dest_channel_id"].get().strip()
        secret_file = self.vars["youtube_client_secret_file"].get().strip()
        youtube_enabled = self.youtube_upload_enabled.get()
        terabox_enabled = self.terabox_enabled.get()

        if not source_url:
            messagebox.showerror("Missing information", "Source channel URL is required.")
            return
        if youtube_enabled and (not dest_id or not secret_file):
            messagebox.showerror(
                "Missing information",
                "Destination channel ID and the OAuth client secret file are required when "
                "\"Also upload to a second YouTube channel\" is checked.",
            )
            return
        if not youtube_enabled and not terabox_enabled:
            messagebox.showerror(
                "Nothing to do",
                "Enable at least one of \"Also upload to a second YouTube channel\" or "
                "\"Back up each video to Terabox\" -- otherwise nothing would happen to each "
                "downloaded video.",
            )
            return

        primary_account = {
            "username": self.vars["terabox_username"].get().strip(),
            "password": self.vars["terabox_password"].get(),
            "full": False,
        }

        data = {
            "source_channel_url": source_url,
            "dest_channel_id": dest_id,
            "youtube_upload_enabled": youtube_enabled,
            "process_order": self.order.get(),
            "youtube_client_secret_file": secret_file,
            "youtube_oauth_token_file": "oauth_token.json",
            "upload_privacy": self.privacy.get(),
            "terabox": {
                "enabled": terabox_enabled,
                "accounts": [primary_account] + self._extra_terabox_accounts,
                "min_free_mb": 200,
            },
            "paths": {
                "work_dir": "workdir",
                "state_db": "state/mirror.db",
            },
            "delay_between_videos_sec": 5,
        }

        import os

        os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
        with open(self.config_path, "w", encoding="utf-8") as f:
            yaml.safe_dump(data, f, sort_keys=False)

        messagebox.showinfo("Saved", f"Settings saved to:\n{self.config_path}")
        if self.on_saved:
            self.on_saved()
        self.destroy()


class TeraboxAccountDialog(tk.Toplevel):
    """Shown when every known Terabox account is full -- asks for a new one
    to rotate to. Cancel (or closing the window) means "skip Terabox for
    this video," handled by the caller treating self.result as None.
    """

    def __init__(self, master: tk.Tk):
        super().__init__(master)
        self.title("Terabox account full")
        self.resizable(False, False)
        _set_icon(self)
        self.result: tuple[str, str] | None = None

        header = tk.Frame(self, background=NAVY)
        header.grid(row=0, column=0, columnspan=2, sticky="ew")
        tk.Label(
            header, text="Terabox account full", background=NAVY, foreground="white",
            font=("", 11, "bold"), padx=12, pady=8,
        ).pack(side="left")

        ttk.Label(
            self,
            text="All known Terabox accounts are full.\nAdd another free account to keep backing up videos,\nor Skip to continue mirroring without a Terabox backup for now.",
            justify="left",
        ).grid(row=1, column=0, columnspan=2, sticky="w", padx=12, pady=(12, 6))

        ttk.Label(self, text="Terabox username/email").grid(row=2, column=0, sticky="w", padx=12)
        self.username_var = tk.StringVar()
        ttk.Entry(self, textvariable=self.username_var, width=35).grid(row=2, column=1, padx=12, pady=4)

        ttk.Label(self, text="Terabox password").grid(row=3, column=0, sticky="w", padx=12)
        self.password_var = tk.StringVar()
        ttk.Entry(self, textvariable=self.password_var, width=35, show="*").grid(row=3, column=1, padx=12, pady=4)

        link = tk.Label(
            self, text="Sign up free at terabox.com →", fg=ACCENT, cursor="hand2", font=("", 8, "underline")
        )
        link.grid(row=4, column=0, columnspan=2, sticky="w", padx=12, pady=(0, 6))
        link.bind("<Button-1>", lambda _event: webbrowser.open(TERABOX_SIGNUP_URL))

        btns = ttk.Frame(self)
        btns.grid(row=5, column=0, columnspan=2, pady=12)
        ttk.Button(btns, text="Add account", command=self._add).pack(side="left", padx=5)
        ttk.Button(btns, text="Skip for now", command=self.destroy).pack(side="left", padx=5)

        self.transient(master)
        self.grab_set()

    def _add(self) -> None:
        username = self.username_var.get().strip()
        password = self.password_var.get()
        if not username or not password:
            messagebox.showerror("Missing information", "Both username and password are required.")
            return
        self.result = (username, password)
        self.destroy()
