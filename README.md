# channel-mirror

> Shipping this to an end user? Give them `Channel Mirror - User Guide.pdf`
> alongside the installer -- it covers features, limitations, and full
> setup/usage instructions without needing this README or a command line.
> Regenerate it after behavior changes with `python packaging/generate_guide.py`
> (requires `pip install fpdf2 pillow`, build-time only).

**Contents:** [What it does](#channel-mirror) -- [Profiles](#profiles----mirroring-more-than-one-channel-pair) --
[Download-only mode](#download-only-mode----skip-the-second-youtube-channel) --
[Dashboard](#the-dashboard) -- [Requirements](#requirements) --
[Install (Windows)](#install-windows----no-python-required) --
[Install (source / macOS / Linux)](#install-macos--linux-or-any-platform-run-from-source) --
[Building the Windows .exe and installer](#building-the-windows-exe-and-installer) --
[Building for macOS / Linux](#building-for-macos--linux) --
[Notes and limitations](#notes-and-limitations)

Mirrors every video, short, and past livestream from one YouTube channel you
own onto a second YouTube channel you own, and backs each file up to a
Terabox account along the way. Designed to be stopped and restarted at any
time -- it remembers exactly where it left off, and periodically checks the
source channel for new uploads once it's caught up.

For each video, in order:

1. Download the video + thumbnail + description from the source channel
2. Upload it to the destination channel (optional -- see
   [Download-only mode](#download-only-mode----skip-the-second-youtube-channel) below)
3. Upload it to Terabox -- if the current account is full, it's marked full
   and rotates to the next account on file, asking you for a brand new free
   Terabox account if none are left (a dialog in the GUI, a terminal prompt
   in CLI mode); declining just skips Terabox for that one video
4. Delete the local copy
5. Move to the next video

## Profiles -- mirroring more than one channel pair

Channel Mirror remembers multiple independent **profiles**, each with its own
source/destination channels, Terabox accounts, and YouTube OAuth credentials
-- so you can mirror several unrelated channel pairs from one install without
them interfering with each other. Switch profiles from the dropdown at the
top of the GUI, or pass `-p NAME` / `--profile NAME` on the command line
(`channel-mirror profiles` lists what's saved). Each profile's config,
progress database, and scratch files live under their own subfolder of
`%APPDATA%\ChannelMirror\profiles\<name>\` -- nothing is shared between
profiles unless you point two of them at the same absolute file path.

Upgrading from a version of this app that predates profiles migrates your
existing single config automatically into a profile named "Default" the
first time it runs -- no action needed.

## Download-only mode -- skip the second YouTube channel

Untick **"Also upload to a second YouTube channel"** in Setup (or set
`youtube_upload_enabled: false` in `config.yaml`) to use Channel Mirror as a
pure downloader + Terabox backup tool, with no destination channel at all:

- Each video is downloaded, backed up to Terabox, then deleted locally --
  the upload-to-destination-channel step is skipped entirely.
- **No YouTube Data API upload quota limit applies in this mode.** The
  ~6-uploads/day cap exists because each upload to a destination channel
  costs 1,600 of your daily 10,000 quota units -- if nothing is ever
  uploaded to YouTube, that limit never comes into play, and videos are
  downloaded and backed up one after another as fast as your connection and
  Terabox allow.
- `dest_channel_id` and the OAuth client secret JSON are not needed in this
  mode (the Setup form greys them out once you untick the box), and the app
  never opens a Google sign-in window.
- You still need at least one of "upload to YouTube" or "back up to
  Terabox" enabled -- otherwise a downloaded video would just get deleted
  with nothing to show for it, so Channel Mirror won't let you disable both.
- This is a per-profile setting, so you can run one profile in normal
  mirror-to-YouTube mode and another in download-only mode side by side.

## The dashboard

Selecting a profile (in the GUI, or running `status` on the command line)
shows what it knows about that channel pair:

- **Source catalog** -- how many videos, Shorts, and livestreams the source
  channel has, and when that count was last taken. Updated every time the
  source channel is scanned (clicking **Scan now**, starting mirroring, or
  running `channel-mirror scan` / `channel-mirror run`).
- **Uploaded to destination channel** -- how many videos have actually made
  it onto the destination channel so far, plus a breakdown of how many are
  in each pipeline stage (downloaded, uploaded, backed up to Terabox, etc.).
  In [download-only mode](#download-only-mode----skip-the-second-youtube-channel)
  this instead shows "Download + Terabox only", since there's no destination
  channel to upload to.

## Requirements

- A Google Cloud project with the YouTube Data API v3 enabled, and an OAuth
  client ID (Desktop app type). The Google account you authenticate with
  must be a manager/owner of the **destination** channel. (Free, but you
  need to create this yourself in Google Cloud Console -- no installer can
  do it for you.) **Not needed** if you're using
  [download-only mode](#download-only-mode----skip-the-second-youtube-channel).
- A Terabox account (the free tier's storage is small, so the app will ask
  you to add more free accounts over time as each one fills up -- see
  below).

## Install (Windows -- no Python required)

1. Build the installer (see [Building the Windows .exe and installer](#building-the-windows-exe-and-installer)
   below), or get `ChannelMirror-Setup.exe` from wherever it was shared with you.
2. Run it. It installs to Program Files, adds Start Menu/Desktop shortcuts,
   and optionally downloads the Terabox browser component (~150 MB).
3. On first launch, a **Setup** window asks for your source/destination
   channel info, your OAuth client secret JSON file, and your Terabox
   login, and saves them as a profile under
   `%APPDATA%\ChannelMirror\profiles\` -- no text editor needed. It includes
   clickable links straight to Google Cloud Console and Terabox sign-up,
   plus a YouTube search for a video walkthrough, for anyone doing this for
   the first time. Untick **"Also upload to a second YouTube channel"** if
   you only want to download and back up to Terabox -- this skips the
   Google Cloud / OAuth setup entirely (see
   [Download-only mode](#download-only-mode----skip-the-second-youtube-channel)).
4. Click **Start Mirroring**. A log pane (under the **Activity Log** tab)
   shows progress; **Stop** pauses between videos (it won't cut off an
   in-progress upload). **Settings...** reopens the setup form to change
   anything later. The **Dashboard** tab shows the source channel's catalog
   size and how many videos have made it to the destination channel so far.
   Use the **Profile** dropdown at the top (**New...**) to add another
   channel pair without losing this one's settings.

## Install (macOS / Linux, or any platform: run from source)

```bash
pip install -r requirements.txt
playwright install chromium
python main.py          # launches the same GUI as the Windows installer
```

Or use the CLI directly instead of the GUI -- useful for servers, scheduled
tasks, or scripting. With no `--profile`, it uses (and creates, on first run)
a profile named "Default":

```bash
python main.py run      # creates profiles/Default/ if needed; edit its config.yaml, then re-run
python main.py status   # show the source catalog size, upload count, and per-stage breakdown
python main.py scan     # just refresh the queue with new uploads, don't process
python main.py profiles # list saved profiles
```

To mirror more than one channel pair from the CLI, pass `-p NAME` /
`--profile NAME` before the subcommand (each name gets its own
`profiles/<name>/config.yaml` under the per-user app data directory):

```bash
python main.py -p "Cooking Channel" run
python main.py -p "Gaming Channel" run
```

`-c PATH` / `--config PATH` bypasses the profile system entirely and points
straight at a specific `config.yaml` (e.g. `cp config.example.yaml
my-config.yaml`, edit it, then `python main.py -c my-config.yaml run`).

Set `youtube_upload_enabled: false` in a profile's `config.yaml` to run it in
[download-only mode](#download-only-mode----skip-the-second-youtube-channel)
from the CLI -- `dest_channel_id` and the OAuth fields can then be left blank.

Re-running `python main.py run` after stopping it (Ctrl+C, a crash, a reboot,
clicking Stop in the GUI) picks up exactly where it left off -- in-progress
videos resume from their last completed step rather than re-downloading or
re-uploading from scratch. Progress is stored in a local SQLite database
under the per-user app data directory; delete it only if you want to start
over from scratch.

## Building the Windows .exe and installer

There are two separate outputs, built in order:

1. **`dist\ChannelMirror.exe`** -- the actual app, a single self-contained
   executable built by PyInstaller. Nothing else is required to run it.
2. **`packaging\output\ChannelMirror-Setup.exe`** -- a proper installer
   (built from #1) that adds Start Menu/Desktop shortcuts and an uninstaller,
   built by Inno Setup. This is what you'd hand to an end user.

Both `dist/`, `build/`, and `packaging/output/` are in `.gitignore` --
these are build artifacts, not source, so they won't show up after a
`git clone`. Attach the finished installer to a GitHub Release instead of
committing it to the repo.

### Prerequisites (one-time)

- **Python 3.10+** for Windows, from [python.org](https://www.python.org/downloads/windows/)
  or the Microsoft Store. Confirm it's on PATH: `python --version`.
- **Inno Setup** (only needed for step 2, the installer) -- download and run
  the installer from [jrsoftware.org/isdl.php](https://jrsoftware.org/isdl.php).
  The default install location is `C:\Program Files (x86)\Inno Setup 6\`.

### Step 1 -- build `dist\ChannelMirror.exe`

Open PowerShell in the project root (the folder with `main.py`) and run:

```powershell
python -m pip install -r requirements.txt pyinstaller
python -m PyInstaller --noconfirm --clean packaging/ChannelMirror.spec
```

(`packaging\build_windows.ps1` runs that same PyInstaller command for you,
if you'd rather just run `.\packaging\build_windows.ps1`.)

This takes a minute or two and prints a lot of `INFO:` lines -- that's
normal. When it finishes, you'll have `dist\ChannelMirror.exe` (~80 MB; it
bundles Python and every dependency, so end users don't install anything
separately). Double-click it to sanity-check that it launches before moving
on to step 2.

> **Tip:** if you have more than one Python installed, `python -m pip install
> ...` guarantees packages install for the *same* interpreter that
> `python -m PyInstaller` will run with. Plain `pip install ...` can silently
> install into a different Python than `python` resolves to.
>
> You may see warnings like `The script pyinstaller.exe is installed in
> ...\Scripts which is not on PATH` -- harmless here, since the build invokes
> PyInstaller as `python -m PyInstaller` rather than relying on PATH.

### Step 2 -- build `ChannelMirror-Setup.exe` (the installer)

With `dist\ChannelMirror.exe` already built, compile the Inno Setup script.
Either open `packaging\windows_installer.iss` in the Inno Setup IDE and
click **Compile**, or run it headlessly from PowerShell:

```powershell
& "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" packaging\windows_installer.iss
```

(Adjust the path if you installed Inno Setup somewhere else, or to
`ISCC.exe` directly if you added it to PATH during install.) This produces
`packaging\output\ChannelMirror-Setup.exe` -- the file to actually distribute.
Running it installs to Program Files, adds Start Menu/Desktop shortcuts, and
optionally fetches the Terabox browser component.

### Rebuilding after code changes

Re-run both steps above. PyInstaller's `--clean` flag (already in the
command above) avoids stale-cache issues, so a plain rebuild is normally all
you need -- no need to delete `dist/`/`build/` by hand first.

### The app icon

`icon.ico` (used by both the exe and the installer) is generated from
`icon.svg`. If you edit the SVG, regenerate it with:

```bash
pip install cairosvg pillow   # build-time only, not a runtime dependency
python packaging/generate_icon.py
```

## Building for macOS / Linux

PyInstaller doesn't cross-compile -- a working macOS build must actually run
on a Mac, and a Linux build on Linux. From the matching OS:

```bash
pip install -r requirements.txt pyinstaller
./packaging/build_macos.sh   # macOS -> dist/ChannelMirror.app
./packaging/build_linux.sh   # Linux -> dist/ChannelMirror
```

These produce a working binary but not a polished native installer (no
.dmg/.pkg or .deb/AppImage) -- see the comments in each script for
distribution notes and OS-specific gotchas (Gatekeeper signing on macOS,
the `python3-tk` system package on Linux).

## Notes and limitations

- **YouTube API quota**: Google's default daily quota is 10,000 units, and
  each video upload costs 1,600, so a stock API key supports roughly 6
  uploads/day -- for a channel with ~1,000 videos that's several months of
  calendar time. `python main.py run` handles this automatically: when it
  hits `quotaExceeded`, it sleeps until the next reset (midnight Pacific)
  and resumes the same video, so it's safe to leave running continuously
  (e.g. as a scheduled task / systemd service) rather than something you
  need to babysit or manually rate-limit. Request a quota increase in
  Google Cloud Console if 6/day is too slow for your use case, or switch to
  [download-only mode](#download-only-mode----skip-the-second-youtube-channel)
  if you don't need a destination channel at all -- that mode has no upload
  quota to wait on, since nothing is uploaded to YouTube.
- **OAuth token expiry**: while your Google Cloud OAuth client is in
  "Testing" publishing status (the default until you complete Google's app
  verification), refresh tokens expire after 7 days. That's unrelated to
  API quota -- a months-long unattended run will need re-authentication
  (rerun `python main.py run`, a browser window opens) about once a week
  unless you publish the OAuth app to Production, which for the upload
  scope requires going through Google's verification process.
- **Duplicate-content policy**: YouTube can flag a channel whose videos are
  mostly republished from elsewhere (limited monetization/distribution)
  under its reused-content policy, independent of how fast you upload --
  uploading slowly doesn't avoid this, since it's about content similarity,
  not pacing.
- **Terabox automation**: Terabox's free tier has no public upload API, so
  this drives the actual web UI with a headless browser (Playwright). If
  Terabox changes its site layout, the upload step in
  `mirror/terabox_uploader.py` may need its CSS selectors updated. A login
  or automation error (as opposed to the account actually being full) just
  skips Terabox for that one video without burning the account or crashing
  the pipeline -- only "out of space" triggers the full/rotate-accounts flow.
- **Multiple Terabox accounts**: accounts live in `terabox.accounts` in
  `config.yaml`, each with a `full` flag the app manages automatically.
  You only ever need to provide the first one (via Setup); additional
  accounts get appended as you're prompted for them.
- Use `upload_privacy: private` in `config.yaml` while you trust the
  pipeline, then switch to `unlisted`/`public`.
