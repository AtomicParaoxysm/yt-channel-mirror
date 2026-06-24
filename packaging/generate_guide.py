"""Generates the end-user PDF guide (Channel-Mirror-User-Guide.pdf).

Requires `pip install fpdf2 pillow` -- build-time only, not a runtime
dependency. Run after changing app behavior so the guide stays accurate:

    python packaging/generate_guide.py
"""

from pathlib import Path

from fpdf import FPDF, XPos, YPos

ROOT = Path(__file__).resolve().parent.parent
ICON_PNG = Path(__file__).resolve().parent / "icon_256.png"
OUTPUT = ROOT / "Channel Mirror - User Guide.pdf"

NAVY = (24, 41, 71)
ACCENT = (26, 115, 232)
GRAY = (90, 90, 90)
LIGHT_BG = (243, 246, 250)


class Guide(FPDF):
    def header(self):
        if self.page_no() == 1:
            return
        self.set_font("Helvetica", "", 8)
        self.set_text_color(*GRAY)
        self.set_y(10)
        self.cell(0, 5, "Channel Mirror -- User Guide", align="L")
        self.set_y(10)
        self.cell(0, 5, str(self.page_no()), align="R")
        self.ln(8)
        self.set_draw_color(220, 220, 220)
        self.line(15, 18, 195, 18)
        self.set_y(24)

    def footer(self):
        pass

    def h1(self, text):
        self.add_page()
        self.set_font("Helvetica", "B", 20)
        self.set_text_color(*NAVY)
        self.cell(0, 12, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_draw_color(*ACCENT)
        self.set_line_width(0.8)
        self.line(15, self.get_y() + 1, 60, self.get_y() + 1)
        self.ln(8)
        self.set_text_color(0, 0, 0)

    def h2(self, text):
        if self.get_y() > 250:
            self.add_page()
        self.ln(2)
        self.set_font("Helvetica", "B", 13)
        self.set_text_color(*ACCENT)
        self.cell(0, 8, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_text_color(0, 0, 0)
        self.ln(1)

    def body(self, text):
        self.set_font("Helvetica", "", 10.5)
        self.set_text_color(20, 20, 20)
        self.multi_cell(0, 5.6, text)
        self.ln(1)

    def bullet(self, text, indent=4):
        self.set_font("Helvetica", "", 10.5)
        self.set_text_color(20, 20, 20)
        x = self.get_x()
        self.set_x(x + indent)
        self.cell(4, 5.6, chr(149))
        self.multi_cell(0, 5.6, text)
        self.set_x(x)

    def numbered(self, n, text):
        self.set_font("Helvetica", "B", 10.5)
        self.set_text_color(*ACCENT)
        x = self.get_x()
        self.cell(7, 5.6, f"{n}.")
        self.set_font("Helvetica", "", 10.5)
        self.set_text_color(20, 20, 20)
        self.multi_cell(0, 5.6, text)
        self.set_x(x)
        self.ln(1)

    def callout(self, label, text, color=ACCENT):
        self.ln(1)
        y0 = self.get_y()
        self.set_fill_color(*LIGHT_BG)
        self.set_font("Helvetica", "B", 9.5)
        self.set_text_color(*color)
        start_x = self.get_x()
        self.multi_cell(0, 6, f"{label}: {text}", fill=True)
        self.set_text_color(0, 0, 0)
        self.ln(2)


pdf = Guide()
pdf.set_auto_page_break(auto=True, margin=20)
pdf.set_margins(15, 15, 15)

# ---------------------------------------------------------------- Title page
pdf.add_page()
pdf.set_y(70)
if ICON_PNG.exists():
    pdf.image(str(ICON_PNG), x=(210 - 35) / 2, y=40, w=35, h=35)
pdf.set_font("Helvetica", "B", 28)
pdf.set_text_color(*NAVY)
pdf.cell(0, 14, "Channel Mirror", align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
pdf.set_font("Helvetica", "", 14)
pdf.set_text_color(*GRAY)
pdf.cell(0, 10, "User Guide", align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
pdf.ln(6)
pdf.set_font("Helvetica", "", 11)
pdf.set_text_color(40, 40, 40)
pdf.set_x(35)
pdf.multi_cell(
    140,
    6,
    "Mirrors every video, short, and past livestream from one YouTube "
    "channel you own onto a second channel you own, and backs each one up "
    "to Terabox along the way -- automatically, resumably, and without "
    "needing to touch a command line.",
    align="C",
)
pdf.set_y(260)
pdf.set_font("Helvetica", "", 9)
pdf.set_text_color(*GRAY)
pdf.cell(0, 5, "Version 1.2", align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

# ---------------------------------------------------------------- Overview
pdf.h1("Overview")
pdf.body(
    "Channel Mirror automates a repeating chore: keeping a second YouTube channel "
    "(a backup, an archive, a re-encoded mirror, whatever you use it for) in sync "
    "with everything published on a first channel, while also keeping an "
    "off-site copy of each video on Terabox cloud storage."
)
pdf.body("For every video, short, and past livestream on the source channel, in order, it will:")
pdf.numbered(1, "Download the video, its thumbnail, and its description.")
pdf.numbered(2, "Upload it to your destination YouTube channel (optional -- see Download-only mode below).")
pdf.numbered(3, "Upload a copy to Terabox -- rotating to a new free account automatically if the current one fills up.")
pdf.numbered(4, "Delete the local copy to free disk space.")
pdf.numbered(5, "Move on to the next video.")
pdf.body(
    "It remembers exactly which videos it has already handled, so you can stop it "
    "and start it again at any time -- a reboot, a closed laptop lid, or clicking "
    "Stop on purpose -- without redoing work or re-uploading duplicates. Once it's "
    "caught up on the whole back catalog, it periodically checks the source "
    "channel for anything newly published and picks that up too."
)

# ---------------------------------------------------------------- Features
pdf.h1("Features")

pdf.h2("Full catalog mirroring")
pdf.bullet("Covers regular uploads, Shorts, and past livestream recordings -- not just the main videos tab.")
pdf.bullet("Processes oldest-first or newest-first, your choice.")
pdf.bullet("Carries over the title, description, and thumbnail to the destination channel.")

pdf.h2("Resumable by design")
pdf.bullet("Progress is tracked per video, per pipeline stage (downloaded / uploaded / backed up / done) in a local database.")
pdf.bullet("Restarting the app picks up the current video from its last completed step, not from scratch.")
pdf.bullet("Once caught up, it automatically rescans the source channel for new uploads on every run.")

pdf.h2("Automatic Terabox account rotation")
pdf.bullet("Free Terabox accounts have limited storage, so one account will eventually fill up.")
pdf.bullet("When that happens, Channel Mirror marks it full and asks you for a new free account -- a dialog box in the app, no file editing required.")
pdf.bullet("Decline, and it simply skips the Terabox backup for that one video and keeps mirroring to YouTube regardless.")

pdf.h2("No command line required")
pdf.bullet("A Setup wizard collects your channel links, Google OAuth credentials, and Terabox login, and writes the configuration for you.")
pdf.bullet("Direct links to the Google Cloud Console page and the Terabox sign-up page are built into the wizard.")
pdf.bullet("A simple dashboard: Start, Stop, Settings, Scan now, Refresh, and an Activity Log tab showing a live log of what's happening.")

pdf.h2("Profiles -- mirror more than one channel pair")
pdf.bullet("Each profile remembers its own source/destination channels, Terabox accounts, and Google OAuth credentials, completely separately from any other profile.")
pdf.bullet("Switch between profiles from the dropdown at the top of the dashboard, or create a new one any time with New...")
pdf.bullet("Useful if you mirror more than one unrelated channel pair -- nothing about one profile affects another.")

pdf.h2("Download-only mode -- no destination channel needed")
pdf.bullet("Untick \"Also upload to a second YouTube channel\" in Setup to skip the destination channel entirely -- each video is just downloaded, backed up to Terabox, then deleted locally.")
pdf.bullet("No YouTube Data API upload quota applies in this mode, since nothing is ever uploaded to YouTube -- videos download and back up one after another as fast as your connection and Terabox allow.")
pdf.bullet("The destination channel ID and Google OAuth credentials aren't needed in this mode; the app never opens a Google sign-in window.")
pdf.bullet("This is a per-profile choice, so one profile can mirror to YouTube while another runs download-only.")

pdf.h2("At-a-glance catalog and progress stats")
pdf.bullet("The dashboard shows how many videos, Shorts, and livestreams the source channel has, and when that count was last refreshed.")
pdf.bullet("It also shows how many videos have made it onto the destination channel so far, with a breakdown by pipeline stage.")
pdf.bullet("These numbers are saved per profile and shown immediately when you switch to it -- no need to rescan just to check progress.")

pdf.h2("Handles YouTube's API limits for you")
pdf.bullet("YouTube's free API quota allows roughly 6 uploads per day by default.")
pdf.bullet("When that limit is hit, the app automatically pauses and resumes the next day on its own -- it's safe to just leave it running.")

pdf.h2("Built for power users too")
pdf.bullet("A full command-line interface (run / scan / status) for scripting or scheduled tasks, alongside the graphical app.")
pdf.bullet("Runs on Windows via a one-click installer; macOS and Linux are supported by building from source.")

# ---------------------------------------------------------------- Limitations
pdf.h1("Limitations")
pdf.body(
    "Being upfront about what this tool can't do, or doesn't do automatically, "
    "matters as much as the feature list:"
)

pdf.h2("YouTube upload speed is capped by Google, not by this app")
pdf.body(
    "Google's standard API quota supports about 6 video uploads per day. For a "
    "channel with hundreds or thousands of videos, the initial catch-up can take "
    "weeks or months of calendar time. The app handles this gracefully (it sleeps "
    "and resumes automatically), but it cannot upload faster than Google allows. "
    "A quota increase can be requested from Google Cloud Console if you need to "
    "move faster -- or use Download-only mode (see Features) if you don't need a "
    "destination channel at all, which has no upload quota to wait on."
)

pdf.h2("Your Google sign-in needs renewing every 7 days, by default")
pdf.body(
    "Until your Google Cloud OAuth app goes through Google's verification process, "
    "it stays in \"Testing\" mode, where login sessions expire after 7 days. A "
    "months-long unattended run will need you to sign in again about once a week. "
    "This is a Google policy, not something the app can bypass."
)

pdf.h2("Terabox backup relies on browser automation")
pdf.body(
    "Terabox has no official upload API for free accounts, so this feature drives "
    "Terabox's actual website with an automated browser. If Terabox changes its "
    "website layout, this step may stop working until the app is updated -- it is "
    "the single most fragile part of the system. When it fails, mirroring to your "
    "destination YouTube channel is unaffected; only the Terabox backup for that "
    "video is skipped."
)

pdf.h2("Free Terabox storage is small")
pdf.body(
    "Expect to add new free Terabox accounts repeatedly as each one fills up if "
    "you're backing up a large or growing channel. The app makes this easy (one "
    "dialog box, no manual file editing) but it can't make Terabox's free storage "
    "tier any larger."
)

pdf.h2("Re-publishing content can affect monetization")
pdf.body(
    "YouTube can flag a channel whose videos are mostly republished from "
    "elsewhere under its reused-content policy, which can limit monetization or "
    "visibility on the destination channel -- regardless of how the content got "
    "there or how slowly it's uploaded. This is a YouTube policy consideration, "
    "not a bug."
)

pdf.h2("You provide your own credentials")
pdf.body(
    "The app cannot create a Google Cloud project, a YouTube API key, or a "
    "Terabox account on your behalf -- these require you to sign up directly with "
    "Google and Terabox (both free). The Setup wizard links directly to the right "
    "pages to make this as quick as possible."
)

pdf.h2("Windows has the full installer experience; macOS/Linux do not")
pdf.body(
    "macOS and Linux are supported by building the app from its source code "
    "yourself on that operating system -- there is currently no double-click "
    ".dmg or .deb installer for those platforms."
)

# ---------------------------------------------------------------- How to install
pdf.h1("Installing")
pdf.numbered(1, "Run the installer file you were given (for example, \"ChannelMirror-Setup.exe\").")
pdf.numbered(2, "Follow the install wizard -- the defaults are fine for most people. You can optionally add a desktop shortcut and let it download the Terabox browser component during install (about 150 MB; you can also do this later).")
pdf.numbered(3, "When installation finishes, Channel Mirror launches automatically.")
pdf.callout("Note", "No Python or other software needs to be installed first -- everything required is bundled inside the installer.")

# ---------------------------------------------------------------- First-time setup
pdf.h1("First-Time Setup")
pdf.body(
    "The first time you launch Channel Mirror, a Setup window opens automatically "
    "because the default profile has no configuration yet. Fill in the following:"
)

pdf.h2("1. Channels")
pdf.bullet("Source channel URL -- the channel you want to mirror everything from.")
pdf.bullet("\"Also upload to a second YouTube channel\" -- leave this checked for the normal mirror-to-YouTube setup. Untick it to skip straight to step 3 and run in Download-only mode instead (no destination channel, no Google sign-in, and no YouTube upload quota limit).")
pdf.bullet("Destination channel ID -- the second channel you want everything copied to. Only needed if the box above is checked.")

pdf.h2("2. YouTube OAuth credentials")
pdf.body(
    "Skip this whole section if you unticked \"Also upload to a second YouTube channel\" "
    "in step 1 -- it's not needed for Download-only mode. Otherwise, this lets the app "
    "upload videos to your destination channel on your behalf. You'll need a free "
    "Google Cloud project with a downloaded credentials file:"
)
pdf.numbered(1, "Click the \"Get your OAuth client ID/secret\" link in the Setup window -- it opens Google Cloud Console directly to the right page.")
pdf.numbered(2, "Create an OAuth client ID of type \"Desktop app\", then download the resulting JSON file.")
pdf.numbered(3, "Back in Channel Mirror, click Browse and select that downloaded file.")
pdf.body(
    "New to this entirely? The Setup window also includes a link that searches "
    "YouTube for a video walkthrough, plus a link to Google's own official "
    "written guide."
)
pdf.callout("Important", "Sign in to Google with an account that manages the destination channel, not the source channel, when prompted later.")

pdf.h2("3. Terabox backup (optional, unless using Download-only mode)")
pdf.bullet("Enter the username/email and password for a free Terabox account.")
pdf.bullet("No account yet? Click the \"Sign up free at terabox.com\" link right there in the form.")
pdf.bullet("Don't want a Terabox backup at all? Untick \"Back up each video to Terabox\" and skip this section entirely -- as long as \"Also upload to a second YouTube channel\" in step 1 is checked. At least one of the two must stay on, otherwise a downloaded video would have nowhere to go.")

pdf.h2("4. Options")
pdf.bullet("Upload privacy -- private, unlisted, or public on the destination channel. Private is the safe default while you're getting comfortable with the tool.")
pdf.bullet("Process order -- oldest videos first, or newest first.")
pdf.body("Click Save. The window closes and the main dashboard appears.")

# ---------------------------------------------------------------- Using the app
pdf.h1("Using the App")

pdf.h2("The profile bar")
pdf.bullet("Profile -- switches between saved channel pairs. Each one has its own channels, Terabox accounts, and OAuth credentials.")
pdf.bullet("New... -- creates another profile and opens Setup for it, so you can mirror a second (or third) channel pair without touching the first.")
pdf.bullet("Rename... / Delete... -- manage existing profiles. Deleting a profile permanently removes its saved settings and download history.")

pdf.h2("The dashboard tab")
pdf.bullet("Start Mirroring -- begins working through the queue: download, upload, back up, repeat.")
pdf.bullet("Stop -- finishes whatever step is currently in progress, then pauses before starting the next video. It will not cut off a video mid-upload.")
pdf.bullet("Settings... -- reopens the setup form, pre-filled, to change any of your answers later.")
pdf.bullet("Scan now -- refreshes the source channel's catalog counts immediately, without starting a full mirroring run.")
pdf.bullet("Refresh -- re-reads the saved counts and pipeline progress for the current profile (instant, no internet needed).")
pdf.bullet("Install browser components -- downloads the browser engine Terabox backup relies on. You only need to do this once.")
pdf.bullet("Source Catalog card -- how many videos, Shorts, and livestreams the source channel has, and when that was last checked.")
pdf.bullet("Mirroring Progress card -- how many videos have reached the destination channel so far, plus a breakdown by pipeline stage.")
pdf.body("Switch to the Activity Log tab to see everything the app is doing live, including a clear explanation if something goes wrong.")

pdf.h2("When you'll be asked for a new Terabox account")
pdf.body(
    "If every Terabox account on file is full, a dialog box appears asking for a "
    "new one, with a sign-up link right there. Add one and mirroring continues "
    "automatically; or click \"Skip for now\" to continue mirroring to YouTube "
    "without a Terabox backup for that video."
)

pdf.h2("Signing in with Google")
pdf.body(
    "The first time mirroring actually starts, a browser window opens asking you "
    "to sign in to Google and approve access. This happens once -- after that, "
    "the app remembers your session for about a week at a time (see Limitations)."
)

pdf.h2("For advanced users: the command line")
pdf.body(
    "Everything the dashboard does is also available as command-line commands, "
    "useful for scheduled tasks or servers without a screen:"
)
pdf.bullet("run -- process the queue until caught up.")
pdf.bullet("scan -- just check for new videos without processing anything.")
pdf.bullet("status -- print the source catalog size, upload count, and per-stage breakdown.")
pdf.bullet("profiles -- list saved profiles and which one was used last.")
pdf.bullet("Add -p NAME (or --profile NAME) before any of the above to target a specific profile instead of the last-used one.")

# ---------------------------------------------------------------- FAQ / troubleshooting
pdf.h1("Troubleshooting")

pdf.h2("\"Pipeline stopped due to an error\" mentioning a file path")
pdf.body(
    "Usually means the OAuth credentials file can't be found at the path given in "
    "Settings. Reopen Settings and use Browse to reselect the downloaded JSON file."
)

pdf.h2("It seems stuck / slow")
pdf.body(
    "Most likely it has hit YouTube's daily upload limit and is waiting for the "
    "next day's reset -- this is automatic and expected, not a freeze. Click "
    "Refresh on the dashboard to confirm videos are progressing through stages over time."
)

pdf.h2("Terabox backups keep failing")
pdf.body(
    "Double-check the Terabox username and password in Settings. If they're "
    "correct, Terabox may have changed its website; mirroring to YouTube is "
    "unaffected, and Terabox backups will simply be skipped until this is fixed "
    "in a future update."
)

pdf.h2("I want to start one profile over (keep the others)")
pdf.body(
    "Use Delete... in the profile bar, or click New... and set up a fresh profile "
    "alongside the existing ones -- other profiles are completely unaffected."
)

pdf.h2("I want to start completely over")
pdf.body(
    "Close the app, then delete the Channel Mirror folder under "
    "%APPDATA% (press Win+R, type %APPDATA%\\ChannelMirror, and delete that "
    "folder). This removes every profile. Relaunching the app will treat it as "
    "a first-time install again."
)

pdf.output(str(OUTPUT))
print(f"Wrote {OUTPUT}")
