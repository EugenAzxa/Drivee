# Drivee Canada — Interactive Chrome-Driven Meta (Facebook & Instagram) Ads + Pixel + CAPI Setup Guide (for Claude Code)

> **How to use this file with Claude Code:**
> 1. Make sure **Claude Code's Chrome browser control** (e.g., Claude in Chrome / browser MCP) is connected to your normal Chrome window where you are signed into your **one real primary Facebook profile**, **Vercel**, your **DNS provider** for `drivee.ca`, and **Google Analytics (GA4)**.
> 2. Drop this file into the `EugenAzxa/Drivee` repo (or paste it directly into **Claude Code**) and send:
>
> *"Read `DRIVEE-META-ADS-SETUP-GUIDE.md` and execute it interactively with me, one stage at a time (Stage 0 → Stage 6). Take control of my Chrome browser to inspect my existing Meta assets, connect & audit our existing Drivee Facebook Page (`100088686670103` — do NOT create a duplicate), and configure the Ad Account, Domain verification, Pixel/Dataset, Vercel env vars, Business Portfolio full-admin Partner invite, and live Test Events checks. Stop at every `STOP & ASK EUGEN` checkpoint (and whenever login, 2FA, CAPTCHA, or credit card entry is needed) and do not skip any verification gate."*

---

## Claude Code Operating Rules (Read First)

1. **Take Control of Chrome — Do the Clicks Yourself:**
   - Do **not** just print long manual tutorials for Eugen to click through. Use your Chrome browser control tools to inspect his logged-in tabs and actively create/configure the **Drivee Facebook Page**, **Business Ad Account**, **Domain verification**, **Dataset (Pixel)**, **Vercel Environment Variables**, **GA4 Unwanted Referrals**, **Partner Invite**, and **Events Manager Test Events** verification.
   - If Chrome browser control is not connected yet, tell Eugen how to enable/connect it before starting Stage 0 (only fall back to manual click-by-click guidance if Eugen explicitly asks you to).
2. **Strict Human-in-the-Loop Boundaries (Never Bypass or Ask for Secrets in Chat):**
   - **Pause and ask Eugen to act directly in Chrome** whenever any of these appear:
     - Logging into Facebook, Vercel, DNS, Stripe, or GA4.
     - Any **2-Factor Authentication (2FA)** prompt, **CAPTCHA**, or identity check.
     - Entering **credit card / billing details** (never ask for card numbers in chat).
   - **Never expose secrets:** Never print `META_CAPI_ACCESS_TOKEN` in chat, logs, screenshots, or tracked git files. Either pause for Eugen to copy-paste the generated token directly from Meta Events Manager into Vercel's masked Environment Variables field, or verify it is saved as **Sensitive** without echoing it.
   - **Confirm before irreversible clicks:** Get a quick "go" from Eugen before clicking final submit on: creating an Ad Account (locked Currency/Timezone), sending the Partner invite, adding DNS records, deploying to Vercel Production, or placing a live test checkout.
3. **Interactive, Stage-by-Stage Execution:**
   - Run **one stage at a time** (Stages `0` → `6`). At every `STOP & ASK EUGEN` checkpoint, ask concise questions, report what you saw/did in Chrome, and **wait for his reply** before advancing.
4. **Hard Codebase Guardrails for `EugenAzxa/Drivee`:**
   - **NEVER** modify the 10 protected parking/ticket files:
     `app.html`, `account.html`, `mechanic.html`, `enforcement-map.html`, `vercel.json`, `sw.js`, `api/scan-ticket.js`, `api/claude.js`, `api/track.js`, `api/lead.js`.
   - **NEVER** add new files inside `api/` — Drivee runs on Vercel Hobby at **12/12 serverless functions**. Reuse existing files (`assets/js/dv-analytics.js`, `lib/vin-api-checkout.js`, `api/stripe-webhook.js`, `report.html`, `vin-report.html`).
   - **NEVER** run `npm install` or add npm dependencies — use Node >= 18 built-ins (`crypto`, `fetch`) and browser CDN snippets only.
   - **NEVER** load Meta Pixel on `/vin-admin.html`.
   - **ALWAYS** keep the shared-Stripe filter (`isDriveeSession(obj)`) intact in `api/stripe-webhook.js` so other businesses sharing the Stripe account never fire events into Drivee's Meta Pixel.
   - Work on a dedicated feature branch (e.g., `feat/meta-pixel-capi`), verify on Vercel Preview/Production, and run `npm run check:all` before merging.
5. **Verification Discipline:** Installing a pixel is **not** proof it works. Do not mark setup complete until every event (`PageView`, `ViewContent`, `Search`, `InitiateCheckout`, and deduplicated Browser + Server `Purchase`) is confirmed in **Meta Events Manager → Test Events**.

---

## Quick Reference: Existing / Non-Drivee Facebook Accounts (Decision Matrix)

Eugen may already have a Facebook account, Business Portfolio, Ad Account, or Page under a **different name** (not `Drivee`, e.g., his personal name or `Azxa`). Apply this exact matrix when inspecting Chrome in Stage 0:

| Meta Layer Under a Non-Drivee Name | Action | Why |
|---|---|---|
| **1. Eugen's real personal Facebook profile (his real name) or an existing Meta Business Portfolio (e.g., `Azxa`)** | **REUSE IT (Preferred!)** | Buyers **never** see your personal profile name or Business Portfolio name. An older, established profile + Business Portfolio with clean billing history has **much lower ban risk** than creating a brand-new one. |
| **2. Existing Business Ad Account under another business name** | **Create a dedicated `Drivee - CAD` Ad Account** inside the existing Business Portfolio *(Fallback: reuse existing only if Meta enforces a 1-ad-account cap AND you attach a **separate, dedicated `drivee.ca` Pixel/Dataset** — never share a Pixel across unrelated businesses!)* | Ad Account names are private, **but** currency (`CAD` vs `USD`) and timezone are locked permanently, and mixing conversion data across unrelated businesses ruins Meta optimization. |
| **3. Existing dedicated Drivee Facebook Page (`https://www.facebook.com/profile.php?id=100088686670103`)** | **REUSE & CONNECT IT (Do NOT create a duplicate!)** | Drivee already has a dedicated Page (ID `100088686670103`). Connect/claim it inside the Business Portfolio if not linked yet, audit it in Chrome, and only fill in missing details (logo, cover, `drivee.ca` links, privacy URL, starter posts). Never run Drivee ads from an unrelated brand's Page. |
| **4. A *second* / alt / burner personal Facebook login** | **STOP — DO NOT USE IT** | Meta permits **one personal profile per person**. Running ads from an alt/burner personal login triggers instant identity checks or permanent bans. Switch Chrome to Eugen's **one real primary Facebook profile** (matching his ID & card, with 2FA enabled). |

### Anti-Suspension Hygiene (Check Before Clicking Anything in Meta)
- **2-Factor Authentication (2FA)** must be ON for both Eugen's and his partner's Facebook profiles before sending invites.
- **Turn OFF any VPN** while creating Meta assets or adding a payment card.
- Use a **real credit card** matching Eugen's name and billing country (never prepaid/virtual cards).
- Never claim *"100% Free VIN Report"* in posts or ads when full reports are `$17 CAD`, and never impersonate CARFAX or use CARFAX's logo.

---

## Stage 0 — Chrome Inspection & Pre-Flight Discovery

**Goal:** Inspect what Eugen already has in Meta via Chrome, verify we are on his **one real primary Facebook profile**, and avoid duplicate accounts, duplicate pixels, or instant Meta bans.

### `CLAUDE IN CHROME`
1. Confirm your Chrome browser control is active.
2. Open/inspect **`https://business.facebook.com/settings`** in Eugen's Chrome window:
   - If Facebook asks to log in or complete 2FA, **pause** and ask Eugen to sign into his **one real primary personal Facebook profile** (not a secondary/alt profile).
   - Check and note down what already exists:
     - Existing **Business Portfolio(s)** (name + `business_id` from URL).
     - Existing **Facebook Page(s)** — specifically verify whether our existing **Drivee Page (`https://www.facebook.com/profile.php?id=100088686670103`, ID `100088686670103`)** is already linked inside this Business Portfolio.
     - Existing **Ad Account(s)** (names, `act_...` IDs, currency, timezone, status).
     - Existing **Datasets / Pixels** under **Data sources → Datasets** (confirm whether any pixel already exists for `drivee.ca`).
     - Existing **Verified Domains** under **Brand safety and suitability → Domains**.
3. Check if Eugen already has logged-in tabs for **Vercel** (`Drivee` project), his **DNS provider** for `drivee.ca`, and **GA4** (`G-JSWWRDD7SN`).

### `STOP & ASK EUGEN`
Report the exact existing Meta assets you saw in Chrome, then ask Eugen to confirm in one batch:

1. **Primary Facebook Profile Check:** Confirm the Facebook profile currently signed into Chrome is your **one real primary personal Facebook profile** (not a secondary/alt account), has **2-Factor Authentication (2FA) turned ON**, and your **VPN is OFF**.
2. **Existing Business Portfolio:** *(If one exists, e.g., `Azxa`)* Confirm we should **reuse this existing Business Portfolio** and keep all Drivee assets cleanly inside it. *(If none exists, confirm creating a new Business Portfolio named `Drivee`.)*
3. **Existing Drivee Facebook Page (`100088686670103`):** Confirm `https://www.facebook.com/profile.php?id=100088686670103` is the official Drivee Page we should connect to this Business Portfolio (we will **not** create a duplicate Page). Let me know if it's OK for me to audit it in Stage 1 and fill in any missing website/privacy links, logo/cover, or starter posts.
4. **Instagram Account:** Do you want to connect an existing Drivee Instagram account now, or skip IG for initial testing? *(Note: Meta can still deliver Instagram Feed/Reels/Stories ads using just the Drivee Facebook Page.)*
5. **Existing Tracking Check:** Confirm no other Meta Pixel, CAPI, or Zapier/Make flow is already firing events for `drivee.ca`.
6. **Partner Invite Email & Tabs:** Confirm sending the Meta invite to **`contactusmdp@gmail.com`** (*note: Meta Business Portfolio invites do not need to match the recipient's Facebook login email — clicking the invite link binds full admin access to whichever real Facebook profile accepts it*). Also confirm you can open/sign into **Vercel** and `drivee.ca`'s **DNS provider** in Chrome when needed in Stages 1–2.

**Stage 0 Gate:** Proceed to Stage 1 only after Chrome is on Eugen's real primary Facebook profile and Eugen answers all 6 items.

---

## Stage 1 — Connect Existing Drivee Page, Business Ad Account & Verify `drivee.ca` (in Chrome)

**Goal:** Inside Eugen's Business Portfolio (reused or newly created), connect & audit the existing dedicated **Drivee Facebook Page (`https://www.facebook.com/profile.php?id=100088686670103`)**, set up a dedicated **`Drivee - CAD`** Business Ad Account (`CAD` / `America/Toronto`), and verify `drivee.ca`.

### `CLAUDE IN CHROME` — Step 1A: Business Portfolio
- If reusing an existing Business Portfolio (e.g., `Azxa`), stay inside it and record its **Business Portfolio ID** (`business_id=...`).
- If none exists, go to `https://business.facebook.com` → **Create a Business Portfolio** (Name: `Drivee`, business email from Stage 0). Pause if Meta asks Eugen to verify his email link.

### `CLAUDE IN CHROME` — Step 1B: Connect & Audit Existing Drivee Facebook Page (`100088686670103`)
*(Do **NOT** create a duplicate Drivee Facebook Page — use `https://www.facebook.com/profile.php?id=100088686670103`.)*

1. Check **Business Settings → Accounts → Pages**:
   - If `https://www.facebook.com/profile.php?id=100088686670103` is already listed, confirm Eugen has **Full control**.
   - If it is **not** listed yet, click **Add → Add a Page**, paste `https://www.facebook.com/profile.php?id=100088686670103` (or search its Page name / ID `100088686670103`), claim/connect it into the Business Portfolio, and assign Eugen **Full control**.
2. Open **`https://www.facebook.com/profile.php?id=100088686670103`** in Chrome and audit it — **only propose/fill what is missing** (do not overwrite existing branding without Eugen's OK):
   - **Profile Picture (`512×512`):** `<repo>/assets/icons/icon-512.png` (only if missing/blank)
   - **Cover Photo (`1200×630`):** `<repo>/og-image.png` (only if missing/blank)
   - **Website:** `https://www.drivee.ca/report.html` *(or `https://www.drivee.ca`)*
   - **Privacy Policy:** `https://www.drivee.ca/privacy.html`
   - **Public Email & Service Area:** `drivee.canada@gmail.com` (or Eugen's confirmed email), `Canada`
   - **Action / CTA Button:** `Learn More` → `https://www.drivee.ca/report.html`
   - **Posts Check:** Confirm the Page has at least **2–3 real posts** so Meta's automated ad review doesn't flag an empty Page. If empty or sparse, ask Eugen's OK and publish 2–3 compliant starter posts:
     - **Post 1:** *"Buying a used car in Canada? Run a free 17-character VIN decode at https://www.drivee.ca/report.html to verify vehicle specs and Transport Canada recalls — then unlock full accident, salvage, auction photo & odometer history starting at $17 CAD."*
     - **Post 2:** *"Used-car tip for Facebook Marketplace buyers: always ask the seller for the 17-character VIN before driving across town for a viewing. Check title branding, past auction records, and mileage consistency upfront at https://www.drivee.ca/report.html."*
     - **Post 3:** *"Shopping more than one used vehicle? Drivee's 3-Report Bundle ($39 CAD) lets you check up to 3 VINs with instant web & PDF reports — one-time payment, no recurring subscription. https://www.drivee.ca/report.html"*

### `CLAUDE IN CHROME` — Step 1C: Instagram Account *(Optional)*
- If Eugen chose in Stage 0 to connect a Drivee Instagram Professional account, connect it via **Business Settings → Accounts → Instagram accounts → Add**.
- Otherwise skip — Meta will run Instagram placements through the `Drivee` Facebook Page automatically.

### `CLAUDE IN CHROME` — Step 1D: Create Dedicated Business Ad Account (`Drivee - CAD`)
1. Go to **Business Settings → Accounts → Ad accounts → Add → Create a new ad account**.
2. Fill in:
   - **Ad account name:** `Drivee - CAD`
   - **Time zone:** `(GMT-05:00) America/Toronto` *(locked permanently!)*
   - **Currency:** `CAD - Canadian Dollar` *(locked permanently!)*
   - **Used for:** `My business (<Business Portfolio Name>)`
3. **Pause for 1-line OK from Eugen** before clicking final **Create ad account**, then assign Eugen **Full control**.
4. **If Meta blocks creating a 2nd Ad Account** (common cap on newer Business Portfolios before first billing threshold):
   - **STOP and inform Eugen.** Check his existing Business Ad Account's currency, timezone, and whether any other business is actively running conversion ads on it. Only reuse it temporarily if Eugen approves AND we bind a **brand-new dedicated `drivee.ca` Dataset/Pixel** in Stage 2 (never mix Pixels!).
5. Open **Billing & payments** for the Ad Account and **pause for Eugen to enter his real credit card directly in Chrome** *(never type or ask for credit card details in chat)*.

### `CLAUDE IN CHROME` — Step 1E: Verify Domain `drivee.ca`
1. Go to **Business Settings → Brand safety and suitability → Domains → Add → Create a new domain → `drivee.ca`**.
2. Select the **DNS TXT record** option and copy the `facebook-domain-verification=...` value.
3. Open Eugen's **DNS provider** tab in Chrome (Vercel DNS / Cloudflare / registrar), show Eugen the exact TXT record to be added (`Host: @` / `drivee.ca`, `Type: TXT`, `Value: facebook-domain-verification=...`), get his quick OK, and add/save it.
4. Wait 1–2 minutes, switch back to Meta Business Settings, and click **Verify domain** until `drivee.ca` shows **Verified** (green).

### `STOP & ASK EUGEN`
Show Eugen a clean summary of everything you just created/verified in Chrome:
1. **Business Portfolio:** Name + ID (reused or newly created).
2. **Drivee Facebook Page:** Live URL + confirmation logo (`icon-512.png`), cover (`og-image.png`), website/privacy links, and starter posts are live.
3. **Ad Account:** ID (`act_XXXXXXXXXX`), confirmed **Currency** (`CAD` preferred) & **Time zone** (`America/Toronto`), and ask Eugen to confirm his **payment card is saved** in Billing & payments.
4. **Domain `drivee.ca`:** Confirmed **Verified** (green).
5. Ask: *"Everything in Stage 1 look right to move to Stage 2 (Pixel/Dataset + CAPI token + Vercel env vars)?"*

**Stage 1 Gate:** Do not proceed until the `Drivee` Facebook Page is live, the Ad Account has a valid payment card, and `drivee.ca` is Verified.

---

## Stage 2 — Create Dedicated Meta Dataset (Pixel), CAPI Token, Vercel Env Vars & GA4 Fix (in Chrome)

**Goal:** Create **one dedicated** Dataset (Pixel) for `drivee.ca`, link it to the `Drivee` Ad Account, turn on Automatic Advanced Matching, generate the server-side CAPI token, store env vars in Vercel, and fix GA4 Stripe referral attribution.

*(Note: Meta renamed "Pixel" to **Dataset**. Dataset ID and Pixel ID are the exact same 15–16 digit number. NEVER share a Dataset/Pixel with another business.)*

### `CLAUDE IN CHROME`
1. Open **All tools → Events Manager** (confirm the correct Business Portfolio is selected top-left).
2. Check **Data sources**:
   - If a dedicated `drivee.ca` dataset already exists, reuse it (do not create a duplicate).
   - Otherwise click **Connect data → Web → Connect**, name it **`drivee.ca website`**, and choose manual setup (Meta Pixel only — skip partner integrations).
3. Open **`drivee.ca website` → Settings**:
   - Copy the **15–16 digit Dataset ID (Pixel ID)** (public — safe to record).
   - Toggle **Automatic Advanced Matching = ON** (free; lifts match quality).
   - Scroll to **Conversions API → Set up direct integration → Generate access token**.
   - **Secret-Handling Rule:** Pause here and have Eugen click **Generate access token**, copy it to his clipboard, and paste it directly into Vercel in Step 5 below — **do NOT paste or print the raw token in chat or git**.
4. Open **Business Settings → Data sources → Datasets → `drivee.ca website` → Connected assets → Add assets** and connect the Dataset to the **`Drivee - CAD`** Ad Account (and verify Eugen has Manage permissions).
5. Open Eugen's **Vercel Dashboard → Project `Drivee` → Settings → Environment Variables** tab:
   - Add **`META_PIXEL_ID`** = `<15–16 digit Dataset ID>` (checked for **Production** and **Preview**).
   - Add **`META_CAPI_ACCESS_TOKEN`** (checked for **Production** and **Preview**, marked **Sensitive**) — let Eugen paste the token straight into the masked input field and save.
6. *(Bonus GA4 attribution fix while in Chrome)* Open **GA4 (`G-JSWWRDD7SN`) → Admin → Data streams → `drivee.ca` → Configure tag settings → Show more → List unwanted referrals**:
   - Add **`checkout.stripe.com`** (Match type: *Referral domain contains*) and **Save** so Stripe Checkout returns never overwrite Meta or Google attribution.

### `STOP & ASK EUGEN`
Confirm with Eugen before writing any code:
1. Show the **15–16 digit `META_PIXEL_ID`** you recorded and confirm **Automatic Advanced Matching is ON** and the Dataset is connected to the `Drivee` Ad Account.
2. Ask Eugen to confirm **`META_PIXEL_ID`** and **`META_CAPI_ACCESS_TOKEN`** are both saved in **Vercel Production & Preview Environment Variables**.
3. Confirm whether **`checkout.stripe.com`** was added to GA4 Unwanted Referrals (done / skipped).

**Stage 2 Gate:** Do not move on until you have the exact 15–16 digit numeric Pixel ID and both Vercel env vars are saved.

---

## Stage 3 — Grant Full Admin Rights to Partner (`contactusmdp@gmail.com`) in Chrome

**Goal:** Give `contactusmdp@gmail.com` **full admin rights (`Full control — Everything`)** across the Business Portfolio and every Drivee asset so they can manage ads, billing/settings, creatives, domain/pixel diagnostics, and audiences end-to-end without sharing Eugen's personal login. *(Note: Eugen already sent a direct Facebook Page admin invite for `100088686670103`, which only grants Page access — this Business Settings invite is still required to grant Business Portfolio, Ad Account, and Pixel/Dataset access!)*

### `CLAUDE IN CHROME`
1. Open **Business Settings → Users → People → Invite people**.
2. Enter **`contactusmdp@gmail.com`** (confirmed in Stage 0).
3. Under **Assign business portfolio access**, toggle **Full control → Everything** *(full Admin rights to manage the Business Portfolio, settings, people, and assets — also toggle **Manage** under Advanced Options / Finance if shown)*.
4. In the **Assign business assets** step of the same wizard, select **Full control** on **every Drivee asset**:
   - **Ad Account (`Drivee - CAD` or chosen Ad Account):** **Full control** (`Manage ad account`)
   - **Facebook Page (`Drivee` — ID `100088686670103`):** **Full control** (`Everything`)
   - **Instagram Account** *(if connected in Stage 1C)*: **Full control** (`Everything`)
   - **Dataset / Pixel (`drivee.ca website`):** **Full control** (`Manage event dataset`)
5. **Pause and show Eugen the invite summary** (confirming `contactusmdp@gmail.com` and that `Full control` / Admin is toggled ON for Business Portfolio + Ad Account + Drivee Page + Dataset) — after his quick OK, click **Send invitation**.

### `STOP & ASK EUGEN`
1. Confirm the invite was sent to **`contactusmdp@gmail.com`** with **Full control (Admin rights)** on the Business Portfolio, Ad Account, `Drivee` Page, `drivee.ca website` Dataset (and IG if connected).
2. Remind Eugen to tell his partner: *"Open the Meta invite link sent to `contactusmdp@gmail.com` while logged into your real personal Facebook profile (with 2FA turned ON) — it works even though your Facebook login email is different."*
3. Ask: *"Ready for Stage 4 — implementing the Browser Pixel + Server CAPI code on a new git branch?"*

---

## Stage 4 — Code Implementation (Browser Meta Pixel + Server-Side Meta CAPI)

**Goal:** Wire Browser Meta Pixel + Server-Side Meta Conversions API (CAPI) cleanly into Drivee's existing codebase with **exact `event_id` deduplication** and **zero impact on parking/ticket files or non-Drivee Stripe orders**.

### Architecture & Event Map (Agent Implementation Spec)

| Funnel Moment | Meta Standard Event | Sender(s) | Key Parameters & Guardrails |
|---|---|---|---|
| Any page load (except `/vin-admin.html`) | `PageView` | Browser (`dv-analytics.js`) | Loaded once via `fbevents.js` |
| `/report.html` page load | `ViewContent` | Browser (`dv-analytics.js`) | `{ content_name: 'Drivee VIN Report', content_type: 'product' }` |
| Free VIN decode (`vin_check`) | `Search` | Browser (`dv-analytics.js`) | `{ content_category: 'vin_lookup' }` (for retargeting Custom Audiences) |
| Buy button click (`report_buy_click`) | `InitiateCheckout` | Browser (`dv-analytics.js`) | `{ value, currency: 'CAD', content_ids: [tierId], content_type: 'product' }` |
| **Confirmed paid Stripe order** | **`Purchase`** | **BOTH Browser (`/vin-report.html` after `paid: true`) AND Server (`api/stripe-webhook.js` on `checkout.session.completed`)** | **Exact same `event_id = session.id` (`cs_live_...`) and exact same `event_name = 'Purchase'` on both sides so Meta deduplicates cleanly!** |

### Exact File Changes for Claude Code

Create a branch (`git checkout -b feat/meta-pixel-capi`) and inspect each file before editing:

1. **`assets/js/dv-analytics.js`**
   - Add `var META_PIXEL_ID = '<15-16 digit ID from Stage 2>';` (when empty, do zero Meta network calls).
   - Load `https://connect.facebook.net/en_US/fbevents.js` **once** (guard against double init and never run on `/vin-admin.html`), then call:
     ```js
     fbq('init', META_PIXEL_ID);
     fbq('track', 'PageView');
     ```
   - If `location.pathname` ends with `/report.html`, also fire:
     ```js
     fbq('track', 'ViewContent', { content_name: 'Drivee VIN Report', content_type: 'product' });
     ```
   - Extend `CLICK_KEYS` to include `'fbclid'` (saved in `localStorage` for 90 days with timestamp `t`).
   - Add helper `dvAds.metaIds()` returning `{ fbc, fbp, sourceUrl }`:
     - Read `_fbc` and `_fbp` from `document.cookie`.
     - If `_fbc` cookie is missing but stored `fbclid` exists, synthesize `'fb.1.' + stored.t + '.' + stored.v`.
     - `sourceUrl`: `location.href.slice(0, 450)`.
   - Inside `dvGa(event, meta)`:
     - When `event === 'vin_check'`, fire `fbq('track', 'Search', { content_category: 'vin_lookup' })`.
     - When `event === 'report_buy_click'`, fire `fbq('track', 'InitiateCheckout', { currency: 'CAD', content_type: 'product' })` (attach numeric `value` and `content_ids` when available).
   - Inside `dvAds.purchase(o)` (already guarded by `localStorage` `dv_conv_<sessionId>` and only triggered after `/api/order-status` confirms `paid: true`):
     - Fire:
       ```js
       if (META_PIXEL_ID && typeof window.fbq === 'function') {
         window.fbq('track', 'Purchase', {
           value: value,
           currency: currency,
           content_ids: [o.tierId || 'single'],
           content_type: 'product'
         }, { eventID: o.sessionId });
       }
       ```

2. **`report.html` + `lib/vin-api-checkout.js`**
   - In `report.html`, when posting to `/api/order-status?op=checkout`, include `meta: (window.dvAds && window.dvAds.metaIds) ? window.dvAds.metaIds() : {}`.
   - In `lib/vin-api-checkout.js`, safely read `body.meta` and request headers, and store sanitized values in Stripe Checkout Session `metadata` (each value <= 500 chars):
     - `meta_fbc`: valid `fb.*` string if present
     - `meta_fbp`: valid `fb.*` string if present
     - `meta_source_url`: `https://...` (<= 450 chars)
     - `meta_ip`: first IP from `x-forwarded-for` (or `req.socket.remoteAddress`)
     - `meta_ua`: `user-agent` header (<= 250 chars)

3. **`api/stripe-webhook.js`**
   - Add a helper `sendMetaCapiPurchase(session)` using Node built-ins `crypto` + `fetch`:
     - Only runs when `process.env.META_PIXEL_ID` and `process.env.META_CAPI_ACCESS_TOKEN` are set.
     - **ONLY** called inside the confirmed `checkout.session.completed` handler **after** `isDriveeSession(obj)` returns `true` (never for other businesses on the shared Stripe account!).
     - Wrap in `try/catch` with a short timeout (`AbortSignal.timeout(4000)`) so a Meta API hiccup **never** causes Stripe webhook retries or delays buyer report emails.
     - Normalize and SHA-256 hash customer email (`email.trim().toLowerCase()`).
     - POST JSON to `https://graph.facebook.com/v21.0/${META_PIXEL_ID}/events?access_token=${META_CAPI_ACCESS_TOKEN}`:
       ```json
       {
         "data": [
           {
             "event_name": "Purchase",
             "event_time": 1700000000,
             "event_id": "cs_live_...",
             "action_source": "website",
             "event_source_url": "https://www.drivee.ca/report.html",
             "user_data": {
               "em": ["<sha256_normalized_email>"],
               "fbc": "<meta_fbc>",
               "fbp": "<meta_fbp>",
               "client_ip_address": "<meta_ip>",
               "client_user_agent": "<meta_ua>"
             },
             "custom_data": {
               "value": 17,
               "currency": "CAD",
               "content_ids": ["single"],
               "content_type": "product"
             }
           }
         ]
       }
       ```
     - Attach `"test_event_code": process.env.META_TEST_EVENT_CODE` **only** when that env var is non-empty.
     - Log only status/success/error summary (never log raw tokens or PII).

4. **Local Safety Checks:**
   - Run `npm run check:all` and confirm **all gates pass**, `git diff --stat` touches **zero** protected parking/ticket files, and **zero** new files were added inside `api/`.

### `STOP & ASK EUGEN`
Show Eugen the `git diff --stat` and `npm run check:all` output, then ask:
1. Approve pushing/merging `feat/meta-pixel-capi` to deploy to Production so we can run live end-to-end verification in **Meta Events Manager → Test Events**?
2. Confirm I should grab the temporary **`TESTxxxxx`** code from Events Manager in Chrome and add `META_TEST_EVENT_CODE` in Vercel Production for the live Stage 5 test (then remove it immediately after).

---

## Stage 5 — Live Verification Gate (in Chrome — Do Not Skip!)

**Goal:** Prove every browser and server event arrives in Meta and deduplicates cleanly on live `https://www.drivee.ca`.

### `CLAUDE IN CHROME`
1. **Enable Test Event Code Temporarily:**
   - Open **Meta Events Manager → `drivee.ca website` → Test Events**.
   - Copy the temporary **`TESTxxxxx`** server test code, add `META_TEST_EVENT_CODE` to Vercel Production env vars, and trigger a fresh Production redeploy (confirm deployment is Ready).
2. **Browser Funnel Check (`PageView`, `ViewContent`, `Search`, `InitiateCheckout`):**
   - Remind Eugen to disable any Chrome ad blocker on `drivee.ca` during testing.
   - In **Test Events → Confirm your website's events are set up correctly**, enter `https://www.drivee.ca/report.html` and click **Open website**.
   - Verify in **Test Events**:
     - `PageView` arrives **once** (Browser).
     - `ViewContent` arrives **once** (Browser).
   - Enter any valid 17-character VIN on `/report.html` and click Check → verify `Search` arrives **once** (Browser).
   - Click Unlock / Buy → verify `InitiateCheckout` arrives **once** (Browser) with `currency: CAD`.
   - Open `https://www.drivee.ca/vin-admin.html` and inspect network requests → verify **zero** requests to `facebook.com/tr` or `fbevents.js`.
3. **Confirmed Purchase & Deduplication Check (`Browser + Server CAPI`):**
   - **Pause and ask Eugen** to run (or approve) one real low-dollar/promo test checkout so we reach `/vin-report.html?vin=...&session_id=cs_live_...`.
   - Inspect **Meta Events Manager → Test Events** and verify:
     - `Purchase` shows **Browser (`Processed`)** + **Server (`Deduplicated`)** (or vice versa) with the **exact same `event_id` (`cs_live_...`)**, exact `CAD` amount, and **1** net counted purchase (never 0, never 2!).
   - Refresh `/vin-report.html` once → verify **zero** extra `Purchase` events fire.
4. **Cleanup & Diagnostics (Mandatory!):**
   - Switch to **Vercel → Project `Drivee` → Settings → Environment Variables**, **delete `META_TEST_EVENT_CODE`**, and trigger a fresh Production redeploy!
   - Open **Meta Events Manager → Diagnostics** (both *Active* and *Previously detected*) → confirm zero errors.
   - Open **Meta Ads Manager** → verify `Purchase` is selectable as a conversion event.
   - *(Note for 24–48 hours after real traffic: check `Purchase` **Event Match Quality (EMQ)** — target ≥ 6/10, typically 7–9/10 with CAPI hashed email + `_fbc` + `_fbp`.)*

### `STOP & ASK EUGEN`
Report the exact live verification results you observed in Chrome and ask Eugen to confirm:
1. `PageView`, `ViewContent`, `Search`, and `InitiateCheckout` each arrived **once** in Test Events, and `/vin-admin.html` fired **zero** Meta requests.
2. Test `Purchase` showed **1 Browser + 1 Server event marked `Deduplicated`** on identical `event_id` with exact `CAD` amount, and page refresh fired **zero** duplicates.
3. **`META_TEST_EVENT_CODE` has been deleted** from Vercel and Production has been redeployed cleanly.

**Stage 5 Gate:** If any check failed, inspect `dv-analytics.js` / Vercel function logs (`api/stripe-webhook`) and fix before moving to Stage 6.

---

## Stage 6 — Partner Handoff Summary (Copy-Paste Back to Your Friend)

Once Stages 1–5 are verified, generate this completed summary for Eugen to copy-paste back to his partner (`contactusmdp@gmail.com`):

```markdown
Drivee Meta Ads + Pixel + CAPI Setup Complete!

- Business Portfolio: <Name> (ID: <filled>, <Reused existing / Newly created>)
- Ad Account ID: act_<filled> (Currency: <CAD/other>, Timezone: <America/Toronto/other>, <Dedicated Drivee / Reused temporarily>)
- Facebook Page (Dedicated Drivee): https://www.facebook.com/profile.php?id=100088686670103 (ID: 100088686670103 — Existing Page connected to Business Portfolio)
- Instagram Account: <handle or "Using Drivee Facebook Page for IG placements for now">
- Domain Verified: drivee.ca (Verified)
- Dataset / Pixel ID: <15-16 digits> (Dedicated to drivee.ca)
- Partner Invite Sent To: contactusmdp@gmail.com (Full control / Admin on Business Portfolio + Ad Account + Drivee Page + Dataset)
- Tracking Status:
  - Browser Pixel (`assets/js/dv-analytics.js`): Installed & verified (`PageView`, `ViewContent`, `Search`, `InitiateCheckout`, `Purchase`)
  - Server CAPI (`api/stripe-webhook.js`): Installed & verified (`Purchase` on `checkout.session.completed`, `isDriveeSession` filtered)
  - Deduplication: Verified in Meta Test Events (Browser + Server marked `Deduplicated` on `event_id = session.id`)
  - Automatic Advanced Matching: ON
  - `META_TEST_EVENT_CODE`: Removed from Vercel Production & redeployed
  - GA4 Unwanted Referrals (`checkout.stripe.com`): <Added / Pending>

Recommended UTM template for all Meta Ads URLs:
https://www.drivee.ca/report.html?utm_source=meta&utm_medium=paid_social&utm_campaign={{campaign.name}}&utm_adset={{adset.name}}&utm_content={{ad.name}}
```
