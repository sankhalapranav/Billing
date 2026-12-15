# Maharashtra Location Master

The real `District` → `Taluka` → `Village` hierarchy backing every
farmer/land dropdown in this app, from `app/seed.py::_seed_locations`
and `app/routers/locations.py`.

## 1. What's actually loaded, and where it came from

```
app/data/mh_districts.csv   36 districts
app/data/mh_talukas.csv     ~355 talukas
app/data/mh_villages.csv    ~44,880 villages (rural + merged urban local bodies)
```

Sourced from India's **Local Government Directory** (LGD,
`lgdirectory.gov.in`), via its CSV mirror at
`github.com/planemad/india-local-government-directory`
(Government Open Data License – India) — a real government dataset, not
a hand-typed subset and not a guess. Every district/taluka/village
carries its real official LGD code (`lgd_code`), preserved exactly as
the dataset has it. English names come straight from the dataset.

**District Marathi names** are this project's own verified spellings,
including the 2023/2024 official renames (Aurangabad → Chhatrapati
Sambhajinagar, Osmanabad → Dharashiv, Ahmednagar → Ahilyanagar), keyed
onto the dataset's own LGD district codes.

**Village Marathi names** come directly from the LGD dataset's own
local-name column.

**Taluka Marathi names** are trickier — the LGD directory only carries
English taluka names. Where a taluka's name matches a real village's
name exactly (true for about 60% of talukas), that village's own
(real, government) Marathi spelling is borrowed. For the rest,
`name_mr` falls back to the English spelling rather than guessing a
Devanagari transliteration that could be wrong on an official document
— the same "don't fabricate government data" rule applied everywhere
else in this app. A fallback is visually obvious (Latin text where
Marathi is expected) and is fixed the same way any wrong location name
is fixed: see §3.

## 2. A known, accepted gap: village-headquarters towns

The ~44,600-row base LGD dataset is **rural villages only** — it
legitimately excludes a taluka's own headquarters whenever that's a
town/city, which LGD tracks as a separate "Urban Local Body" entity
(Municipal Corporation/Council/Nagar Panchayat), not a village. A farmer
who lives in the headquarters town itself (e.g. Jamner town in Jamner
taluka, Jalgaon city in Jalgaon taluka) had nowhere to pick from.

Fixed by merging in every Maharashtra row of the same repository's own
`municipal-directory.csv` (Urban Local Body → district/taluka LGD-code
linkage) and `municipal/urban-local-body.csv` (the body's own
English/Marathi name) as additional village-table rows — deduplicated
against the existing village list by (taluka, name) so a town that's
*also* separately listed as a rural village isn't double-added. This
closed the gap for 175 of 239 affected talukas outright. The remaining
cases are ones where the taluka's own name is an administrative
disambiguator with no matching real place name at all (e.g. "Pune
City", "Nagpur (Rural)"/"(Urban)", "Solapur North"/"South") — there is
genuinely nothing to add there, not an oversight. ("Solapur South"
specifically is one of the roadmap's own still-open "Outstanding Manual
Tasks" — see `README.md` / `TEST_REPORT.md` §13.)

## 3. The "+ Add" escape-hatch

No static dataset, however large, will ever have every hyper-local
place a real shop encounters, and a fallback English-spelled taluka
name is sometimes simply wrong for a specific official document. Rather
than blocking a filing on a missing or wrong entry, the wizard's own
"+ Add" control next to each location dropdown calls:

```
POST /api/locations/districts   {name_en, name_mr}
POST /api/locations/talukas     {district_id, name_en, name_mr}
POST /api/locations/villages    {taluka_id, name_en, name_mr}
```

Each is a **get-or-create by name**, not a blind insert: re-adding the
same district/taluka/village twice (two different operators hitting the
same gap independently) never creates a duplicate. If the exact name
already exists but its Marathi spelling is still the English-fallback
placeholder (see §1), re-adding it with the real Marathi spelling
**upgrades that placeholder in place** instead of silently doing
nothing just because the English name already matched.

## 4. Why no live government API is wired up

A separate, later-supplied Excel workbook
("Pushkar_ERP_Manufacturer_and_Maharashtra_Location_Master.xlsx")
documented the official live endpoints
(`GetAllTalukas`/`GetAllVillages`/`GetVillagesOfDistrictAndTaluka` at
`115.124.105.220`, and the `data.gov.in` LGD Sub-Districts resource) —
both are blocked by this project's own development sandbox's network
policy, confirmed by direct request (not assumed). That workbook's own
Taluka/Village sheets were left blank for the same reason, with an
explicit note not to invent data to fill them.

That blank-sheet state was, at one point in this project's history,
mistakenly treated as meaning the *app itself* had no real location
data yet and should defer "all" location-master work — it does not and
the deferral wasn't needed: the CSV-sourced master above was already
loaded and already wired into every farmer/land screen before that
question was even asked (see `TEST_REPORT.md` §11 for the full
correction). **If a live, authorised connection to either government
endpoint becomes reachable in the future** (a different network, or
Render's own outbound access), it would be new work layered on top of
what's here — refreshing/supplementing already-real data with an
official live source, not filling an actual gap in today's data.

## 5. What this app does not do

No village name or LGD code anywhere in this dataset was invented to
fill a gap — every row traces back to the LGD dataset or, for the
urban-local-body merge, that same repository's own linked file. A gap
that's really there (an unlisted hamlet, a genuinely new revenue
village) stays a gap until someone uses "+ Add", rather than being
silently papered over.
