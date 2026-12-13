# Writing brief: Drivee blog queue (Dec 2026)

Site: https://www.drivee.ca (Toronto-built web app for drivers in Canada and the US).
Readers: drivers in Ontario / Toronto (and Canada generally) searching Google for a practical answer.

## Output

One complete HTML file per article, saved as `blog-queue/NN-slug.html` (NN = queue number given to you).
Copy the structure of `blog/free-vin-check-ontario.html` exactly: same `<head>` order, same nav, crumbs, callout, article-meta, hero figure, lead, app-cta, toc, `.body`, FAQ, Sources, related, footer, `dv-analytics.js` script. For ticket or parking topics, also look at `blog/how-to-dispute-parking-ticket-toronto.html` and copy its `scan-cta` block if it fits.

Placeholders, which the publish script fills in on the publish day (use them exactly):
- `__DATE__` → e.g. `2026-12-20`. Use it in `article:published_time`, `article:modified_time`, JSON-LD `datePublished` and `dateModified`.
- `__DATE_LONG__` → e.g. `December 20, 2026`. Use it in the article-meta line: `<span>Updated __DATE_LONG__</span>`.
- Sources footer: `<p><em>Last checked: December 2026.</em></p>` (literal, not a placeholder).

Hero image: `/assets/img/blog/<slug>.webp`, width 1600, height 900, in `og:image`, JSON-LD `image` and the `<figure class="article-hero">`. Write a real, specific `alt` that describes a realistic photo for the topic (the image will be generated to match the alt).

Crumb category (last part of `.crumbs`) must be one of: Buying, Tickets, Parking, Penalties, Insurance, Accidents, Winter.

`<title>`: at most 60 characters including ` - Drivee`. Meta description: 140-160 characters. One `<h1>`. Canonical and og:url = `https://www.drivee.ca/blog/<slug>.html`.

JSON-LD: Article + FAQPage (3-5 questions, same text as the visible FAQ) + BreadcrumbList, like the template. It must be valid JSON. Author stays `Drivee Editorial` (Organization).

Length: 1,100-1,600 words of body text. Read time in article-meta = words / 200, rounded.

Internal links (important for SEO): 3-5 natural in-text links to existing pages, plus 2 related cards. Existing pages:
`/report.html` (free VIN check + paid report), `/mechanic.html` (mobile pre-purchase inspection, GTA), `/` (ticket scanner), `/parking-signs/`, `/signs/no-standing/`, `/signs/permit-parking/`, `/signs/time-limit/`, and every file in `blog/` (read the list). Link only to pages that exist. Do not link to other queue articles.

## Drivee product facts (use only these)

- Free VIN check at /report.html: decodes any 17-character VIN (NHTSA vPIC), shows open recalls, an estimated CAD market value and the model's known weak points. No sign-up.
- Drivee full vehicle history report: **$17 CAD** single, $39 CAD 3-pack, $99 CAD 10-pack. Accident and damage records, odometer readings with a rollback check, ownership timeline, theft and brand status. Opens in the browser with a PDF, and is also emailed from reports@drivee.ca.
- Drivee no longer sells a lien check. For liens, point to the Ontario UVIP ($20, ServiceOntario) or the provincial PPSA registry.
- Mobile mechanic pre-purchase inspection: comes to the seller's location anywhere in the GTA, $100-150 CAD per trip (+$50 outside the GTA).
- Ticket scanner on the home page: photo of a Toronto parking or Ontario traffic ticket → plain-English verdict on pay or fight, deadlines, a free guided Early Resolution flow, and matches to Ontario defence firms offering a free case review. Drivee takes no commission.
- Drivee is independent: not affiliated with CARFAX, ServiceOntario, MTO, the City of Toronto, NHTSA or any law firm. Never say Drivee reports come from CARFAX.

## Facts and accuracy (strict)

- Every number (fines, fees, points, deadlines, km thresholds, dates) must be checked against an official or primary source (ontario.ca, toronto.ca, canada.ca, tc.canada.ca, omvic.ca, 407etr.com, CPIC, etc.) using web search or fetch. List those sources in the Sources section with real URLs you actually opened.
- If you can't confirm a number, leave it out or say "check the current amount on ..." Don't guess.
- No made-up quotes, statistics, customer stories or "we tested 50 cars" claims. A general "we see this a lot at Drivee" is fine.

## Voice and style (the owner asked for this; follow it closely)

- Sound like a real person from a small Toronto team wrote it: plain, direct, a bit conversational. Use "you", and sometimes "we". Short paragraphs. Some sentences start with "And" or "But". A few short asides ("honestly, this one catches a lot of people").
- **Dashes: only the short hyphen with spaces ` - `.** Never use the em dash (—) or en dash (–) anywhere, including titles, meta and JSON-LD.
- Light, natural imperfections in the body text only, 2-4 per article: a missing comma before a clause, a casual fragment ("Not great."), a lowercase start after a colon, "gonna"-level informality at most once. **No spelling mistakes**, and never any imperfection in numbers, prices, legal names, the title, the meta description, headings or the JSON-LD.
- Avoid AI tells: no "In today's fast-paced world", "navigating", "delve", "crucial", "it's important to note", "comprehensive", "landscape", "seamless", "In conclusion". No emoji. Don't close every section with a summary line.
- Use straight or curly apostrophes consistently within one file (the template uses curly ’ in body text, that's fine).

## Finish

After writing each file, check: no "—" or "–" in the file; JSON-LD parses (`python3 -c` with json.loads on each ld+json block); title ≤ 60 chars; every internal href points to an existing file. Report back: file names, title, meta description, word count, the image alt, and any facts you could not verify.
