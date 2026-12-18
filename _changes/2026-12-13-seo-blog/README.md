# 2026-12-13 - SEO pass + daily blog queue

Branch: `feat/seo-blog-queue`. Everything here can be undone; see "Undo".

## What changed

| What | Files |
|---|---|
| Daily auto-publish: GitHub Actions runs every day at 14:00 UTC (9:00 Toronto), moves the next article from `blog-queue/` to `blog/`, its image to `assets/img/blog/`, adds a card to the blog index, rebuilds sitemap + llms.txt, commits to main → Vercel deploys. 1 article a day, 14 queued (Dec 2026). | `.github/workflows/publish-blog.yml`, `tools/publish-next-post.py` |
| Queue of 14 new articles + 14 hero images (Higgsfield, gpt_image_2_6, 1 credit each, 14 credits) | `blog-queue/*.html`, `blog-queue/img/*.webp` |
| `blog-queue/` and `.github/` kept out of the Vercel deploy, so drafts are not public before their day | `.vercelignore` |
| Old prices fixed: $19 / "$30 with lien check" / "emailed within 5-60 minutes" → $17 (3-pack $39, 10-pack $99), report in browser + PDF + email copy, no lien check | 6 blog posts, `tools/build-seo.py` (llms.txt intro), `llms.txt`, `llms-full.txt` |
| Meta descriptions of old pages: shortened, then **reverted** at Eugen's request (old pages stay as they were) | - |
| report.html: delivery wording → report opens right away in the browser, email copy (was "5-60 minutes by email") | `report.html` |
| report.html Product schema: added `image` + `brand` as Brand (Search Console merchant listing error "missing image") | `report.html` |
| New articles signed **Mike, Drivee Editorial** (JSON-LD author = Person "Mike"). Old articles unchanged. | `blog-queue/*.html`, `tools/publish-next-post.py` |
| IndexNow ping to Bing after each daily publish (key file already in repo root) | `.github/workflows/publish-blog.yml` |
| **Facts fixed in old pages** (Eugen approved): temporary permit price ($9.27 → $20.74/24h + HST), snow route sign description + redrawn SVG (red no-parking circle, SNOW ROUTE, yellow tow tab), dispute guide (screening up to 10 months, hearing request 15 days, video hearings, no mail option), late-fees timeline (day 16/31/40/60, by-law 1120-2026 amounts $15.77/$32.90/$32.90, plate renewal instead of sticker, collection agencies), school-zone camera claim removed, 3-hour rule applies on any street. Titles/descriptions/H1 untouched. | `blog/toronto-parking-signs-explained.html`, `blog/how-to-dispute-parking-ticket-toronto.html`, `blog/toronto-parking-ticket-late-fees.html`, `parking-signs/index.html`, `index.html` (fee timeline), `tools/build-seo.py` |
| **Toronto parking ticket hotspots** data page (City of Toronto open data, 2,051,175 tickets in 2025 vs 2024) + generator script | `toronto-parking-ticket-hotspots/`, `tools/build-ticket-hotspots.py` |
| **Calculators**: Toronto parking late fees, Ontario speeding ticket cost/points/stunt check, US-to-Canada import cost (incl. 25% US surtax) | `calculators/` |
| **Recalls by make/model**: 126 pages (hub, 30 makes, 95 models) from Transport Canada open data + generator | `recalls/`, `tools/build-recalls.py` |
| Links to the 3 new sections: homepage footer, blog index header, llms.txt; sitemap now 164 URLs (build-seo.py reads recalls/urls.txt and calculators/) | `index.html`, `blog/index.html`, `tools/build-seo.py` |
| `tools/` hidden from the deploy (build scripts were publicly downloadable) | `.vercelignore` |
| Thumbnails added to the 12 blog index cards that had none (images already existed) | `blog/index.html` |
| Writing brief for the articles (style, facts, structure) | `_changes/2026-12-13-seo-blog/BRIEF.md` |

Not touched: the 10 protected files (app.html, account.html, mechanic.html, enforcement-map.html, vercel.json, sw.js, api/scan-ticket.js, api/claude.js, api/track.js, api/lead.js), nothing new in `api/`.

## Undo

- **Stop the daily posts only:** GitHub → Actions → "Publish queued blog post" → ⋯ → Disable workflow. Or delete `.github/workflows/publish-blog.yml`.
- **Remove one published article:** delete `blog/<slug>.html`, `assets/img/blog/<slug>.webp`, its card in `blog/index.html`, then `python3 tools/build-seo.py` and push.
- **Remove a new section:** delete the folder (`recalls/`, `calculators/` or `toronto-parking-ticket-hotspots/`), its links in index.html / blog/index.html / build-seo.py, run `python3 tools/build-seo.py`.
- **Undo the whole branch:** `git revert -m 1 <merge commit>` (articles already published by the bot after the merge are separate commits "Publish queued blog post", revert those too).

## SEO audit notes (13 Dec 2026)

Good already: canonicals on every page, one H1 per page (except app.html, protected), Article + FAQ + Breadcrumb JSON-LD on all guides, sitemap with images, llms.txt, robots.txt welcomes AI crawlers, www used consistently.

Done in this pass: see the table above.

Left for later (needs your decision):
1. ~~report.html contradicts itself~~ → fixed: opens right away in the browser.
2. **Home page meta description is 290 chars** and the title 67. Google cuts both. Left alone on purpose (it's the main page, rewrite only with you).
3. **Author:** new guides signed "Mike, Drivee Editorial". Old guides still "Drivee Editorial".
4. **Internal links from old posts to new ones:** once the new articles are live, add 1-2 links from related older guides (e.g. free-vin-check → how-to-read-a-vin-number).
5. **Google Search Console:** submit the sitemap again after the first queued posts go live, and watch which new pages get impressions.
6. app.html is 929 KB with 9 H1s - protected file, not touched. Its late-fee amounts were updated 13 Dec with Eugen's OK (protected file, numbers only: 15.39→15.77, 32.10→32.90, "+$80"→"+$81"; undo: `git checkout main -- app.html`).
7. Second batch of 12 articles (15-26): VIN (USA check, cloning, recalls, year chart), US laws (accident, US ticket for Canadians, no-fault states, right on red), Toronto fines list, NYC parking tickets, front yard parking, lemon law. 12 more images (12 credits, 26 total).

## Search Console / Bing check (13 Dec 2026)

Google (last 28 days): 483 clicks, 62.7K impressions, CTR 0.8%, avg position 7.9. 27 pages indexed; 6 not indexed = 4 redirects (/index.html etc., expected) + 2 noindex (llms txt, expected).
Top pages: toronto-parking-signs-explained (99 clicks), /parking-signs/ (97), dispute guide (87 clicks from 15.8K impressions = 0.6% CTR), red-light-camera (79 from 15.7K = 0.5%), car-towed, report.html (15 clicks, position 16.5).
- **Sitemap was last read by Google on 8 Jul 2026 (12 URLs).** Resubmitted 13 Dec → Google now sees 33 URLs.
- Merchant listing error "missing image" on report.html → fixed in code (see table).
- Biggest opportunity: the dispute and red-light pages get ~15K impressions each at position ~7 but under 1% CTR. Better titles/snippets for those two could double clicks. Not changed (old pages stay as they are unless Eugen says so).
- report.html (the money page) sits at position 16.5 for "free vin check canada" queries: the new VIN articles link to it, which should help.

Bing (3 months): 118 clicks, 6.5K impressions, sitemap fine (33 URLs, crawled 12 Dec). Bing's top recommendation: not enough inbound links from quality domains → backlinks (directories, Reddit/forum answers, local Toronto sites) are the next lever.

## Log

| Date | Step |
|---|---|
| 2026-12-13 | Branch, brief, 14 images generated (14 credits), publish script + workflow, price fixes, index thumbnails |
| 2026-12-13 | 12 more articles (26 queued), old-page facts fixed, hotspots data page, calculators, recalls section, 12 more images (26 credits total) |
| 2026-12-13 | Descriptions reverted, report wording, Product schema, Mike byline, IndexNow, GSC sitemap resubmitted |
| 2026-12-18 | CTR pass + dispute letter generator (see below) |

## 18 Dec 2026: titles, dispute letter generator, App Store blocks

Why: dispute and red-light pages had ~20K impressions each in 28 days at 0.3-0.4% CTR (position ~7). The iOS app wasn't linked from the articles people actually read.

| Change | Undo |
|---|---|
| `blog/how-to-dispute-parking-ticket-toronto.html`: title "How to Dispute a Parking Ticket in Toronto (+ Free Letter)", new meta/og description, "Drivee writes this letter" box now links to the generator, App Store block before Related | `git checkout 284227f -- blog/how-to-dispute-parking-ticket-toronto.html` |
| `blog/red-light-camera-ticket-toronto.html`: title "Red Light Camera Ticket Toronto: $328.25, No Points, Dispute", new meta/og, one paragraph linking the generator, App Store block | `git checkout 284227f -- blog/red-light-camera-ticket-toronto.html` |
| `blog/toronto-parking-ticket-late-fees.html`: App Store block + generator link before Related | `git checkout 284227f -- blog/toronto-parking-ticket-late-fees.html` |
| New `parking-ticket-dispute-letter/index.html`: free, client-side letter generator (12 parking reasons, 5 red light reasons), deadline, evidence list, copy/download/print. No API, nothing sent to a server. GA events `dispute_letter_built/copy/download`, `app_store_click` | `git rm -r parking-ticket-dispute-letter` |
| Links: home footer, calculators index card, `tools/build-seo.py` extra_pages (sitemap 170 URLs) | revert those lines, rerun `python3 tools/build-seo.py` |

Check in GSC around 8 Jan 2027: CTR for the two pages (was 0.4% / 0.3%), impressions for the generator page.

## 18 Dec 2026: counters for App Store clicks and dispute letters

| Change | Undo |
|---|---|
| `assets/js/dv-analytics.js`: one click listener for every App Store / Google Play link on all 192 pages that load it. Sends GA4 `app_store_click` and the site counter `/api/track` event `tab_click` with meta `app-store:<ios/android>:<source>` (track.js is protected, so an allowed event name is reused) | `git checkout 1c704e0 -- assets/js/dv-analytics.js` |
| `parking-ticket-dispute-letter/index.html`: each built letter also sends `dispute_generated` with meta `web:<kind>:<reason>` (also pings Telegram like the in-app builder) | `git checkout 1c704e0 -- parking-ticket-dispute-letter/index.html` |
| `api/stats.js`: new `appStore` and `letters` blocks (today / 7d / 30d / all, by source, web vs app); app-store clicks no longer pollute "top tabs" | `git checkout 1c704e0 -- api/stats.js` |
| `analytics.html`: two tile rows + two bar lists for those counters | `git checkout 1c704e0 -- analytics.html` |
| `api/stats.js` paging fix: Supabase returns max 1000 rows per request, so the dashboard only ever saw the last ~2 weeks ("all-time" = 1000). Now reads in pages of 1000 (6,643 rows since 11 May 2026). Note: one test App Store click tagged `qa-test` was sent on 18 Dec to verify the counter | `git checkout 5132de3 -- api/stats.js` |

## 18 Dec 2026: ticket scanner - parking verdict, fees, counters

Problem (Eugen's test scan + data): 6 of 9 scans in the last 30 days were parking tickets and all got "Worth a look" with a lawyer as the main action. Toronto tickets print no due date, so a 6-month-old ticket still showed "pay $75 online". The fee ladder still had the old $15.39 / $32.10.

| Change | Undo |
|---|---|
| `assets/js/scanner.js`: plain parking / meter tickets get our own verdict (no AI one-liner): "Pay it yourself" with "Pay it online" (toronto.ca) + "Dispute it free" (letter generator); lawyer block becomes optional. Toronto age from the issue date: day 1-15 normal, last 3 days "days left", 16-60 "Late fees added" (extension till day 60), 60+ "Plate denial" with ServiceOntario button, owed-today amount, current fee row highlighted. Tracking now goes through dv-analytics (session id + GA4) and only uses event names /api/track accepts (ticket_saved -> reminder_added, partner_contact_* -> expert_contact); new clicks: scan_cta `verdict-pay*` / `verdict-dispute` | `git checkout e31e9e8 -- assets/js/scanner.js` |
| `assets/js/ontario.js`: Toronto ladder 15.77 / 32.90 (By-law 1120-2026); municipality match ignores "City of" / "Town of" / ", ON" | `git checkout e31e9e8 -- assets/js/ontario.js` |
| `assets/css/scan-widget.css`: `.pk-actions`, `.pk-pro` | `git checkout e31e9e8 -- assets/css/scan-widget.css` |
| `assets/js/dv-analytics.js`: internal `page_view` on every page without its own tracker (blog, tools, signs, recalls...) | `git checkout e31e9e8 -- assets/js/dv-analytics.js` |
| `api/stats.js` + `analytics.html`: scanner funnel (30 days + all-time), scan verdicts, top pages (30 days) | `git checkout e31e9e8 -- api/stats.js analytics.html` |
