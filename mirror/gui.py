from __future__ import annotations

import datetime
import logging
import os
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import messagebox, scrolledtext, simpledialog, ttk

from .bootstrap import install_chromium
from .config import Config
from .paths import guide_pdf_path, icon_path
from .pipeline import discover_new_videos, run_forever
from .profiles import (
    create_profile,
    delete_profile,
    ensure_at_least_one_profile,
    get_last_profile_name,
    list_profiles,
    profile_config_path,
    profile_is_configured,
    rename_profile,
    set_last_profile_name,
)
from .state import StateStore
from .wizard import SetupWizard, TeraboxAccountDialog

NAVY = "#182947"
ACCENT = "#1a73e8"
MUTED = "#666666"
CARD_BG = "#f3f6fa"

KIND_LABELS = {"video": "Videos", "short": "Shorts", "stream": "Streams"}


class TextHandler(logging.Handler):
    """Routes log records into a Tkinter text widget instead of stdout,
    since a windowed (--noconsole) build has no terminal to print to."""

    def __init__(self, widget: scrolledtext.ScrolledText):
        super().__init__()
        self.widget = widget

    def emit(self, record: logging.LogRecord) -> None:
        msg = self.format(record) + "\n"
        self.widget.after(0, self._append, msg)

    def _append(self, msg: str) -> None:
        self.widget.configure(state="normal")
        self.widget.insert("end", msg)
        self.widget.see("end")
        self.widget.configure(state="disabled")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Channel Mirror")
        self.geometry("900x620")
        self.minsize(760, 520)

        self.profile_name: str | None = None
        self.cfg: Config | None = None
        self.stop_event: threading.Event | None = None
        self.worker: threading.Thread | None = None

        self._apply_theme()
        self._set_window_icon()
        self._build_widgets()
        self._configure_logging()

        starting_profile = get_last_profile_name() or ensure_at_least_one_profile()
        self._populate_profiles(select=starting_profile)
        self._load_profile(starting_profile)

    # ------------------------------------------------------------- chrome

    def _apply_theme(self) -> None:
        style = ttk.Style(self)
        for theme in ("vista", "clam"):
            if theme in style.theme_names():
                style.theme_use(theme)
                break
        style.configure("TLabelframe", background=CARD_BG)
        style.configure("TLabelframe.Label", background=CARD_BG, foreground=NAVY, font=("", 9, "bold"))
        style.configure("Card.TFrame", background=CARD_BG)
        style.configure("Stat.TLabel", background=CARD_BG, font=("", 16, "bold"), foreground=NAVY)
        style.configure("StatCaption.TLabel", background=CARD_BG, font=("", 8), foreground=MUTED)
        style.configure("Muted.TLabel", foreground=MUTED, font=("", 8))
        style.configure("Accent.TButton", font=("", 9, "bold"))
        self.configure(background="#ffffff")

    def _set_window_icon(self) -> None:
        path = icon_path()
        if path:
            try:
                self.iconbitmap(path)
            except tk.TclError:
                pass

    def _build_widgets(self) -> None:
        header = tk.Frame(self, background=NAVY)
        header.pack(side="top", fill="x")
        tk.Label(
            header, text="Channel Mirror", background=NAVY, foreground="white",
            font=("", 16, "bold"), padx=16, pady=12,
        ).pack(side="left")

        self._build_profile_bar()

        notebook = ttk.Notebook(self)
        notebook.pack(side="top", fill="both", expand=True, padx=10, pady=(8, 10))

        dashboard = ttk.Frame(notebook)
        notebook.add(dashboard, text="Dashboard")
        self._build_dashboard(dashboard)

        log_tab = ttk.Frame(notebook)
        notebook.add(log_tab, text="Activity Log")
        self.log_widget = scrolledtext.ScrolledText(log_tab, state="disabled", wrap="word", font=("Consolas", 9))
        self.log_widget.pack(side="bottom", fill="both", expand=True, padx=8, pady=8)

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_profile_bar(self) -> None:
        bar = ttk.Frame(self)
        bar.pack(side="top", fill="x", padx=10, pady=(10, 0))

        ttk.Label(bar, text="Profile:", font=("", 9, "bold")).pack(side="left", padx=(0, 6))
        self.profile_var = tk.StringVar()
        self.profile_combo = ttk.Combobox(bar, textvariable=self.profile_var, state="readonly", width=28)
        self.profile_combo.pack(side="left", padx=(0, 6))
        self.profile_combo.bind("<<ComboboxSelected>>", self._on_profile_selected)

        self.new_profile_btn = ttk.Button(bar, text="New...", command=self._new_profile)
        self.new_profile_btn.pack(side="left", padx=3)
        self.rename_profile_btn = ttk.Button(bar, text="Rename...", command=self._rename_profile)
        self.rename_profile_btn.pack(side="left", padx=3)
        self.delete_profile_btn = ttk.Button(bar, text="Delete...", command=self._delete_profile)
        self.delete_profile_btn.pack(side="left", padx=3)

        ttk.Label(
            bar, text="Each profile remembers its own channels, Terabox accounts, and API keys.",
            style="Muted.TLabel",
        ).pack(side="left", padx=12)

    def _build_dashboard(self, parent: ttk.Frame) -> None:
        controls = ttk.Frame(parent)
        controls.pack(side="top", fill="x", padx=4, pady=(8, 6))

        self.start_btn = ttk.Button(controls, text="Start Mirroring", style="Accent.TButton", command=self._start)
        self.start_btn.pack(side="left", padx=4)
        self.stop_btn = ttk.Button(controls, text="Stop", command=self._stop, state="disabled")
        self.stop_btn.pack(side="left", padx=4)
        ttk.Button(controls, text="Settings...", command=self._open_wizard).pack(side="left", padx=4)
        self.scan_btn = ttk.Button(controls, text="Scan now", command=self._scan_now)
        self.scan_btn.pack(side="left", padx=4)
        ttk.Button(controls, text="Refresh", command=self._refresh_all).pack(side="left", padx=4)
        ttk.Button(controls, text="Install browser components", command=self._install_browser).pack(side="left", padx=4)
        ttk.Button(controls, text="User Guide", command=self._open_guide).pack(side="left", padx=4)

        self.status_var = tk.StringVar(value="Idle")
        ttk.Label(parent, textvariable=self.status_var, font=("", 9)).pack(side="top", anchor="w", padx=8, pady=(0, 8))

        cards = ttk.Frame(parent)
        cards.pack(side="top", fill="x", padx=4)
        cards.columnconfigure(0, weight=1)
        cards.columnconfigure(1, weight=1)

        self._build_catalog_card(cards).grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self._build_progress_card(cards).grid(row=0, column=1, sticky="nsew", padx=(6, 0))

    def _build_catalog_card(self, parent: ttk.Frame) -> ttk.LabelFrame:
        card = ttk.LabelFrame(parent, text="Source Catalog", padding=12)

        self.catalog_vars: dict[str, tk.StringVar] = {}
        stats_row = ttk.Frame(card, style="Card.TFrame")
        stats_row.pack(side="top", fill="x")
        for i, kind in enumerate(("video", "short", "stream", "total")):
            cell = ttk.Frame(stats_row, style="Card.TFrame")
            cell.grid(row=0, column=i, sticky="nsew", padx=10)
            stats_row.columnconfigure(i, weight=1)
            var = tk.StringVar(value="—")
            self.catalog_vars[kind] = var
            ttk.Label(cell, textvariable=var, style="Stat.TLabel").pack(anchor="center")
            label = "Total" if kind == "total" else KIND_LABELS[kind]
            ttk.Label(cell, text=label, style="StatCaption.TLabel").pack(anchor="center")

        self.last_scanned_var = tk.StringVar(value="Never scanned yet")
        ttk.Label(card, textvariable=self.last_scanned_var, style="Muted.TLabel").pack(
            side="top", anchor="w", pady=(10, 0)
        )
        return card

    def _build_progress_card(self, parent: ttk.Frame) -> ttk.LabelFrame:
        card = ttk.LabelFrame(parent, text="Mirroring Progress", padding=12)

        self.uploaded_var = tk.StringVar(value="0 uploaded to destination channel")
        ttk.Label(card, textvariable=self.uploaded_var, style="Stat.TLabel").pack(side="top", anchor="w")

        self.stage_var = tk.StringVar(value="No videos tracked yet -- click Start Mirroring or Scan now to begin.")
        ttk.Label(card, textvariable=self.stage_var, justify="left", style="Muted.TLabel").pack(
            side="top", anchor="w", pady=(10, 0)
        )
        return card

    def _configure_logging(self) -> None:
        handler = TextHandler(self.log_widget)
        handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%H:%M:%S"))
        root = logging.getLogger()
        root.setLevel(logging.INFO)
        root.addHandler(handler)

    # ----------------------------------------------------------- profiles

    def _populate_profiles(self, select: str | None = None) -> None:
        names = list_profiles()
        self.profile_combo.configure(values=names)
        if select and select in names:
            self.profile_var.set(select)
        elif names:
            self.profile_var.set(names[0])
        else:
            self.profile_var.set("")

    def _on_profile_selected(self, _event=None) -> None:
        name = self.profile_var.get()
        if name and name != self.profile_name:
            self._load_profile(name)

    def _load_profile(self, name: str) -> None:
        self.profile_name = name
        set_last_profile_name(name)

        if not profile_is_configured(name):
            self.cfg = None
            self._refresh_all()
            self.after(150, lambda n=name: self._maybe_open_wizard_for(n))
            return

        try:
            self.cfg = Config.load(profile_config_path(name))
        except Exception as exc:
            self.cfg = None
            messagebox.showerror("Configuration needed", str(exc))
            self.after(150, lambda n=name: self._maybe_open_wizard_for(n))
            return

        self._refresh_all()

    def _maybe_open_wizard_for(self, name: str) -> None:
        """Only opens Setup if the user hasn't since switched to a
        different profile while this delayed callback was pending."""
        if self.profile_name == name:
            self._open_wizard()

    def _new_profile(self) -> None:
        name = simpledialog.askstring(
            "New profile",
            "Name this profile (e.g. the channel pair it mirrors):",
            parent=self,
        )
        if not name:
            return
        actual = create_profile(name)
        self._populate_profiles(select=actual)
        self._load_profile(actual)

    def _rename_profile(self) -> None:
        if not self.profile_name:
            return
        new_name = simpledialog.askstring(
            "Rename profile", "New name:", initialvalue=self.profile_name, parent=self
        )
        if not new_name or new_name == self.profile_name:
            return
        try:
            actual = rename_profile(self.profile_name, new_name)
        except ValueError as exc:
            messagebox.showerror("Rename failed", str(exc))
            return
        self.profile_name = actual
        self._populate_profiles(select=actual)
        self._refresh_all()

    def _delete_profile(self) -> None:
        if not self.profile_name:
            return
        if not messagebox.askyesno(
            "Delete profile",
            f"Delete profile '{self.profile_name}'?\n\n"
            "This permanently removes its saved channels, Terabox accounts, OAuth "
            "tokens, and download history. This cannot be undone.",
        ):
            return
        delete_profile(self.profile_name)
        names = list_profiles()
        if not names:
            names = [create_profile("Default")]
        self._populate_profiles(select=names[0])
        self._load_profile(self.profile_var.get())

    def _set_profile_controls_state(self, state: str) -> None:
        self.profile_combo.configure(state="readonly" if state == "normal" else "disabled")
        self.new_profile_btn.configure(state=state)
        self.rename_profile_btn.configure(state=state)
        self.delete_profile_btn.configure(state=state)

    # ------------------------------------------------------------- wizard

    def _open_wizard(self) -> None:
        if not self.profile_name:
            return
        SetupWizard(
            self,
            config_path=profile_config_path(self.profile_name),
            profile_name=self.profile_name,
            on_saved=lambda: self._load_profile(self.profile_name),
        )

    # -------------------------------------------------------------- stats

    def _refresh_all(self) -> None:
        if self.cfg is None:
            self.status_var.set("No profile configured yet -- use Settings... to get started.")
            self.last_scanned_var.set("Never scanned yet")
            for var in self.catalog_vars.values():
                var.set("—")
            self.uploaded_var.set("0 uploaded to destination channel")
            self.stage_var.set("No videos tracked yet -- click Start Mirroring or Scan now to begin.")
            return

        state = StateStore(self.cfg.paths.state_db)
        try:
            counts = state.status_counts()
            snapshot = state.get_catalog_snapshot()
            uploaded = state.uploaded_count()
        finally:
            state.close()

        if not counts:
            self.status_var.set("No videos tracked yet -- click Start Mirroring or Scan now to begin.")
        else:
            self.status_var.set(", ".join(f"{k}: {v}" for k, v in counts.items()))

        if snapshot:
            for kind, var in self.catalog_vars.items():
                if kind == "total":
                    var.set(str(snapshot.total))
                else:
                    var.set(str(snapshot.counts.get(kind, 0)))
            when = datetime.datetime.fromtimestamp(snapshot.scanned_at).strftime("%Y-%m-%d %H:%M")
            self.last_scanned_var.set(f"Last scanned: {when}")
        else:
            for var in self.catalog_vars.values():
                var.set("—")
            self.last_scanned_var.set("Never scanned yet -- click Scan now.")

        stage_prefix = ""
        if self.cfg.youtube_upload_enabled:
            self.uploaded_var.set(f"{uploaded} uploaded to destination channel")
        else:
            self.uploaded_var.set("Download + Terabox only")
            stage_prefix = "YouTube upload disabled for this profile.\n"
        if counts:
            self.stage_var.set(stage_prefix + "By stage:\n" + "\n".join(f"  {k}: {v}" for k, v in counts.items()))
        else:
            self.stage_var.set("No videos tracked yet -- click Start Mirroring or Scan now to begin.")

    def _scan_now(self) -> None:
        if self.cfg is None:
            messagebox.showinfo("No profile configured", "Use Settings... to configure this profile first.")
            return
        cfg = self.cfg
        self.scan_btn.configure(state="disabled")

        def work():
            state = StateStore(cfg.paths.state_db)
            try:
                added = discover_new_videos(cfg, state)
                logging.getLogger(__name__).info("Scan complete: %d new video(s) found", added)
            except Exception:
                logging.getLogger(__name__).exception("Scan failed")
            finally:
                state.close()
                self.after(0, self._on_scan_done)

        threading.Thread(target=work, daemon=True).start()

    def _on_scan_done(self) -> None:
        self.scan_btn.configure(state="normal")
        self._refresh_all()

    # -------------------------------------------------------------- run

    def _start(self) -> None:
        if self.worker and self.worker.is_alive():
            return
        if self.cfg is None:
            messagebox.showinfo("No profile configured", "Use Settings... to configure this profile first.")
            self._open_wizard()
            return
        cfg = self.cfg

        self.stop_event = threading.Event()
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self._set_profile_controls_state("disabled")

        def work():
            state = StateStore(cfg.paths.state_db)
            try:
                run_forever(
                    cfg, state, stop_event=self.stop_event, request_new_terabox_account=self._prompt_terabox_account
                )
            except Exception:
                logging.getLogger(__name__).exception("Pipeline stopped due to an error")
            finally:
                state.close()
                self.after(0, self._on_worker_done)

        self.worker = threading.Thread(target=work, daemon=True)
        self.worker.start()

    def _prompt_terabox_account(self) -> tuple[str, str] | None:
        """Called from the background pipeline thread when every Terabox
        account is full. Hands off to the Tk main thread to show a modal
        dialog (Tkinter widgets must be created/used on the main thread),
        then blocks the calling thread until the user responds.
        """
        done = threading.Event()
        result: dict = {}

        def show_dialog():
            dialog = TeraboxAccountDialog(self)
            self.wait_window(dialog)
            result["value"] = dialog.result
            done.set()

        self.after(0, show_dialog)
        done.wait()
        return result.get("value")

    def _stop(self) -> None:
        if self.stop_event:
            self.stop_event.set()
        self.stop_btn.configure(state="disabled")

    def _on_worker_done(self) -> None:
        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        self._set_profile_controls_state("normal")
        self._refresh_all()

    def _install_browser(self) -> None:
        def work():
            logging.getLogger(__name__).info("Installing Terabox browser components (Playwright/Chromium)...")
            try:
                code = install_chromium()
                if code == 0:
                    logging.getLogger(__name__).info("Browser components installed.")
                else:
                    logging.getLogger(__name__).error("Browser install exited with code %d", code)
            except Exception as exc:
                logging.getLogger(__name__).error("Failed to install browser components: %s", exc)

        threading.Thread(target=work, daemon=True).start()

    def _open_guide(self) -> None:
        path = guide_pdf_path()
        if not path:
            messagebox.showerror(
                "User Guide not found",
                "The bundled user guide PDF could not be located. It should ship "
                "alongside the app -- try reinstalling if this persists.",
            )
            return
        try:
            if sys.platform == "win32":
                os.startfile(path)  # noqa: S606 -- opening our own bundled PDF, not user input
            elif sys.platform == "darwin":
                subprocess.Popen(["open", path])
            else:
                subprocess.Popen(["xdg-open", path])
        except Exception as exc:
            messagebox.showerror("Could not open User Guide", str(exc))

    def _on_close(self) -> None:
        if self.worker and self.worker.is_alive():
            if not messagebox.askyesno("Quit", "Mirroring is still running. Stop and quit?"):
                return
            self._stop()
        self.destroy()


def run_gui() -> None:
    App().mainloop()
