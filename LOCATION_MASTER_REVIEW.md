# Location Master Review — "Solapur South" (closing the open item)

## 1. What the open item actually was

`MAHARASHTRA_LOCATION_MASTER.md` §2 already documented this as a known,
accepted gap, not a naming error: when the location master was extended to
cover taluka-headquarters towns (merging in Urban Local Body rows so a
farmer living in a taluka's own headquarters town has an entry to pick —
e.g. Jamner town for Jamner taluka), a handful of talukas were left with no
added headquarters row, including "Solapur North"/"Solapur South", because
their names are administrative disambiguators with (it was believed) no
distinct matching place name to add. This was carried forward as an
open/unverified item rather than asserted with a source — this review
supplies that source and closes it out.

**This was never a spelling/translation problem.** The existing data
(`backend/app/data/mh_talukas.csv` row 315) already has:

```
4253,496,Solapur South,सोलापूर दक्षिण
```

"दक्षिण" is the correct, literal Marathi word for "South" — this is the same
kind of trivial, already-verified compound as "Solapur North" →
"सोलापूर उत्तर" (उत्तर = North), both called out as already-correct in
`TEST_REPORT.md`. No English or Marathi name here is wrong.

## 2. What was actually open: does a distinct headquarters settlement exist?

The real open question was whether "Solapur South" taluka has its own
headquarters town/village (separate from Solapur city) that should have
been added as a row, the same way Jamner/Jalgaon needed their headquarters
towns added.

## 3. Investigation and source

Web search against public reference sources (Wikipedia-mirrored tehsil
articles, citypopulation.de's India administrative-division tables) confirms:

- Both "North Solapur" and "South Solapur" are genuine, officially
  recognized talukas (tehsils) of Solapur district, Maharashtra — not a data
  error or a misreading of the LGD dataset.
- **Both talukas are administered from Solapur city itself** — the district
  headquarters — not from a separate town of their own. Solapur city sits
  within North Solapur taluka's territory (North Solapur's 2011 population
  of 1,057,352 is overwhelmingly the city); South Solapur taluka's 2011
  population (260,897) is described as **entirely rural** — no town/city
  component at all.
- The LGD-sourced village dataset already in this app (`mh_villages.csv`)
  is rural-village data, exactly the kind of data South Solapur actually
  needs (it is "entirely rural"), and separately already contains Solapur
  city itself (as the Urban Local Body merged in under its own taluka
  linkage per §2 of the location-master doc).

**Conclusion: there is no missing headquarters-town row to add for "Solapur
South."** Unlike Jamner (where the taluka's own headquarters town was a
real, distinct, missing entry), South Solapur's taluka seat is Solapur city
— a place that is not itself part of South Solapur's rural geography and
which already exists in the dataset under its correct taluka linkage. A
farmer whose land is actually in South Solapur taluka is, by the cited
population data, in a rural village — which the existing ~44,880-row LGD
village list already covers. There is nothing here that was incorrectly
excluded.

The same reasoning applies to "Solapur North," "Pune City," and
"Nagpur (Rural)"/"(Urban)," which `MAHARASHTRA_LOCATION_MASTER.md` already
grouped with this case for the same underlying reason (administrative
disambiguator name, seat = an already-covered city, not a missing town).

## 4. Existing farmer records

This session has no access to the production database and cannot query
real farmer records to check whether any existing farmer is currently
recorded against an incorrect village under "Solapur South" or "Solapur
North." Given the conclusion in §3 (the existing rural village list already
covers this taluka correctly), there is no reason to expect misassigned
records from this specific gap — but this review cannot substitute for an
actual production data check. If the business owner wants certainty, the
same check can be run directly against production: find any farmer rows
under `taluka_id = 4253` (Solapur South) or `4247` (Solapur North) and
confirm each one's `village_id` resolves to a real rural village and not
a placeholder/English-fallback row.

## 5. Changes made

**None.** No code, schema, or data correction was needed, because the
investigation found no actual defect — only an unverified, carried-forward
open item that is now backed by a source and can be closed. Per the "do not
make speculative changes to production data" instruction, nothing was
touched.

## 6. If the business owner disagrees

If there is first-hand local knowledge that a farmer genuinely cannot find
their own village anywhere under "Solapur South" or "Solapur North" in the
app today, the existing **"+ Add" escape hatch** (§3 of
`MAHARASHTRA_LOCATION_MASTER.md`) is the correct, already-built resolution
path — it get-or-creates by name and upgrades a placeholder Marathi spelling
in place, so the fix is a one-time UI action, not a new data-migration
project. This review recommends treating that as sufficient rather than
building a speculative bulk correction for a gap the research above did not
actually find.

## Status

**Resolved — no correction needed.** This item can be removed from the
"outstanding" list in `TEST_REPORT.md`.

Sources:
- [North Solapur](https://en.wikipedia.org/wiki/North_Solapur)
- [Solapur South](https://en.wikipedia.org/wiki/Solapur_South)
- [North Solapur — citypopulation.de](https://citypopulation.de/en/india/maharashtra/admin/solapur/04247__solapur_north/)
- [Solapur district — citypopulation.de](https://citypopulation.de/en/india/maharashtra/admin/526__solapur/)
