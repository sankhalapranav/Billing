# Pushkar Irrigation website

A single-page website for **Pushkar Irrigation (पुष्कर इरिगेशन), Jamner**.
Everything (HTML, CSS, JavaScript, icons, logo) is in `index.html`. The only
external resource is Google Fonts (DM Sans + Noto Sans Devanagari).

```
website/
├── index.html      ← the complete website
├── images/         ← put your product photos here (see below)
└── README.md
```

## Preview

Double-click `index.html` to open it in Chrome, Edge or Firefox. It works
without a server.

## Adding real photos

Each product card has a photo slot. While the photo file is missing, the
card shows a drawing with a "Photo coming soon" label. Save a photo in
`images/` with the exact file name below and it replaces the drawing
automatically. You don't need to edit the code.

| Section | File name |
|---|---|
| Hero (top of page) | `images/hero-farm.jpg` |
| Drip Irrigation Systems | `images/drip-irrigation.jpg` |
| Drip Bundles | `images/drip-bundle.jpg` |
| Sprinkler Systems | `images/sprinkler.jpg` |
| PVC Pipes and Fittings | `images/pvc-pipes.jpg` |
| Water Pumps & Electric Motors | `images/water-pump-motor.jpg` |
| Power Weeders | `images/power-weeder.jpg` |
| Handle Seeders | `images/handle-seeder.jpg` |
| Chaff Cutters | `images/chaff-cutter.jpg` |
| Brush Cutters | `images/brush-cutter.jpg` |
| Agricultural Spray Pumps | `images/spray-pump.jpg` |
| Mulching Film | `images/mulching-film.jpg` |
| Rain Pipes | `images/rain-pipe.jpg` |
| Irrigation Accessories | `images/irrigation-accessories.jpg` |
| Drip bundle gallery (large) | `images/bundle-1.jpg` |
| Drip bundle gallery (small) | `images/bundle-2.jpg`, `images/bundle-3.jpg` |

Tips:
- Use your own photos of products in the shop, or photos you have permission
  to use (for example from the brand's dealer kit). Don't copy images from
  manufacturer websites without permission.
- Landscape photos about 1200 × 900 px work best for product cards (4:3).
  For the hero, use a near-square photo at about 1000 × 1040 px.
- Keep each file under about 300 KB. Compressing with squoosh.app is free.
- File names must be lowercase and end in `.jpg`.

## Publishing the website (free)

**Option 1: Netlify Drop (easiest, no account setup needed to try)**
1. Go to https://app.netlify.com/drop
2. Drag the whole `website` folder onto the page.
3. You get a public link like `https://something.netlify.app`. Create a free
   account to keep it permanently and rename it, for example
   `pushkar-irrigation.netlify.app`.
4. To update the site later, drag the folder again on the site's "Deploys" page.

**Option 2: GitHub Pages**
Create a public repository, upload the contents of `website/`, then go to
Settings → Pages → Deploy from branch → `main` / root. The site appears at
`https://<username>.github.io/<repository>/`.

A custom domain (for example `pushkarirrigation.in`) can be bought from any
domain registrar and connected in Netlify or GitHub Pages settings.

## Using it with Google Sites

Google Sites can't host a full HTML website itself. Pasting a complete HTML
document into a normal text box shows the code as text, not as a website.

**Recommended:**
1. Publish the website first (Option 1 or 2 above) and copy its link.
2. In Google Sites, choose **Insert → Embed → By URL**, paste the link and
   choose **Whole page**.
3. Drag the embed box's handles to make it as large as possible, then
   **Publish**.

Even then the page appears inside a frame within Google Sites. For the best
experience on phones, share the Netlify/GitHub link directly, or put a
large button on your Google Site that links to it.

**Alternative (works with limits):** Google Sites → **Insert → Embed → Embed
code** accepts the contents of `index.html` and runs it in a sandboxed frame.
Photos from the `images/` folder won't load that way, you must set the box
height by hand, and some links may be restricted by the frame.

## What needs an external service

- **Hosting:** Netlify, GitHub Pages or similar (free tiers are enough).
- **WhatsApp enquiries:** use `wa.me` links. They open the WhatsApp app or
  WhatsApp Web; no WhatsApp Business API is needed.
- **Enquiry form:** has no backend. It builds a WhatsApp message and opens
  WhatsApp. Saving enquiries online or by email would need a form service
  (for example Formspree, Netlify Forms or Google Forms).
- **Google Maps:** the "Get directions" button opens Google Maps with the
  shop address. To mark the exact shop location, create a Google Business
  Profile and replace the link with its Maps link.
- **Fonts:** loaded from Google Fonts. Without internet the page falls back
  to system fonts.
- **Link previews:** WhatsApp and Facebook need an absolute image URL for the
  preview picture. After hosting, add
  `<meta property="og:image" content="https://YOUR-SITE/images/hero-farm.jpg">`
  in the `<head>`.
- **Brand logos:** the brand tiles show names in text. Replace them with
  official logos only if the brands supply them to you.
