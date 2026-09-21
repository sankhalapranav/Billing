# Manual QA checklist -- MAUI screens not verifiable in this sandbox

This sandbox has no MAUI workload (Linux, no Windows/Android/iOS SDKs), so
every `.razor` page in `PushkarIrrigation.Maui` is verified here only by:
`dotnet build`/`dotnet test` on the non-MAUI projects it depends on (Domain/
Data/Api), a manual re-read of the Blazor syntax, and the `windows-latest`
`MAUI Blazor Hybrid build` CI job actually compiling it. None of that proves
the page *works* when a person taps/clicks/drags it on a real Windows
machine. This checklist is the concrete, run-once-you-have-a-device list for
that -- covering every screen built across Waves 81-84 that has never been
exercised outside CI compilation. Check items off as you go; anything that
fails, file it as its own issue with the exact repro steps rather than
folding a workaround back into this checklist.

Run `run_windows.bat` (or your usual launch path) against a scratch/test
database, not production data, before starting.

## Wave 81 -- Equipment / non-billable stock / batch / audit log

- [ ] **Equipment page** (`/equipment`): the 4 seeded equipment rows (Power
      Weeder, Brush Cutter, Chaff Cutter, Water Pump) appear with brand/
      model/MRP/warranty columns populated.
- [ ] Add a new equipment product; confirm it saves and reappears after a
      page reload.
- [ ] Edit an equipment row's MRP; confirm the "ledger" section below it
      (subsidy-eligible math) recalculates without a page refresh.
- [ ] **Purchases page** (`/purchases`): the "Stock Type" dropdown (Billable/
      Non-billable) actually persists your choice after Save -- reload the
      page and re-open the row to confirm it didn't silently reset to
      Billable (this was a real capitalization bug fixed in Wave 81; the fix
      is unverified outside CI).
- [ ] Same page: "Payment Mode" free-text field saves and round-trips.
- [ ] Record a purchase with a Batch No. on an item; confirm the batch shows
      up in the Tax Invoice's Batch No. picker afterward.

## Wave 82 -- GST IGST split, role permissions, users, settings State

- [ ] **Settings page**: set Shop State to "Maharashtra". Add a supplier
      with State "Gujarat". Record a purchase from that supplier; confirm
      the purchase list's GST summary column shows IGST, not CGST+SGST.
- [ ] Same page with a same-state supplier (both Maharashtra, or both
      blank): confirm CGST+SGST instead.
- [ ] **Users page** (`/users`, owner login only): create a user with role
      "Sales". Log out, log in as that user. Confirm the nav menu hides
      Purchases/Equipment/Users sections (Sales shouldn't see them) and
      still shows Quotations/Farmers.
- [ ] Still logged in as Sales: open Equipment directly by URL
      (`/equipment`) if you can reach it -- confirm the Save/Edit/Add
      buttons are disabled or hidden (role-gated, not just menu-hidden).
- [ ] Log back in as Owner; confirm every section is visible again and
      nothing was left in a broken state by the role switch.

## Wave 83 -- interactive drip layout canvas

- [ ] Open Farmer Filing, get to Step 2 (Layout Settings) for a farmer that
      already has field corners recorded. Confirm the canvas renders the
      field boundary, submain lines, and valve markers matching the numbers
      in the form above it.
- [ ] Change "Control Valve Count" in the form; confirm the canvas updates
      its markers live, without needing a manual refresh.
- [ ] Use the on-screen +/- zoom buttons and the pan arrows; confirm the
      drawing stays centered and legible at both extremes.
- [ ] Try mouse-wheel zoom and click-and-drag panning directly on the
      canvas. This is documented as best-effort (no `setPointerCapture`) --
      confirm it works for slow, deliberate drags; a fast flick losing the
      drag mid-gesture is a known, accepted limitation, not a bug to report.
- [ ] Click "Place water source", then click a point inside the canvas.
      Confirm a well marker with a dashed line and label appears at the
      clicked spot, and that it's still there after leaving and returning
      to this step.
- [ ] Generate the Annexure 6 schematic PDF for this farmer; confirm the
      well marker's position on the printed PDF visually matches where you
      clicked on the canvas.
- [ ] Click "Clear placed water source"; confirm the marker disappears from
      both the canvas and a freshly regenerated Annexure 6 PDF.

## Wave 84 -- delete guard, register CSV export/import

- [ ] **Manufacturing Companies page**: try to delete a company that has at
      least one purchase recorded against it. Confirm you get the red error
      message inline (not a crash/exception dialog) and the company is
      still listed afterward.
- [ ] Delete a manufacturing company with no purchases/opening balances/
      GSTR filings/scheme files against it; confirm it disappears from the
      list with no error.
- [ ] **Purchase Register page** (`/purchase-register`): load a company's
      register, click "Export CSV". Confirm a CSV file opens/downloads with
      a header row (`bill_no,bill_date,supplier,...`) and one row per bill
      matching what's on screen.
- [ ] Prepare a small CSV file (`bill_no,bill_date,pvc_pipe` header, 2-3
      data rows) on the device. On the same page, pick a supplier in the
      "Import historical bills" card, choose that file, click import.
      Confirm the success message reports the right created/skipped/total
      counts and the register table above updates to include the new bills.
- [ ] Re-import the exact same file. Confirm every row is now reported as
      skipped (0 created) and no duplicate bills appear in the register.
- [ ] Try importing a CSV missing the `bill_date` column. Confirm you get a
      readable red error message, not a crash.
- [ ] **Sales Register page** (`/sales-register`): click "Export CSV" and
      confirm the downloaded file opens in Excel/a text editor with a
      sensible header and one row per invoice.
- [ ] **Stock Book page** (`/stock-book`): click "Export CSV" and confirm
      the file has an Opening balance row and a Closing balance row with the
      right category columns.

## Sign-off

Record the date, the Windows build/commit you tested, and who ran this
list at the top of this file (or in your own tracking) once complete, so a
future wave knows how stale this pass is.
