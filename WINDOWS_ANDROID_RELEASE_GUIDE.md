# Windows and Android Release Guide

How a Windows installer and an Android APK are actually built and
shipped, from `.github/workflows/build-windows.yml`,
`.github/workflows/build-android.yml`, `backend/setup_app.py` and
`backend/desktop_app.py`. Both builds run on GitHub's own CI runners —
this project's own Linux dev environment can do neither (PyInstaller
doesn't cross-compile for Windows; there is no Android SDK/Gradle
install here).

## 1. Triggering a build

Both workflows support the same two triggers:

- **Push a tag** like `v1.1.0` — also publishes a GitHub Release with
  the built artifact attached, so anyone can download it straight from
  the repo's Releases page.
- **Run manually** — Actions tab → the workflow → "Run workflow", on
  any branch, any time. The build is attached to that run as a
  downloadable artifact (Actions → that run → Artifacts) even without a
  tag or a Release.

```
gh api -X POST repos/<owner>/<repo>/actions/workflows/build-windows.yml/dispatches -f ref=main
gh api -X POST repos/<owner>/<repo>/actions/workflows/build-android.yml/dispatches -f ref=main
```

**Which branch to build from genuinely doesn't matter for Windows:**
`desktop_app.py` is a thin launcher with no bundled application logic
at all — it opens a browser window pointed at the one shared cloud URL
(`CLOUD_URL` in `desktop_app.py`). Building it from any branch produces
a functionally identical artifact, since none of this project's own
frontend/backend code is bundled into it. The Android build is the
opposite: it bundles the actual frontend (`npm run build` +
`npx cap sync android`), so the branch choice there determines exactly
what ships.

## 2. Windows: what actually gets built

Two `.exe` files, both via PyInstaller `--onefile`:

- **`PushkarIrrigation.exe`** — the actual app launcher
  (`backend/desktop_app.py`). Opens a dedicated browser window (Edge or
  Chrome's `--app=` flag, no address bar, with its own
  `--user-data-dir` so it never hijacks an already-open browser window
  or gets hijacked by one) pointed at the deployed cloud backend. This
  is also its own uninstaller (`--uninstall`), invoked by Windows'
  "Apps & Features" via the registry key `setup_app.py` wrote at
  install time.
- **`Pushkar-Irrigation-Setup.exe`** — the installer
  (`backend/setup_app.py`), which embeds the launcher above
  (`--add-binary`). A small Tkinter wizard: welcome → terms → install
  (copies the exe + icon, creates Start Menu and Desktop shortcuts,
  registers the uninstall entry) → finish. Supports `--silent` for a
  no-prompt install-and-launch, used by CI's own smoke test and
  reusable for any scripted fleet rollout. **Only the installer is
  published** to end users — the bare launcher exe exists only because
  the installer embeds it; handing a customer both files invites the
  exact "which one do I run" confusion the installer was built to
  prevent.

CI also does one real end-to-end check beyond "did it compile": it
confirms the live deployed cloud backend is actually reachable over the
runner's own (real) internet connection — the one place in this
project a genuine live-network check against the production URL can
run at all.

**Local storage persists across launches.** The browser profile
directory (`%LOCALAPPDATA%\PushkarIrrigation\browser-profile`) is a
fixed, reused path, not a temp directory recreated each run — confirmed
by reading `_open_app_window`'s own `profile_dir` construction, despite
an older comment nearby calling it "disposable" (true only in the sense
that losing it costs nothing important, since all real data lives in
the cloud database — not that it's wiped on exit). This is what makes
the offline read-cache and write-outbox (`OFFLINE_SYNC_GUIDE.md`)
actually work on the Windows build, not just in a browser tab during
development.

## 3. Android: what actually gets built, and the signing decision

A **debug-signed APK** (`./gradlew assembleDebug`), deliberately — not
a gap, a decision already made and reconfirmed in Phase 6 rather than
silently changed: a real release-signing keystore is a one-way
commitment (whoever holds it is the only one who can ever publish an
update under the same app identity again; lose or leak it and every
future update breaks continuity for anyone who installed the old one),
and generating/distributing through the Play Store also costs a
developer account. Sideloading a debug APK installs and runs identically
to a signed one; the only visible difference is Android's one-time
"install from this source" warning.

A **stable debug key is committed to the repo on purpose**
(`frontend/android/debug.keystore`, copied to `~/.android/debug.keystore`
before the build) — without it, every fresh CI runner would generate
its own random debug key, and Android treats two APKs of the same app
signed differently as unrelated packages: installing a newer build over
an older one would fail outright ("package conflicts with an existing
package") instead of updating cleanly. This is **not** a production
release key — it's specifically the opposite, a shared, low-stakes key
that only needs to stay consistent across builds, never kept secret.

**Should this change in future:** generating a real release keystore,
or wiring in one the business already owns, needs an explicit decision
by whoever owns this project's distribution — not something to infer
from the roadmap text alone. See `TEST_REPORT.md` §12 for exactly how
and when this was last asked and answered.

CI's own smoke test unzips the built APK and confirms both a real
`AndroidManifest.xml` and this build's own freshly-built web assets are
actually inside it (not a stale/leftover Capacitor template artifact)
before publishing anything.

## 4. What release notes should say (the Android Release's own template)

The Android workflow's GitHub Release body already explains the
practical "how do I install this" story to a non-technical shop owner —
download the APK, allow "install from this source" once, sign in with
the same credentials used on the desktop app, and farmers/quotations/
stock are already shared, no setup needed. Keep that framing for any
future release notes rather than defaulting to a generic changelog.

## 5. What this project cannot verify from here

No Windows machine and no Android device/emulator exist in this
project's own development environment. CI's Windows runner proves the
installer *builds* and that the live cloud backend is reachable from a
real Windows machine's network — it does not prove the installer
behaves correctly across different Windows versions, through an actual
upgrade-over-an-existing-install, or that an antivirus/SmartScreen
doesn't flag an unsigned/unnotarized `.exe` on a real user's machine.
Equally, CI's Android build proves the APK is a complete, valid
package — it does not prove installation/upgrade/data-preservation
behaviour on a real phone, battery/background behaviour, or how it
looks on a specific real device's screen. Treat any claim about
real-device behaviour in this project's history as unverified unless a
specific document says otherwise.
