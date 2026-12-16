# Android Physical Device Acceptance Test Plan — v1.1.0

**Status: PENDING — no physical Android device is available in this
environment.** This document is a test plan with blank evidence fields. CI
build verification (does the APK compile and produce an artifact) is a
separate, already-automated check — see §0 — and must not be confused with
physical-device testing, which requires a real phone/tablet running the
actual APK.

## 0. CI build verification vs. physical device testing (explicitly separate)

| | What it proves | What it does NOT prove |
|---|---|---|
| `build-android.yml` CI (triggered on `v*` tag push or manual dispatch) | The APK compiles, Gradle succeeds, the artifact is produced | Anything about runtime behavior, UI correctness, real device quirks, permissions prompts, battery behavior, or actual data persistence on hardware |
| This document | Real-device behavior | Nothing until each row is actually executed on hardware and filled in |

Before physical testing: confirm which CI-built APK is being installed (the
one built from the exact release commit, not an older one), by checking
the `build-android.yml` run's associated commit SHA in GitHub Actions.

## 1. Test record template

| Field | Value |
|---|---|
| Device model | |
| Android OS version | |
| App version/build (APK) | |
| Tester | |
| Date | |
| Result (PASS/FAIL) | |
| Screenshot(s) | |
| Defects found (if any) | |

## 2. Fresh APK installation

1. Install the APK on a device with no prior installation (or after a full
   uninstall).
2. Confirm installation succeeds and the app's branded splash screen
   appears on first launch (not a blank/white screen — previously a real
   defect in this app, now fixed; confirm no regression).
3. Confirm the login screen renders correctly.

## 3. Upgrade installation and existing data preservation

1. Install the previous release's APK first; log in, create a test farmer
   record, and let it sync.
2. Install the v1.1.0 APK over it (same package, upgrade install, not a
   fresh uninstall/reinstall).
3. Confirm the previous session/local data is preserved (login state if
   applicable, any locally-queued offline data) and the app does not crash
   on first launch post-upgrade.

## 4. Login and permissions

1. Log in with a valid test account.
2. Confirm any Android runtime permission prompts that appear (see §6 for
   camera) are clear and functioning — accepting leads to the feature
   working, denying leads to a graceful fallback rather than a crash.
3. Log out and confirm return to the login screen.

## 5. GPS and location permissions

**Not applicable to the current app.** This codebase does not use the
device's GPS/location APIs anywhere (`@capacitor/geolocation` is not a
dependency, and no `navigator.geolocation`/Capacitor Geolocation call exists
in `frontend/src`). The `AndroidManifest.xml` only declares the `INTERNET`
permission at the app level. If a future release adds a location-based
feature, this section should be filled in properly at that time rather than
tested against a feature that does not exist. Documenting this honestly now
rather than fabricating a location test.

## 6. Farmer and land workflows

1. Create a new farmer record on-device; confirm it saves and lists
   correctly.
2. Add a land parcel to the farmer; confirm persistence across navigation
   and app restart.

## 7. Drip design

1. Open the drip/pipe layout canvas for a land record on-device; confirm
   touch interactions (drag, tap, component placement) work at phone screen
   size, not just desktop/tablet size.
2. Save the design; reopen it and confirm it renders identically.

## 8. Offline data entry

1. Put the device in Airplane Mode (or otherwise disable network).
2. Perform a supported data-entry action; confirm it queues locally (per
   the existing offline outbox) and the UI shows a pending-sync indicator.

## 9. Foreground synchronization

1. Re-enable network while the app remains open in the foreground.
2. Confirm the queued action(s) sync automatically without requiring a
   manual trigger, and the pending-sync indicator clears.
3. Confirm no duplicate records result (idempotency guard).

**Scope note:** only foreground sync (app open) is in scope for this
release — see `ANDROID_BACKGROUND_SYNC_PROPOSAL.md` for why app-closed
background sync is deliberately out of scope for v1.1.0.

## 10. Network interruption and recovery

1. Mid-action (e.g., while saving a quotation), disable network.
2. Confirm no crash and a clear indication that the action is
   offline-queued or failed-and-retryable, not a silent failure.
3. Re-enable network and confirm recovery without needing to force-close
   the app.

## 11. App restart and data persistence

1. Force-close the app (swipe away from recents) after creating/editing
   data.
2. Relaunch; confirm the data is still present and the app resumes to a
   sensible screen (not a blank/crashed state).

## 12. Battery usage

1. Use the app normally for a representative session (e.g., 15–30 minutes
   of typical data entry) and check Android's battery-usage stats for the
   app afterward.
2. Confirm no excessive background battery drain while the app is in the
   foreground (there is currently no background service running, since
   background sync is not implemented — see §9 scope note), and no runaway
   CPU usage visible in the OS battery breakdown.

## 13. Camera/file permissions (if applicable)

1. If using the scan-bill / OCR purchase-entry feature (`@capacitor/camera`
   dependency confirms this uses the native camera), trigger it and confirm
   the Android camera permission prompt appears, and that both Allow and
   Deny paths behave sensibly (Deny should not crash the app).
2. Confirm a captured photo is correctly used for the OCR auto-fill flow.

## 14. Screen sizes and orientation

1. Test on at least one small phone screen and, if available, one tablet
   or large-screen device.
2. Rotate the device (portrait/landscape) during a data-entry screen and
   the drip-design canvas; confirm layout does not break or lose entered
   data.

## 15. PDF generation and sharing

1. Generate a PDF (invoice/quotation/delivery challan) on-device.
2. Confirm Android's native share sheet (or equivalent) can be invoked to
   share/save the PDF, and that the shared file is valid when opened
   elsewhere.

## 16. Android back-button behavior

1. Navigate several screens deep (e.g., Farmer → Land → Drip Design).
2. Use the Android hardware/gesture back button repeatedly; confirm it
   steps back through the app's own navigation stack rather than exiting
   the app prematurely or losing unsaved-state warnings where applicable.

## 17. Logout and account switching

1. Log out of one business account; confirm the app returns to login and
   that a biometric-login prompt (if previously enabled, per the existing
   `@capgo/capacitor-native-biometric` integration) is tied to the correct
   account and does not silently log back in as the wrong one.
2. Log in as a different business's user; confirm no data from the
   previous session/business is visible (session and cache correctly
   cleared).

---

## Evidence summary (fill in once all rows above are actually executed)

| Scenario | Result | Device/OS | Evidence | Tester | Date |
|---|---|---|---|---|---|
| Fresh APK installation | | | | | |
| Upgrade installation + data preservation | | | | | |
| Login and permissions | | | | | |
| GPS and location permissions | N/A — feature not implemented | — | — | — | — |
| Farmer and land workflows | | | | | |
| Drip design | | | | | |
| Offline data entry | | | | | |
| Foreground synchronization | | | | | |
| Network interruption and recovery | | | | | |
| App restart and data persistence | | | | | |
| Battery usage | | | | | |
| Camera/file permissions | | | | | |
| Screen sizes and orientation | | | | | |
| PDF generation and sharing | | | | | |
| Android back-button behavior | | | | | |
| Logout and account switching | | | | | |

**Do not mark any row PASS without an actual device, tester, and date.**
