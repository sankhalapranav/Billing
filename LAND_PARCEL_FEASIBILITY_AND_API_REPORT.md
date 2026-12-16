# Land Parcel Auto-Fetch — Government Data-Source Feasibility & API Access Report

**Status: RESEARCH ONLY.** This report answers deliverables 1 and 2 of the
land-parcel-fetch phase: whether an authorised, programmatic source of
Maharashtra cadastral polygon geometry exists, and what access/
authorisation it would require. No government system was queried, scraped,
or had its access controls probed — only public documentation and
third-party commentary were reviewed. **No API access is claimed.**

## 1. What was checked

Public web search against: MahaBhuNakasha's own documentation and
third-party coverage, Bhulekh/Mahabhumi (the 7/12 portal) and its
documentation, the national DILRMP programme and ULPIN/Bhu-Aadhaar
initiative, and data.gov.in / community.data.gov.in for any published open
dataset of parcel polygons.

## 2. Findings

### 2a. MahaBhuNakasha (mahabhunakasha.mahabhumi.gov.in)

- This is a **citizen-facing map viewer**, not a documented API. It lets a
  user search by district/taluka/village/survey-gat number and view/print
  a plot report (area, owner name) and a geo-rectified cadastral map over
  satellite imagery.
- No official documentation of a public developer API, bulk export, or
  licensing terms for programmatic access was found. Several commercial
  real-estate sites build "lookup" tools on top of it, but their claims
  about underlying access are not authoritative and were not verified.
- **Conclusion: treat the map viewer as a viewer, not an API** — exactly
  the caution your brief already states. Scraping it (bypassing CAPTCHA,
  automating the viewer, or using an unofficial reverse-engineered
  endpoint) is out of scope and not something this session will do or
  recommend.

### 2b. Bhulekh / Mahabhumi (bhulekh.mahabhumi.gov.in) and Digital Satbara

- Also a citizen-facing portal for 7/12 (Satbara) and 8A extracts, searchable
  by District → Taluka → Village → Survey/Gat Number, or by an 11-digit
  Property UID, or owner name.
- The free 7/12 copy is explicitly described (by secondary sources) as
  **unsigned**; a digitally signed copy requires the separate Digital
  Satbara portal. Neither was found to expose a public API.
- No official bulk-access or API terms were found for either portal.

### 2c. National programme context (DILRMP / ULPIN / Bhu-Aadhaar)

- The Department of Land Resources (Ministry of Rural Development) runs
  DILRMP, which is building a "GIS-enabled Land Stack" per state, linking
  georeferenced cadastral maps with Records of Rights via APIs — states
  retain ownership of their own data, and this is described as a
  **federated** model, not a single national open API.
- ULPIN ("Bhu-Aadhaar") is a 14-digit parcel identifier derived from a
  parcel's own geo-coordinates — a real, serious national effort, but
  **geo-referencing coverage is reported at roughly 49% of villages
  nationally** (a figure from a government source, undated in the source
  found) — meaning even where ULPIN exists, the underlying polygon may not.
  No public API or bulk-data licence for ULPIN was found.
- `community.data.gov.in` carries only aggregate DILRMP statistics
  (digitisation counts per district/tehsil/village) — not parcel geometry.

### 2d. A lead worth pursuing directly, not verified by this session

A document titled "महाराष्ट्र राज्य आधार सामग्री धोरण 2024" ("Maharashtra
State Base/Core Data Policy 2024") was found on `igrmaharashtra.gov.in`
(the Inspector General of Registration & Stamps) — this is the kind of
document that might define a formal data-sharing channel for institutions,
but its actual contents were **not read or verified** in this research
pass. If the business wants to pursue a real integration, this document and
a direct enquiry to the Maharashtra Directorate of Land Records & Survey
(or the Settlement Commissioner's office) is the right next step — not
something this session can resolve by further web search.

## 3. Conclusion (feasibility)

**No verified, publicly-documented, programmatic (API) source of
georeferenced cadastral polygon geometry exists for Maharashtra today**, to
the extent public web search can establish. What exists are citizen-facing
map/record viewers with no confirmed developer API, bulk-export mechanism,
or reuse licence. This is consistent with the brief's own caution not to
assume the public map viewer is an API.

## 4. Conclusion (API access & authorisation)

**This session does not have, and has not attempted to obtain, access to
any government land-record API.** No such access can be claimed until a
real integration is formally authorised by the relevant department (most
plausibly via a written data-sharing agreement, following up on §2d, or a
future DILRMP state Land Stack API once published). Until then:

- Any automatic parcel fetch in this product can only be built against:
  (a) the fallback methods your brief already specifies — uploaded
  georeferenced files, KML/GeoJSON import, GPS walking survey, manual
  satellite-boundary drawing — all of which are already partially
  supported today (the app already captures `LandParcelCorner` lat/lon
  points and an uploaded 7/12 PDF, see the database report), or
  (b) a future, named, authorised government or licensed third-party data
  source, added through the provider abstraction this phase proposes,
  once that access is actually verified and contracted.
- No code in this phase claims or simulates a real government API call —
  the demonstration (see `LAND_PARCEL_DEMO_REPORT.md`) uses only clearly
  labeled synthetic data for exactly this reason.

## 5. Recommendation

Build the provider abstraction (Module 9) now, with only a
`SyntheticDemoProvider` implemented, so that when/if a real data-sharing
agreement with the Maharashtra Revenue Department (or a vetted licensed
reseller with documented, lawful bulk-access terms) is secured, a second
provider can be added without rewriting the rest of the application — and
so the application never silently depends on an access path that doesn't
yet exist.

Sources consulted (secondary/commentary, not primary government API
documentation — none of these claims API access, which is the point):
- [Bhunaksha Maharashtra 2025 — housing.com](https://housing.com/news/bhu-naksha-maharashtra)
- [Maha BhuNaksha — 1acre.in service guide](https://1acre.in/guides/maharashtra/mahabhunakasha-bhu-naksha)
- [Mahabhulekh 2025 — housing.com](https://housing.com/news/maharashtras-satbara-utara-712-extract-importance-property-transactions)
- [Landeed — Find my survey (Maharashtra)](https://web.landeed.com/maharashtra/find-my-survey)
- [DILRMP at a Glance — Odisha Revenue Dept (national programme context)](https://revenue.odisha.gov.in/sites/default/files/2020-02/DILRMP_at_Glance.pdf)
- [DoLR — ULPIN](https://dolr.gov.in/ulpin/)
- [What is ULPIN? — housing.com](https://housing.com/news/what-is-ulpin/)
- [Parse.bot marketplace listing noting no public developer API for Mahabhulekh](https://www.parse.bot/marketplace/e20b5435-5446-4f57-badc-ff22127785ff/mahabhulekh-maharashtra-gov-in-api)
