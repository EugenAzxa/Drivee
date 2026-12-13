# 2026-12-13 — Meta (Facebook & Instagram) Ads + Pixel + CAPI

Everything for Meta Ads lives here so it can be removed in one go.
This folder is excluded from the website deploy (`.vercelignore`).

- Plan: `DRIVEE-META-ADS-SETUP-GUIDE.md` (Stages 0–6)
- Code goes on branch `feat/meta-pixel-capi` (not merged yet).

## Code changes (branch `feat/meta-pixel-capi`)

Full diff: `code.patch`. File list: `files-changed.txt`.

| What | Where |
|---|---|
| Meta pixel (ID 2936583686712341): PageView everywhere, ViewContent on /report, Search on VIN check, InitiateCheckout on buy click, Purchase (eventID = Stripe session id, once per session). Never on /vin-admin. `fbclid` saved 90 days, `dvAds.metaIds()` → fbc/fbp. | `assets/js/dv-analytics.js` |
| Checkout sends fbc/fbp/page URL; Stripe session metadata gets `meta_fbc`, `meta_fbp`, `meta_source_url`, `meta_ip`, `meta_ua` | `report.html`, `vin-report.html`, `lib/vin-api-checkout.js` |
| Server-side Purchase via Conversions API on paid Drivee sessions only (after `isDriveeSession`), live mode only, hashed email, 4s timeout, never fails the webhook. Env: `META_PIXEL_ID`, `META_CAPI_ACCESS_TOKEN`, optional `META_TEST_EVENT_CODE` | `api/stripe-webhook.js` |
| Domain verification meta tag | `index.html` |
| Privacy policy: new "Meta (Facebook and Instagram) pixel" section, date → 13 Dec 2026 | `privacy.html` |

Protected files untouched; no new files in `api/` (still 12); no npm installs.


- Quick off switch: set `META_PIXEL_ID` to `''` in `assets/js/dv-analytics.js` and remove `META_PIXEL_ID` / `META_CAPI_ACCESS_TOKEN` from Vercel → no Meta calls.
- Full revert after merge: `git revert <merge commit>`.
- Full revert from this folder on any checkout: `git apply -R _changes/2026-12-13-meta-ads/code.patch`.
- Remove this folder: `rm -rf _changes/2026-12-13-meta-ads`.

## Account changes (outside the code) — and how to undo

| Service | What was done | Undo |
|---|---|---|
| Meta pixel (OLD, unused) | Pixel/dataset **2099120187413637** created 2026-12-13 on ad account 3103839483253027 (via Page "Create ad" screen) | Events Manager → dataset → Settings → remove from ad account / disconnect. A pixel can't be fully deleted; unused it does nothing. |
| Meta ad account | **Drivee - CAD**, ID **1178999187857197**, CAD, America/Toronto, inside portfolio "Eugen" (1322355148507282), created 2026-12-13. Payment: Visa added by Eugen (default, automatic payments, billing threshold CA$3). | Can't be removed from the portfolio. Business Settings → Ad accounts → Drivee - CAD → Deactivate (closes it, no spend). |
| Meta pixel (FINAL) | Dataset **drivee.ca website**, ID **2936583686712341**, owned by portfolio "Eugen", CAPI toggle on for portfolio, connected to ad account 1178999187857197. Created 2026-12-13. **This is the ID used in code.** | Remove from code (set ID ''), then Business Settings → Datasets → drivee.ca website → Connected assets → remove ad account. |
| Meta domain | drivee.ca added to portfolio "Eugen" (domain ID 2044203842911642), **Verified** 2026-12-13 after PR #7 deploy. Method: meta tag `facebook-domain-verification` = `zkwjse4tyt9zsjjkp5uk4avzflxe5a` in `<head>` of index.html (on branch feat/meta-pixel-capi), then click Verify domain. | Business Settings → Domains → drivee.ca → Remove; delete the meta tag from index.html. |
| Meta partner invite | 2026-12-13 invite sent to contactusmdp@gmail.com: portfolio "Eugen" Full access (Everything) + Drivee Page Full access + Drivee - CAD Full access. Expires in 30 days. Not included: Instagram @drivee_ca (shares permissions with "Ezhenka World" Page), pixel (covered by portfolio full access). | Business Settings → Users → People → contactusmdp → Remove (or cancel pending invite). |
| Meta pixel settings | On pixel 2936583686712341: Automatic website matching (advanced matching) → ON, then turned **OFF** later on 2026-12-13 (it scraped drivee.canada@gmail.com from the page and attached it to every visitor; CAPI still sends the real buyer email hash); "Conversions API with Meta" → Connect now → active (2026-12-13). Already on by default: first-party cookies, "automatically include more page info", on-device conversion measurement. | Events Manager → drivee.ca website → Settings → turn the same switches Off / Disconnect. |
| Meta dataset access | 2026-12-13: Elliot Blanchfield assigned **Full access** (Manage events dataset) on dataset drivee.ca website 2936583686712341 (Business Settings → Data sources → Datasets & pixels → Assign people). | Same page → People → Elliot Blanchfield → trash icon (Remove). |
| Vercel env | `META_PIXEL_ID` = 2936583686712341 added to Production + Preview (2026-12-13). `META_CAPI_ACCESS_TOKEN` added by Eugen as Secret, Production + Preview, and in .env.local (2026-12-13). Token made in Events Manager → drivee.ca website → Settings → Conversions API → direct integration with Dataset Quality API. | `vercel env rm META_PIXEL_ID production` / `preview` (with VERCEL_ORG_ID/PROJECT_ID), same for the token. |
| Meta business portfolio | "Drivee" created 2026-12-13 by Eugen (no assets yet — Page claim failed: signed-in profile lacks full control; Page full control = Nelson Sorgir, drivee.canada@gmail.com) | Business Settings → Business info → Permanently delete business (Page/ad account return to the owner's profile) |

## Progress log

| Stage | Status | Notes |
|---|---|---|
| 4 Deploy | done | PR #7 merged 2026-12-13 (merge 2463d6a), live on www.drivee.ca. Domain drivee.ca → Verified. |
| 5 Live check | partial | Live report.html: pixel 2936583686712341 loaded, _fbp cookie set, fbq eventCount 5 (PageView/ViewContent/Search…), events routed via Meta's "Conversions API with Meta" relay (mpc-prod-…run.app). vin-admin loads no analytics. Purchase test skipped by Eugen. Temporary META_TEST_EVENT_CODE (TEST31572) added then REMOVED from Vercel Production, prod redeployed. One live $17 Stripe checkout opened during the test and abandoned (owner gets an ABANDONED email). Automatic advanced matching picked up drivee.canada@gmail.com from the page as the visitor email → switched OFF 2026-12-13. |
| 0 Chrome inspection | in progress | Chrome connected, signed into Meta. Page "Drivee.ca Automotive Service Company For All Car Brands" page_id 108802352080032 (guide had 100088686670103, likely its profile id — to confirm), 25 followers, has posts, no Instagram. Ad account 3103839483253027 (no name, looks personal / no portfolio). Settings + ad account details pages stuck loading. |
| 0 (cont.) | done-ish | Ad account 3103839483253027 = CAD. No Meta pixel yet ("Get Started" shown). No payment method yet. Quick-ad screen defaults: URL http://Drivee.ca/, headline too long (61/25), Meta suggests "Employment" special category because of Page category — Drivee is not employment, Page category should be fixed. WhatsApp contact (647) 608-2988 attached. Nothing published. |
| 2 Pixel | created | Meta pixel / dataset ID **2099120187413637** (public, safe to store), created 2026-12-13 via Create-ad screen on ad account 3103839483253027. Code not on site yet. CAPI "Connect now" not clicked (needs terms OK). Page is under "Other assets" in Business Suite = no business portfolio yet → domain verification not possible until one exists. |
| 1 Portfolio check | found | Drivee Page is ALREADY owned by business portfolio **"Eugen" (ID 1322355148507282)**. Full control: Eugen Kozulski. Partial: Apo Kareem. Not in portfolio: Nelson Sorger. "Eugen" portfolio has no ad accounts. The new empty "Drivee" portfolio was created from the earlier Chrome profile (to confirm which) — likely not needed → candidate for deletion. |
