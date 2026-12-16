# Windows Physical Device Acceptance Test Plan — v1.1.0

**Status: PENDING — no physical Windows PC is available in this
environment.** This is a test plan with blank evidence fields, not a
report of completed testing. Do not treat any row below as passed until a
person has actually run it on real Windows hardware and filled in the
Result/Evidence columns.

## 0. Prerequisites before testing

- Build artifact: the signed/packaged Windows app produced by
  `.github/workflows/build-windows.yml` (triggered by pushing the `v1.1.0`
  tag, or via manual `workflow_dispatch`) — confirm you are testing the
  artifact built from commit `ce323fd` (or whatever commit the tag
  ultimately points to), not an older build.
- Previous release build, for the upgrade-path tests (§3) — the last
  Windows installer prior to this one (check Render/GitHub Releases for the
  most recent prior tag, e.g. `v1.0.3`).
- A test business account and test farmer/land data that is **not**
  production data.
- Backend reachability: confirm which backend URL the build points at
  (should be the production Render URL for a release build) and that it is
  reachable from the test machine's network.

## 1. Test record template (copy one row block per scenario actually run)

| Field | Value |
|---|---|
| Device / PC | |
| Windows version (e.g. 10 22H2 / 11 23H2) | |
| App version/build tested | |
| Tester | |
| Date | |
| Result (PASS/FAIL) | |
| Screenshot(s) | |
| Defects found (if any) | |

## 2. Fresh installation

1. On a machine that has never had this app installed, run the installer.
2. Confirm installation completes without error, a desktop/start-menu
   shortcut is created, and first launch succeeds without a console/crash
   dialog.
3. Confirm the app's branded splash/loading screen appears (not a generic
   blank window) — this was a previously-fixed defect (see commit history:
   "Fix Android app showing Render's blank cold-start page instead of
   branded splash" — confirm the Windows build does not regress the
   equivalent behavior).
4. Confirm the login screen renders correctly at default window size.

## 3. Upgrade from the previous release

1. Install the previous release build first, create/verify some test data
   (a farmer, a land record).
2. Install the v1.1.0 build over it (or via whatever upgrade mechanism the
   installer uses).
3. Confirm existing local data/settings survive the upgrade (no data loss,
   no corrupted local state).
4. Confirm the app launches successfully post-upgrade and reaches the login
   screen or an already-authenticated session as expected.

## 4. Login / logout

1. Log in with a valid test account; confirm successful navigation to the
   dashboard.
2. Log out; confirm return to the login screen and that a subsequent
   protected action is blocked until logging back in.
3. Attempt login with an invalid password; confirm a clear error message,
   no crash.

## 5. Business isolation

1. Log in as a user belonging to Business A; confirm only Business A's
   farmers/data are visible.
2. Switch to (or log in as) a user belonging to Business B; confirm
   Business A's data is not visible or reachable, including by direct
   navigation/back-button to a previously open record.

## 6. Farmer creation and editing

1. Create a new farmer record with required fields; confirm it saves and
   appears in the farmer list.
2. Edit an existing farmer's details; confirm the change persists after
   navigating away and back, and after an app restart.

## 7. Land and drip design

1. Add a land parcel to a farmer.
2. Create a drip design for that land using the design canvas; confirm the
   component toolbar, layout canvas, and save all work without error.
3. Reopen the saved design; confirm it renders identically to how it was
   saved.

## 8. Manufacturer request and superadmin approval

1. As a non-superadmin business user, search the manufacturer master for a
   name that does not exist; confirm the "Request" option appears and
   submitting it succeeds.
2. As the superadmin account, open the manufacturer-requests review screen;
   confirm the new pending request appears with the correct requesting
   business name; approve it.
3. As the original business user, confirm the manufacturer is now
   searchable and can be explicitly authorized under a GSTIN (and that the
   2-per-GSTIN cap is still enforced).

## 9. Quotation and invoice

1. Create a quotation for a farmer/land/design; confirm totals, GST, and
   line items compute correctly.
2. Convert/generate an invoice from it; confirm numbering, GST breakup, and
   that it appears in the relevant lists/reports.

## 10. Stock and batch handling

1. Record a purchase entry for a manufacturer/company already authorized;
   confirm stock increases.
2. Issue stock against a sale/delivery challan; confirm stock decreases and
   batch number is recorded/printed where applicable.
3. Confirm negative-stock highlighting (if stock goes negative) displays as
   expected.

## 11. Printing and PDF generation

1. Generate a PDF for at least one of: quotation, invoice, delivery
   challan, bill format.
2. Confirm the PDF opens correctly, is not blank/corrupted, and contains
   the expected business/branding details.
3. Attempt a direct print (if supported) and confirm the print dialog
   appears with correct content.

## 12. File downloads

1. Download a generated document (PDF/report) and confirm it saves to the
   expected location and opens correctly from there.

## 13. Network interruption and recovery

1. While using the app, disconnect network access (disable Wi-Fi/unplug
   Ethernet).
2. Confirm the app does not crash; confirm it communicates a
   disconnected/offline state rather than failing silently.
3. Reconnect network; confirm the app recovers and subsequent actions
   succeed without requiring a restart.

## 14. Offline behavior and subsequent synchronization

1. With network disconnected, perform a data-entry action that the app
   supports offline (per the existing outbox/offline-queue design).
2. Confirm the action is queued locally and the UI reflects a
   pending-sync state.
3. Reconnect network; confirm the queued action syncs automatically and the
   pending-sync indicator clears.
4. Confirm no duplicate records were created by the sync (idempotency).

## 15. Error handling and application restart

1. Force-close the app mid-action (e.g., during a save); relaunch and
   confirm no corrupted state or crash loop.
2. Trigger an intentionally invalid action (e.g., a required field left
   blank) and confirm a clear, non-crashing validation message.

---

## Evidence summary (fill in once all rows above are actually executed)

| Scenario | Result | Device/OS | Evidence | Tester | Date |
|---|---|---|---|---|---|
| Fresh installation | | | | | |
| Upgrade from previous release | | | | | |
| Login/logout | | | | | |
| Business isolation | | | | | |
| Farmer creation/editing | | | | | |
| Land and drip design | | | | | |
| Manufacturer request/approval | | | | | |
| Quotation and invoice | | | | | |
| Stock and batch handling | | | | | |
| Printing and PDF generation | | | | | |
| File downloads | | | | | |
| Network interruption/recovery | | | | | |
| Offline behavior + sync | | | | | |
| Error handling/restart | | | | | |

**Do not mark any row PASS without an actual device, tester, and date.**
