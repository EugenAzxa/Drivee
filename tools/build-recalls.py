#!/usr/bin/env python3
"""Build the /recalls/ section (vehicle recalls by make and model, Canada).

Source: Transport Canada, Motor Vehicle Safety Recalls Database, open data
(dataset 1ec92326-47ef-4110-b7ca-959fab03f96d on open.canada.ca), file
vrdb_full_monthly.csv. Licence: Open Government Licence - Canada.

Run from anywhere (Python 3 stdlib only):

    python3 tools/build-recalls.py --data-dir /path/outside/repo --retrieved 2026-12-13

Steps: download the CSV into --data-dir (skipped if already there, unless
--refresh) -> aggregate per make / model -> write recalls/**/index.html,
recalls/recalls.css and recalls/urls.txt.

The CSV is treated as untrusted data: it is only parsed with the csv module and
every value is HTML-escaped (and JSON-escaped in JSON-LD) before it is written.
"""
import argparse
import collections
import csv
import datetime
import html
import json
import math
import os
import re
import shutil
import sys
import tempfile
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'recalls')
SITE = 'https://www.drivee.ca'
CSV_URL = 'https://opendatatc.tc.canada.ca/vrdb_full_monthly.csv'
CSV_NAME = 'vrdb_full_monthly.csv'
DATASET_URL = 'https://open.canada.ca/data/en/dataset/1ec92326-47ef-4110-b7ca-959fab03f96d'
LICENCE_URL = 'https://open.canada.ca/en/open-government-licence-canada'
TC_SEARCH_URL = 'https://wwwapps.tc.gc.ca/Saf-Sec-Sur/7/VRDB-BDRV/search-recherche/menu.aspx?lang=eng'
TC_DETAIL_URL = 'https://wwwapps.tc.gc.ca/Saf-Sec-Sur/7/VRDB-BDRV/search-recherche/detail.aspx?lang=eng&rn={rn}'
MAX_PAGE_BYTES = 118_000

# Passenger vehicles only (the database also covers trucks, buses, RVs,
# tires, child seats, motorcycles...).
CATEGORIES = {'Car', 'SUV', 'Light Truck & Van', 'Minivan'}
# Notification types kept. Dropped: 'Superseded' (replaced by a newer recall
# that is listed instead), 'Inconsequential' (non-compliance ruled
# inconsequential to safety, no repair) and 'Service Campaign Mfr' (not a
# safety recall).
NOTIF_KEEP = {'Safety Mfr', 'Safety TC', 'Compliance Mfr', 'Compliance TC',
              'Recalls Audit', 'Not Entered'}

# Makes that get a page, with display names (roughly the brands most common
# on Canadian roads).
MAKES = {
    'FORD': 'Ford', 'CHEVROLET': 'Chevrolet', 'GMC': 'GMC', 'RAM': 'Ram',
    'DODGE': 'Dodge', 'JEEP': 'Jeep', 'CHRYSLER': 'Chrysler',
    'TOYOTA': 'Toyota', 'HONDA': 'Honda', 'HYUNDAI': 'Hyundai', 'KIA': 'Kia',
    'NISSAN': 'Nissan', 'MAZDA': 'Mazda', 'SUBARU': 'Subaru',
    'VOLKSWAGEN': 'Volkswagen', 'BMW': 'BMW', 'MERCEDES-BENZ': 'Mercedes-Benz',
    'AUDI': 'Audi', 'LEXUS': 'Lexus', 'ACURA': 'Acura', 'TESLA': 'Tesla',
    'MITSUBISHI': 'Mitsubishi', 'BUICK': 'Buick', 'CADILLAC': 'Cadillac',
    'VOLVO': 'Volvo', 'LINCOLN': 'Lincoln', 'INFINITI': 'Infiniti',
    'GENESIS': 'Genesis', 'PORSCHE': 'Porsche', 'LAND ROVER': 'Land Rover',
}

# Model pages: per make, models listed here are picked first (the best-selling
# nameplates in Canada), then the slot count is filled with the most-recalled
# remaining models that are still on the used market. A model needs at least
# MIN_MODEL_RECALLS recalls to get a page.
MIN_MODEL_RECALLS = 5
MODEL_SLOTS = {
    'FORD': (8, ['F-150', 'ESCAPE', 'EXPLORER', 'EDGE', 'MUSTANG', 'RANGER', 'BRONCO', 'MAVERICK']),
    'CHEVROLET': (6, ['SILVERADO', 'EQUINOX', 'MALIBU', 'TRAX', 'CRUZE', 'TAHOE']),
    'GMC': (4, ['SIERRA', 'TERRAIN', 'ACADIA', 'YUKON']),
    'RAM': (3, ['1500', '2500', 'PROMASTER']),
    'DODGE': (3, ['GRAND CARAVAN', 'DURANGO', 'CHARGER']),
    'JEEP': (4, ['WRANGLER', 'GRAND CHEROKEE', 'CHEROKEE', 'COMPASS']),
    'CHRYSLER': (2, ['PACIFICA', '300']),
    'TOYOTA': (8, ['RAV4', 'COROLLA', 'CAMRY', 'TACOMA', 'HIGHLANDER', 'TUNDRA', 'SIENNA', 'PRIUS']),
    'HONDA': (6, ['CIVIC', 'CR-V', 'ACCORD', 'PILOT', 'ODYSSEY', 'HR-V']),
    'HYUNDAI': (5, ['ELANTRA', 'TUCSON', 'SANTA FE', 'KONA', 'SONATA']),
    'KIA': (4, ['SPORTAGE', 'SORENTO', 'FORTE', 'SOUL']),
    'NISSAN': (5, ['ROGUE', 'SENTRA', 'ALTIMA', 'PATHFINDER', 'FRONTIER']),
    'MAZDA': (3, ['MAZDA3', 'CX-5', 'MAZDA6']),
    'SUBARU': (4, ['OUTBACK', 'FORESTER', 'IMPREZA', 'CROSSTREK']),
    'VOLKSWAGEN': (4, ['JETTA', 'TIGUAN', 'GOLF', 'ATLAS']),
    'BMW': (3, ['3 SERIES', 'X3', 'X5']),
    'MERCEDES-BENZ': (3, ['C CLASS', 'GLC CLASS', 'E CLASS']),
    'AUDI': (2, ['Q5', 'A4']),
    'LEXUS': (2, ['RX', 'NX']),
    'ACURA': (2, ['MDX', 'RDX']),
    'TESLA': (3, ['MODEL 3', 'MODEL Y', 'MODEL S']),
    'MITSUBISHI': (2, ['OUTLANDER', 'RVR']),
    'BUICK': (1, ['ENCLAVE']),
    'CADILLAC': (1, ['ESCALADE']),
    'VOLVO': (2, ['XC90', 'XC60']),
    'LINCOLN': (1, ['NAVIGATOR']),
    'INFINITI': (1, ['QX60']),
    'GENESIS': (1, ['G80']),
    'PORSCHE': (1, ['CAYENNE']),
    'LAND ROVER': (1, ['RANGE ROVER']),
}

# Data clean-up: merge spellings of the same nameplate.
MAKE_ALIASES = {'RANGE ROVER': 'LAND ROVER'}
MODEL_ALIASES = {
    ('LAND ROVER', 'EVOQUE'): 'RANGE ROVER EVOQUE',
    ('LAND ROVER', 'CLASSIC'): 'RANGE ROVER CLASSIC',
    ('LAND ROVER', 'DEFENDER 90'): 'DEFENDER',
    ('FORD', 'F-250 SUPER DUTY'): 'F-250',
    ('FORD', 'F-350 SUPER DUTY'): 'F-350',
    ('FORD', 'F-450 SUPER DUTY'): 'F-450',
    ('FORD', 'F-550 SUPER DUTY'): 'F-550',
    ('CHRYSLER', 'TOWN AND COUNTRY'): 'TOWN & COUNTRY',
}
# Lexus reports each engine variant as its own model (RX 350, RX 450h...);
# group them by series.
SERIES_MAKES = {'LEXUS'}
SKIP_MODEL_RE = re.compile(r'ADAPTER', re.I)

MODEL_DISPLAY = {
    'MAZDA3': 'Mazda3', 'MAZDA6': 'Mazda6', 'MAZDA5': 'Mazda5', 'MAZDA2': 'Mazda2',
    'MAZDASPEED3': 'Mazdaspeed3', 'MAZDASPEED6': 'Mazdaspeed6',
    '4RUNNER': '4Runner', 'PROMASTER': 'ProMaster', 'PROMASTER CITY': 'ProMaster City',
    'SANTA FE': 'Santa Fe', 'SANTA FE SPORT': 'Santa Fe Sport', 'SANTA FE XL': 'Santa Fe XL',
    'RAM': 'Ram', 'ID.4': 'ID.4', 'ID.BUZZ': 'ID. Buzz', 'BZ4X': 'bZ4X',
    'I-MIEV': 'i-MiEV', 'E-GOLF': 'e-Golf', 'EOS': 'Eos', 'FIT': 'Fit', 'RIO': 'Rio',
    'MX-5 MIATA': 'MX-5 Miata', 'CR-V': 'CR-V', 'HR-V': 'HR-V', 'C-HR': 'C-HR',
    'E-TRON': 'e-tron', 'E-TRON GT': 'e-tron GT', 'Q4 E-TRON': 'Q4 e-tron',
}
SMALL_WORDS = {'AND': 'and', 'OF': 'of', 'FE': 'Fe', 'EV': 'EV', 'EOS': 'Eos', 'FIT': 'Fit', 'RIO': 'Rio', 'VAN': 'Van'}

MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July',
          'August', 'September', 'October', 'November', 'December']

ACRONYMS = {'ABS', 'VIN', 'ECM', 'PCM', 'BCM', 'TCM', 'SRS', 'TPMS', 'CMVSS', 'LED',
            'EGR', 'GM', 'FCA', 'USA', 'U.S.', 'CNG', 'LPG', 'HID', 'AWD', '4WD', 'FWD',
            'RWD', 'ESC', 'DRL', 'HVAC', 'A/C', 'PRNDL', 'MPH', 'KM/H', 'EPA', 'II', 'III',
            'NHTSA', 'SUV', 'RV', 'V6', 'V8', 'V10', 'CV', 'EVAP', 'O2', 'HD', 'LT', 'MKZ'}


# --------------------------------------------------------------------------
# helpers

def esc(s):
    return html.escape(str(s), quote=True)


def clean_dashes(s):
    return re.sub(r'\s*[–—‒―]\s*', ' - ', s)


def slugify(s):
    s = s.lower().replace('&', ' and ').replace('+', ' plus ')
    s = re.sub(r'[^a-z0-9]+', '-', s)
    return s.strip('-')


def fmt_date(iso):
    y, m, d = iso.split('-')
    return '%s %d, %s' % (MONTHS[int(m) - 1], int(d), y)


def fmt_month(iso):
    y, m, _ = iso.split('-')
    return '%s %s' % (MONTHS[int(m) - 1], y)


def fmt_rn(rn):
    return '%s-%s' % (rn[:4], rn[4:])


def fmt_int(n):
    return '{:,}'.format(n)


def year_ranges(years):
    ys = sorted(set(years))
    out = []
    i = 0
    while i < len(ys):
        j = i
        while j + 1 < len(ys) and ys[j + 1] == ys[j] + 1:
            j += 1
        out.append(str(ys[i]) if i == j else '%d-%d' % (ys[i], ys[j]))
        i = j + 1
    return ', '.join(out)


def plural(n, word, pl=None):
    return '%s %s' % (fmt_int(n), word if n == 1 else (pl or word + 's'))


def title_word(w):
    if w in SMALL_WORDS:
        return SMALL_WORDS[w]
    if '-' in w:
        return '-'.join(title_word(p) for p in w.split('-'))
    if any(c.isdigit() for c in w):
        return w  # F-150, RAV4, X5, CX-5, 300
    if len(w) <= 3 and w.isalpha():
        return w  # MDX, RX, GLC, SRX, CC
    if w.startswith('(') and w.endswith(')'):
        return '(' + title_word(w[1:-1]) + ')'
    return w[:1] + w[1:].lower()


def model_display(make, model):
    if model in MODEL_DISPLAY:
        return MODEL_DISPLAY[model]
    if make == 'MERCEDES-BENZ':
        m = re.match(r'^([A-Z]+) CLASS$', model)
        if m:
            return '%s-Class' % m.group(1)
    if make == 'BMW':
        m = re.match(r'^(\d) SERIES$', model)
        if m:
            return '%s Series' % m.group(1)
    if make == 'LEXUS' and re.fullmatch(r'[A-Z]{2}', model):
        return model
    return ' '.join(title_word(w) for w in model.split())


def sentence_case(text):
    """Old database entries are in ALL CAPS. Lower-case them and restore
    sentence starts and common acronyms. Wording is untouched."""
    letters = [c for c in text if c.isalpha()]
    if not letters or sum(c.isupper() for c in letters) / len(letters) < 0.8:
        return text
    t = text.lower()
    t = re.sub(r'(^|[.!?]\s+)([a-z])', lambda m: m.group(1) + m.group(2).upper(), t)

    def fix(m):
        w = m.group(0)
        u = w.upper().rstrip('.')
        if u in ACRONYMS or w.upper() in ACRONYMS:
            return w.upper()
        if u in MAKES:
            return MAKES[u] + w[len(u):]
        if re.fullmatch(r'(?:[a-z]\.){2,}', w):  # c.m.v.s.s.
            return w.upper()
        return w
    t = re.sub(r"[A-Za-z0-9./]+", fix, t)
    return t


def norm_space(s):
    return re.sub(r'\s+', ' ', s or '').strip()


def trim(text, limit):
    text = norm_space(text)
    if len(text) <= limit:
        return text
    cut = text[:limit]
    # prefer the end of a sentence
    ends = [m.end() for m in re.finditer(r'[.!?](?=\s)', cut)]
    if ends and ends[-1] >= limit * 0.5:
        return cut[:ends[-1]].strip()
    cut = cut[:cut.rfind(' ')] if ' ' in cut else cut
    return cut.rstrip(' ,;:') + '...'


SECTION_RE = re.compile(r'(Issue|Safety Risk|Corrective Actions?|Correction)\s*:', re.I)


def split_comment(raw):
    """Return (issue, fix) from a recall comment. New entries use
    'Issue: / Safety Risk: / Corrective Actions:' headings; old ones are one
    paragraph, sometimes with 'Correction:'."""
    raw = clean_dashes((raw or '').replace('\r', ''))
    parts = SECTION_RE.split(raw)
    if len(parts) == 1:
        return cap(sentence_case(norm_space(raw))), ''
    sections = {'pre': norm_space(parts[0])}
    for i in range(1, len(parts) - 1, 2):
        key = parts[i].lower()
        key = 'fix' if key.startswith('correct') else ('risk' if key.startswith('safety') else 'issue')
        sections[key] = (sections.get(key, '') + ' ' + norm_space(parts[i + 1])).strip()
    issue = sections.get('issue') or sections.get('pre') or ''
    if sections.get('pre') and sections.get('issue') and sections['pre'] not in issue:
        issue = sections['pre'] + ' ' + issue
    return cap(sentence_case(issue)), cap(sentence_case(sections.get('fix', '')))


def cap(s):
    return s[:1].upper() + s[1:]


def series_of(model):
    m = re.match(r'^([A-Z]{2})', model)
    return m.group(1) if m else model


def model_key(make, model):
    model = norm_space(model).upper()
    model = MODEL_ALIASES.get((make, model), model)
    if make in SERIES_MAKES:
        model = series_of(model)
    model = re.sub(r' HYBRID$', '', model)
    return model


def dedupe_key(model):
    return re.sub(r'[\s\-]+', '', model)


# --------------------------------------------------------------------------
# data

def download(data_dir, refresh):
    os.makedirs(data_dir, exist_ok=True)
    path = os.path.join(data_dir, CSV_NAME)
    if os.path.exists(path) and not refresh:
        return path
    print('downloading', CSV_URL)
    tmp = path + '.part'
    req = urllib.request.Request(CSV_URL, headers={'User-Agent': 'build-recalls/1.0'})
    with urllib.request.urlopen(req, timeout=600) as r, open(tmp, 'wb') as f:
        shutil.copyfileobj(r, f)
    os.replace(tmp, path)
    return path


def load(path):
    csv.field_size_limit(10_000_000)
    recalls = {}          # rn -> dict
    total_rows = 0
    with open(path, encoding='utf-8-sig', newline='') as f:
        for r in csv.DictReader(f):
            total_rows += 1
            if r.get('CATEGORY_ETXT') not in CATEGORIES:
                continue
            if r.get('NOTIFICATION_TYPE_ETXT') not in NOTIF_KEEP:
                continue
            rn = (r.get('RECALL_NUMBER_NUM') or '').strip()
            if not re.fullmatch(r'\d{7}', rn):
                continue
            date = (r.get('RECALL_DATE_DTE') or '').strip()[:10]
            if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', date):
                continue
            make = norm_space(r.get('MAKE_NAME_NM')).upper()
            raw_model = norm_space(r.get('MODEL_NAME_NM')).upper()
            if make in MAKE_ALIASES:
                make = MAKE_ALIASES[make]
                raw_model = MODEL_ALIASES.get((make, raw_model), raw_model)
            if not make or not raw_model or SKIP_MODEL_RE.search(raw_model):
                continue
            try:
                year = int(float(r.get('YEAR') or 0))
            except ValueError:
                year = 0
            try:
                units = int(float(r.get('UNIT_AFFECTED_NBR') or 0))
            except ValueError:
                units = 0
            rec = recalls.get(rn)
            if rec is None:
                issue, fix = split_comment(r.get('COMMENT_ETXT'))
                system = norm_space(r.get('SYSTEM_TYPE_ETXT'))
                notif = r.get('NOTIFICATION_TYPE_ETXT')
                rec = recalls[rn] = {
                    'rn': rn, 'date': date, 'units': units,
                    'system': '' if system in ('', 'Not Entered') else system,
                    'kind': 'Safety' if notif.startswith('Safety') else ('Compliance' if notif.startswith('Compliance') else ''),
                    'mfr_no': norm_space(r.get('MANUFACTURER_RECALL_NO_TXT')),
                    'issue': issue, 'fix': fix,
                    'vehicles': collections.defaultdict(lambda: collections.defaultdict(set)),
                }
            mk = model_key(make, raw_model)
            if 1900 < year < 2100:
                rec['vehicles'][(make, mk)][raw_model].add(year)
            else:
                rec['vehicles'][(make, mk)].setdefault(raw_model, set())
    return recalls, total_rows


def merge_spellings(recalls):
    """F150 / F-150 / 'F 150' -> one key per make (most common spelling wins)."""
    counts = collections.Counter()
    for rec in recalls.values():
        for (make, mk) in rec['vehicles']:
            counts[(make, mk)] += 1
    canon = {}
    groups = collections.defaultdict(list)
    for (make, mk), n in counts.items():
        groups[(make, dedupe_key(mk))].append((n, mk))
    for (make, _), lst in groups.items():
        best = max(lst)[1]
        for _, mk in lst:
            canon[(make, mk)] = best
    for rec in recalls.values():
        new = collections.defaultdict(lambda: collections.defaultdict(set))
        for (make, mk), raw in rec['vehicles'].items():
            for rm, ys in raw.items():
                new[(make, canon[(make, mk)])][rm] |= ys
        rec['vehicles'] = new


# --------------------------------------------------------------------------
# page parts

def head(title, desc, path, ld, extra_meta=''):
    url = SITE + path
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}"/>
<link rel="canonical" href="{esc(url)}"/>

<meta property="og:type" content="article"/>
<meta property="og:site_name" content="Drivee"/>
<meta property="og:title" content="{esc(title)}"/>
<meta property="og:description" content="{esc(desc)}"/>
<meta property="og:url" content="{esc(url)}"/>
<meta property="og:image" content="https://www.drivee.ca/og-image.png"/>
<meta name="twitter:card" content="summary_large_image"/>
<meta property="og:locale" content="en_CA"/>
{extra_meta}
<link rel="preconnect" href="https://fonts.googleapis.com"/>
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin/>
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=IBM+Plex+Serif:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600;700;800&display=swap" rel="stylesheet"/>
<link rel="stylesheet" href="/blog/blog.css"/>
<link rel="stylesheet" href="/recalls/recalls.css"/>

<script type="application/ld+json">
{json_ld(ld)}
</script>
<script src="/assets/js/dv-analytics.js"></script>
</head>
<body>

<nav class="top">
  <a href="/" class="brand" style="text-decoration:none">Drivee<span class="dot">.</span></a>
  <div class="links">
    <a href="/">Home</a>
    <a href="/blog/">Blog</a>
    <a href="/recalls/">Recalls</a>
    <a href="/#app">Get the app</a>
  </div>
  <a href="/report.html" class="cta">Check a VIN →</a>
</nav>

<article class="article-wrap">
'''


def json_ld(obj):
    s = json.dumps(obj, ensure_ascii=False, indent=2)
    return s.replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')


FOOT = '''
</article>

<footer class="foot">
  <p style="margin-bottom: 8px;">Drivee is independent and not affiliated with Transport Canada or any vehicle manufacturer. Recall details are copied from Transport Canada's open data; check the official recall page or the manufacturer before relying on them.</p>
  <p><a href="/">Home</a><a href="/recalls/">Recalls</a><a href="/blog/">Blog</a><a href="/privacy.html">Privacy</a><a href="mailto:drivee.canada@gmail.com">Contact</a></p>
</footer>

</body>
</html>
'''


def crumbs(items):
    parts = []
    for name, href in items:
        parts.append(f'<a href="{esc(href)}">{esc(name)}</a>' if href else esc(name))
    return '  <div class="crumbs">\n    ' + '<span class="sep">/</span>'.join(parts) + '\n  </div>\n'


def breadcrumb_ld(items):
    return {
        '@type': 'BreadcrumbList',
        'itemListElement': [
            {'@type': 'ListItem', 'position': i + 1, 'name': name, 'item': SITE + href}
            for i, (name, href) in enumerate(items)
        ],
    }


def faq_ld(faqs):
    return {
        '@type': 'FAQPage',
        'mainEntity': [
            {'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': a}}
            for q, a in faqs
        ],
    }


def faq_html(faqs):
    out = ['    <h2 id="faq">Common questions</h2>']
    for q, a in faqs:
        out.append(f'    <h3>{esc(q)}</h3>\n    <p>{esc(a)}</p>')
    return '\n'.join(out) + '\n'


def meta_line(ctx, extra):
    return f'''  <div class="article-meta">
    <span class="author">Drivee Editorial</span>
    <span class="dot"></span>
    <span>Data retrieved {esc(ctx['retrieved_h'])}</span>
    <span class="dot"></span>
    <span>{esc(extra)}</span>
  </div>
'''


def cta_html(subject):
    return f'''  <div class="app-cta">
    <h3>Check if a specific car still has an open recall - enter the VIN</h3>
    <p>A recall list covers every {esc(subject)} built. Only the VIN tells you whether one particular car was fixed. Drivee's free VIN check shows open recalls, and the full history report (accidents, odometer, owners, theft and brand status) is from $17 CAD.</p>
    <a href="/report.html">Check a VIN - free →</a>
  </div>
'''


WHAT_TO_DO = '''    <h2 id="what-to-do">What to do if your car has an open recall</h2>
    <ul>
      <li><strong>Confirm it with the VIN.</strong> A recall covers a range of vehicles, not every car of that model and year. The manufacturer's online recall lookup, a dealer for that brand, or a VIN check tells you whether your car is included and whether the work is already done.</li>
      <li><strong>Book the repair at a dealer for that brand.</strong> Recall work is done by the manufacturer's dealer network, normally at no charge to the owner. The recall notice says what the fix is and whether parts are available yet.</li>
      <li><strong>Follow any interim instructions.</strong> Some notices tell owners not to drive the vehicle, or not to park it indoors, until it is repaired. Read the full notice on the Transport Canada recall page.</li>
      <li><strong>Bought it used? The recall still applies.</strong> A recall stays open until the repair is done, whoever owns the car. Make sure the manufacturer has your name and address so future notices reach you.</li>
      <li><strong>Buying a used car?</strong> Check the VIN before you pay, and ask the seller to have open recalls fixed first, or book them yourself right after the sale.</li>
    </ul>
'''


def source_html(ctx):
    return f'''    <h2 id="source">About this data</h2>
    <p>Data: Transport Canada, Motor Vehicle Safety Recalls Database, retrieved {esc(ctx['retrieved_h'])}. Contains information licensed under the <a href="{LICENCE_URL}" rel="noopener">Open Government Licence - Canada</a>.</p>
    <p>This page lists recalls for passenger cars, SUVs, pickups, vans and minivans in the <a href="{DATASET_URL}" rel="noopener">Vehicle Recalls Database open dataset</a>. Recalls marked as superseded (replaced by a newer recall, which is listed instead), non-compliances ruled inconsequential, and service campaigns are left out. "Units affected" is the number Transport Canada lists for the whole recall in Canada, which can include other models in the same recall. Summaries are shortened from the English recall text; the linked Transport Canada page has the full notice. You can also search the <a href="{TC_SEARCH_URL}" rel="noopener">Transport Canada recalls database</a> directly.</p>
'''


def stat_box(stats):
    cells = ''.join(f'<div class="rc-stat"><span class="k">{esc(k)}</span><span class="v">{esc(v)}</span></div>' for k, v in stats)
    return f'  <div class="rc-summary">{cells}</div>\n'


def recall_item(rec, years_html, covers, limit, show_fix=True):
    rn = rec['rn']
    issue = trim(rec['issue'], limit) if rec['issue'] else 'No English summary in the source data.'
    fix = trim(rec['fix'], max(120, limit // 2)) if rec['fix'] and show_fix else ''
    units = fmt_int(rec['units']) if rec['units'] else 'not listed'
    multi = len(rec['vehicles']) > 1
    tags = []
    if rec['system']:
        tags.append(f'<span class="rc-tag">{esc(rec["system"])}</span>')
    if rec['kind']:
        tags.append(f'<span class="rc-tag k">{esc(rec["kind"])}</span>')
    out = [f'      <li class="rc-item" id="r{rn}">']
    out.append(f'        <div class="rc-head"><a class="rc-no" href="{esc(TC_DETAIL_URL.format(rn=rn))}" rel="noopener">Recall {fmt_rn(rn)}</a><span class="rc-date">{esc(fmt_date(rec["date"]))}</span>{"".join(tags)}</div>')
    meta = f'Model years: <strong>{esc(years_html)}</strong>'
    if covers:
        meta += f' &middot; Models: {esc(covers)}'
    meta += f' &middot; Units in Canada: <strong>{esc(units)}</strong>{" (whole recall)" if multi and rec["units"] else ""}'
    out.append(f'        <p class="rc-meta">{meta}</p>')
    out.append(f'        <p>{esc(issue)}</p>')
    if fix:
        out.append(f'        <p class="rc-fix"><strong>Fix:</strong> {esc(fix)}</p>')
    out.append('      </li>')
    return '\n'.join(out)


def write(path_rel, content, ctx):
    for ch in '–—':
        if ch in content:
            raise SystemExit('dash found in ' + path_rel)
    full = os.path.join(ROOT, path_rel.lstrip('/'), 'index.html')
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, 'w', encoding='utf-8') as f:
        f.write(content)
    ctx['written'].append(path_rel)
    return len(content.encode('utf-8'))


def pick_desc(cands):
    for c in cands:
        if 140 <= len(c) <= 160:
            return c
    # fall back to the closest candidate, cut on a word boundary
    c = min(cands, key=lambda s: abs(len(s) - 150))
    if len(c) > 160:
        c = c[:157].rsplit(' ', 1)[0].rstrip(',;') + '...'
    return c


def pick_title(cands):
    for c in cands:
        if len(c) <= 60:
            return c
    return cands[-1][:60]


def top_systems(recs, n=3):
    c = collections.Counter(r['system'] for r in recs if r['system'])
    return c.most_common(n)


# --------------------------------------------------------------------------
# model page

def model_page(ctx, make, mk, info, siblings):
    make_h = MAKES[make]
    model_h = info['name']
    name = f'{make_h} {model_h}'
    path = f'/recalls/{info["make_slug"]}/{info["slug"]}/'
    recs = sorted(info['recalls'], key=lambda r: (r['date'], r['rn']), reverse=True)
    n = len(recs)
    newest = recs[0]
    all_years = set()
    per_year = collections.Counter()
    for r in recs:
        ys = set()
        for yset in r['vehicles'][(make, mk)].values():
            ys |= yset
        all_years |= ys
        for y in ys:
            per_year[y] += 1
    yr_span = f'{min(all_years)}-{max(all_years)}' if all_years else 'n/a'
    systems = top_systems(recs)
    sys_txt = ', '.join(f'{s} ({c})' for s, c in systems) if systems else 'not specified'
    worst_year, worst_n = (max(per_year.items(), key=lambda kv: (kv[1], kv[0])) if per_year else (None, 0))
    raw_names = collections.Counter()
    for r in recs:
        for rm in r['vehicles'][(make, mk)]:
            raw_names[rm] += 1
    show_covers = len(raw_names) > 1

    title = pick_title([
        f'{name} Recalls in Canada (All Years) - Drivee',
        f'{name} Recalls in Canada - Drivee',
        f'{name} Recalls Canada - Drivee',
    ])
    nm = fmt_month(newest['date'])
    desc = pick_desc([
        f'{n} Transport Canada recalls for the {name}, model years {yr_span}, newest {nm}. See what each recall covers, then check a VIN for open recalls free.',
        f'{n} Transport Canada recalls for the {name}, model years {yr_span}, newest {nm}. See what each recall covers and check a VIN for free.',
        f'{n} Transport Canada recalls for the {name} ({yr_span}), newest {nm}. See what each recall covers, its model years and units, then check a VIN free.',
        f'{n} Transport Canada recalls for the {name}, newest {nm}. See what each recall covers, its model years and units affected, then check a VIN for free.',
        f'{n} Transport Canada recalls for the {name}, newest {nm}. What each recall covers, plus a free VIN check.',
    ])
    bc = [('Drivee', '/'), ('Recalls', '/recalls/'), (make_h, f'/recalls/{info["make_slug"]}/'), (model_h, path)]

    faqs = [
        (f'How many recalls does the {name} have in Canada?',
         f'Transport Canada\'s Motor Vehicle Safety Recalls Database lists {plural(n, "recall")} for the {name} covering model years {yr_span}, as of {ctx["retrieved_h"]}. The newest is recall {fmt_rn(newest["rn"])}, dated {fmt_date(newest["date"])}.'),
    ]
    if systems:
        faqs.append((f'What are the most common {name} recalls?',
                     f'By system, the most {name} recalls involve ' + ', '.join(f'{s.lower()} ({plural(c, "recall")})' for s, c in systems) + '.'))
    if worst_year:
        faqs.append((f'Which {name} model year has the most recalls?',
                     f'The {worst_year} {name} appears in the most recalls: {worst_n} of the {n} in the database. A recall does not cover every car of that year, so check the VIN of a specific car.'))

    ld = {'@context': 'https://schema.org', '@graph': [
        {'@type': 'Article', 'headline': f'{name} recalls in Canada', 'description': desc,
         'author': {'@type': 'Organization', 'name': 'Drivee Editorial'},
         'publisher': {'@type': 'Organization', 'name': 'Drivee', 'url': SITE + '/',
                       'logo': {'@type': 'ImageObject', 'url': SITE + '/og-image.png'}},
         'datePublished': ctx['retrieved'], 'dateModified': ctx['retrieved'],
         'mainEntityOfPage': SITE + path, 'image': SITE + '/og-image.png',
         'isBasedOn': DATASET_URL, 'license': LICENCE_URL},
        faq_ld(faqs),
        breadcrumb_ld(bc),
    ]}

    by_year = ' '.join(f'<span class="rc-chip">{y}: {c}</span>' for y, c in sorted(per_year.items(), reverse=True))
    sys_all = collections.Counter(r['system'] or 'Not specified' for r in recs)
    by_sys = ' '.join(f'<span class="rc-chip">{esc(s)}: {c}</span>' for s, c in sys_all.most_common())

    sib_links = ''.join(
        f'\n      <a class="related-card" href="{esc(s["path"])}"><div class="kicker">{plural(s["count"], "recall")}</div><h4>{esc(MAKES[s["make"]] + " " + s["name"])} recalls</h4></a>'
        for s in siblings)

    def build(limit, show_fix, full_k):
        items, compact = [], []
        for idx, r in enumerate(recs):
            ys = set()
            for yset in r['vehicles'][(make, mk)].values():
                ys |= yset
            yh = year_ranges(ys) or 'not listed'
            if idx >= full_k:
                compact.append(f'<tr><td><a href="{esc(TC_DETAIL_URL.format(rn=r["rn"]))}" rel="noopener">{fmt_rn(r["rn"])}</a></td><td>{esc(r["date"])}</td><td>{esc(yh)}</td><td>{esc(r["system"] or "Not specified")}</td></tr>')
                continue
            covers = ', '.join(model_display(make, x) for x in sorted(r['vehicles'][(make, mk)])) if show_covers else ''
            items.append(recall_item(r, yh, covers, limit, show_fix))
        body = head(title, desc, path, ld)
        body += crumbs(bc)
        body += f'\n  <h1 class="article-title">{esc(name)} recalls in Canada</h1>\n\n'
        body += meta_line(ctx, plural(n, 'recall'))
        body += f'''
  <p class="lead">Transport Canada lists {plural(n, "recall")} for the {esc(name)}, covering model years {esc(yr_span)}. The newest, recall {fmt_rn(newest["rn"])}, was issued on {esc(fmt_date(newest["date"]))}. Every recall below is from the federal recalls database, newest first.</p>

'''
        body += stat_box([
            ('Total recalls', fmt_int(n)),
            ('Model years', yr_span),
            ('Newest recall', fmt_date(newest['date'])),
            ('Most affected systems', sys_txt),
        ])
        body += cta_html(name)
        body += '  <div class="body">\n\n'
        body += f'    <h2 id="list">All {esc(name)} recalls, newest first</h2>\n'
        if show_covers:
            body += f'    <p>This page groups the model names Transport Canada uses for this vehicle: {esc(", ".join(model_display(make, x) for x in sorted(raw_names)))}.</p>\n'
        body += '    <ol class="rc-list">\n' + '\n'.join(items) + '\n    </ol>\n\n'
        if compact:
            body += (f'    <h3 id="older">Older recalls ({len(compact)})</h3>\n    <p>To keep this page fast, the {len(compact)} oldest recalls are listed in short form. Open a recall number for the full Transport Canada notice.</p>\n'
                     '    <div class="rc-table-wrap"><table class="rc-table">\n      <thead><tr><th>Recall</th><th>Date</th><th>Model years</th><th>System</th></tr></thead>\n      <tbody>\n      '
                     + '\n      '.join(compact) + '\n      </tbody>\n    </table></div>\n\n')
        body += f'    <h2 id="by-year">Recalls by model year</h2>\n    <p class="rc-chips">{by_year}</p>\n'
        body += f'    <h2 id="by-system">Recalls by system</h2>\n    <p class="rc-chips">{by_sys}</p>\n\n'
        body += WHAT_TO_DO + '\n'
        body += faq_html(faqs) + '\n'
        body += source_html(ctx)
        body += '\n  </div>\n\n'
        body += f'''  <div class="related">
    <h3>More {esc(make_h)} recalls</h3>
    <div class="related-grid">
      <a class="related-card" href="/recalls/{esc(info["make_slug"])}/"><div class="kicker">All models</div><h4>{esc(make_h)} recalls in Canada</h4></a>{sib_links}
    </div>
  </div>
'''
        body += FOOT
        return body

    # shorten summaries (then drop the "Fix" line) until the page fits
    # older recalls go to a short table last
    stages = [(420, True, n), (360, True, n), (300, True, n), (300, False, n),
              (300, True, 120), (300, False, 120), (300, False, 100),
              (260, False, 80), (220, False, 60)]
    for limit, show_fix, full_k in stages:
        page = build(limit, show_fix, full_k)
        if len(page.encode('utf-8')) <= MAX_PAGE_BYTES:
            break
    size = write(path, page, ctx)
    ctx['examples'].append((path, title, desc, size, n))
    return size


# --------------------------------------------------------------------------
# make page

def make_page(ctx, make, data):
    make_h = MAKES[make]
    slug = slugify(make_h)
    path = f'/recalls/{slug}/'
    recs = sorted(data['recalls'], key=lambda r: (r['date'], r['rn']), reverse=True)
    n = len(recs)
    newest = recs[0]
    systems = top_systems(recs)
    sys_txt = ', '.join(f'{s} ({c})' for s, c in systems)
    models = data['models']  # list of dicts sorted by count
    paged = [m for m in models if m.get('path')]
    since = [r for r in recs if r['date'] >= str(int(ctx['retrieved'][:4]) - 5)]

    title = pick_title([f'{make_h} Recalls in Canada by Model - Drivee', f'{make_h} Recalls Canada - Drivee'])
    desc = pick_desc([
        f'{fmt_int(n)} Transport Canada recalls for {make_h} cars, SUVs and trucks, newest {fmt_month(newest["date"])}. Browse by model, see recent recalls and check a VIN free.',
        f'{fmt_int(n)} Transport Canada recalls for {make_h} cars, SUVs and trucks, newest {fmt_month(newest["date"])}. Browse by model, see recent recalls and check a VIN for free.',
        f'{fmt_int(n)} Transport Canada recalls for {make_h} cars, SUVs and trucks, newest {fmt_month(newest["date"])}. Browse recalls by model and check a VIN for free.',
        f'{fmt_int(n)} Transport Canada recalls for {make_h} vehicles, newest {fmt_month(newest["date"])}. Browse by model, see recent recalls and check a VIN free.',
        f'{fmt_int(n)} Transport Canada recalls for {make_h} vehicles, newest {fmt_month(newest["date"])}. Browse by model and check a VIN for free.',
    ])
    bc = [('Drivee', '/'), ('Recalls', '/recalls/'), (make_h, path)]
    top_model = models[0]
    faqs = [
        (f'How many {make_h} recalls are there in Canada?',
         f'Transport Canada\'s database lists {plural(n, "recall")} for {make_h} passenger vehicles as of {ctx["retrieved_h"]}, {plural(len(since), "recall")} of them issued since the start of {int(ctx["retrieved"][:4]) - 5}. The newest is recall {fmt_rn(newest["rn"])}, dated {fmt_date(newest["date"])}.'),
        (f'Which {make_h} model has the most recalls?',
         f'The {make_h} {top_model["name"]} has the most, with {plural(top_model["count"], "recall")}' + (f', followed by the {models[1]["name"]} ({models[1]["count"]})' if len(models) > 1 else '') + '. Long-running, high-volume models collect more recalls over the years.'),
    ]
    if systems:
        faqs.append((f'What do most {make_h} recalls involve?',
                     f'By system, most {make_h} recalls involve ' + ', '.join(f'{s.lower()} ({c})' for s, c in systems) + '.'))

    ld = {'@context': 'https://schema.org', '@graph': [
        {'@type': 'CollectionPage', 'name': f'{make_h} recalls in Canada', 'description': desc,
         'url': SITE + path, 'isBasedOn': DATASET_URL, 'license': LICENCE_URL,
         'dateModified': ctx['retrieved'],
         'publisher': {'@type': 'Organization', 'name': 'Drivee', 'url': SITE + '/'},
         'mainEntity': {'@type': 'ItemList', 'itemListElement': [
             {'@type': 'ListItem', 'position': i + 1, 'name': f'{make_h} {m["name"]} recalls', 'url': SITE + m['path']}
             for i, m in enumerate(paged)]}},
        faq_ld(faqs),
        breadcrumb_ld(bc),
    ]}

    if paged:
        cards = ''.join(
            f'\n      <a class="rc-card" href="{esc(m["path"])}"><span class="n">{m["count"]}</span><span class="t">{esc(m["name"])}</span><span class="s">{esc(m["years"])}</span></a>'
            for m in paged)
        popular = f'    <h2 id="models">{esc(make_h)} models with a recall page</h2>\n    <div class="rc-cards">{cards}\n    </div>\n'
    else:
        popular = ''
    rows = []
    for m in models:
        nm = f'<a href="{esc(m["path"])}">{esc(m["name"])}</a>' if m.get('path') else esc(m['name'])
        rows.append(f'<tr><td>{nm}</td><td class="num">{m["count"]}</td><td>{esc(m["years"])}</td><td>{esc(fmt_date(m["newest"]))}</td></tr>')
    table = ('    <div class="rc-table-wrap"><table class="rc-table">\n      <thead><tr><th>Model</th><th class="num">Recalls</th><th>Model years</th><th>Newest recall</th></tr></thead>\n      <tbody>\n      '
             + '\n      '.join(rows) + '\n      </tbody>\n    </table></div>\n')

    def build(limit, k):
        items = []
        for r in recs[:k]:
            ys = set()
            names = []
            for (mm, mk), raw in sorted(r['vehicles'].items()):
                if mm != make:
                    continue
                names.append(ctx['model_names'].get((mm, mk), model_display(make, mk)))
                for yset in raw.values():
                    ys |= yset
            items.append(recall_item(r, year_ranges(ys) or 'not listed', ', '.join(names), limit))
        body = head(title, desc, path, ld)
        body += crumbs(bc)
        body += f'\n  <h1 class="article-title">{esc(make_h)} recalls in Canada</h1>\n\n'
        body += meta_line(ctx, plural(n, 'recall'))
        body += f'''
  <p class="lead">Transport Canada lists {plural(n, "recall")} for {esc(make_h)} cars, SUVs, pickups and vans, across {plural(len(models), "model")}. {plural(len(since), "recall")} were issued since the start of {int(ctx["retrieved"][:4]) - 5}; the newest is dated {esc(fmt_date(newest["date"]))}. Pick a model below to see every recall for it.</p>

'''
        body += stat_box([
            ('Total recalls', fmt_int(n)),
            ('Models with recalls', fmt_int(len(models))),
            ('Newest recall', fmt_date(newest['date'])),
            ('Most affected systems', sys_txt),
        ])
        body += cta_html(make_h)
        body += '  <div class="body">\n\n'
        body += popular
        body += f'\n    <h2 id="all-models">All {esc(make_h)} models in the database</h2>\n    <p>Every {esc(make_h)} passenger model with at least one recall, most recalls first. Models with a page are linked.</p>\n' + table
        body += f'\n    <h2 id="latest">Latest {min(k, n)} {esc(make_h)} recalls</h2>\n'
        body += '    <ol class="rc-list">\n' + '\n'.join(items) + '\n    </ol>\n\n'
        body += WHAT_TO_DO + '\n'
        body += faq_html(faqs) + '\n'
        body += source_html(ctx)
        body += '\n  </div>\n\n'
        body += f'''  <div class="related">
    <h3>Recalls for other makes</h3>
    <div class="related-grid">
      <a class="related-card" href="/recalls/"><div class="kicker">All makes</div><h4>Vehicle recalls in Canada by make and model</h4></a>
    </div>
  </div>
'''
        body += FOOT
        return body

    limit, k = 320, 20
    page = build(limit, k)
    while len(page.encode('utf-8')) > MAX_PAGE_BYTES and k > 8:
        k -= 4
        page = build(limit, k)
    size = write(path, page, ctx)
    ctx['examples'].append((path, title, desc, size, n))
    return size


# --------------------------------------------------------------------------
# hub

def hub_page(ctx, makes_data, model_pages, total_recalls):
    path = '/recalls/'
    title = 'Vehicle Recalls in Canada by Make and Model - Drivee'
    newest = max(ctx['all_recs'], key=lambda r: (r['date'], r['rn']))
    year = int(ctx['retrieved'][:4])
    last12 = [r for r in ctx['all_recs'] if r['date'] >= f'{year - 1}{ctx["retrieved"][4:]}']
    desc = pick_desc([
        f'{fmt_int(total_recalls)} Transport Canada recalls for cars, SUVs and trucks, by make and model. See what each recall fixes, then check a VIN for open recalls free.',
        f'{fmt_int(total_recalls)} Transport Canada recalls for cars, SUVs and trucks, sorted by make and model. See each recall, then check a VIN for open recalls.',
    ])
    bc = [('Drivee', '/'), ('Recalls', path)]
    makes_sorted = sorted(makes_data.items(), key=lambda kv: MAKES[kv[0]])
    by_count = sorted(makes_data.items(), key=lambda kv: -len(kv[1]['recalls']))
    top_models = sorted(model_pages, key=lambda m: -m['count'])[:15]
    systems = top_systems(ctx['all_recs'], 3)
    faqs = [
        ('How many vehicle recalls are there in Canada?',
         f'Transport Canada\'s Motor Vehicle Safety Recalls Database lists {fmt_int(total_recalls)} recalls for passenger cars, SUVs, pickups, vans and minivans, as of {ctx["retrieved_h"]}. {plural(len(last12), "recall")} were issued in the 12 months before that date.'),
        ('Which car brand has the most recalls in Canada?',
         f'Among the makes on this page, {MAKES[by_count[0][0]]} has the most recalls in the database ({fmt_int(len(by_count[0][1]["recalls"]))}), followed by {MAKES[by_count[1][0]]} ({fmt_int(len(by_count[1][1]["recalls"]))}) and {MAKES[by_count[2][0]]} ({fmt_int(len(by_count[2][1]["recalls"]))}). Brands that sell more vehicles and models, for longer, collect more recalls.'),
        ('What do most car recalls involve?',
         'By system, the most passenger vehicle recalls in the database involve ' + ', '.join(f'{s.lower()} ({fmt_int(c)})' for s, c in systems) + '.'),
    ]
    ld = {'@context': 'https://schema.org', '@graph': [
        {'@type': 'CollectionPage', 'name': 'Vehicle recalls in Canada by make and model', 'description': desc,
         'url': SITE + path, 'isBasedOn': DATASET_URL, 'license': LICENCE_URL,
         'dateModified': ctx['retrieved'],
         'publisher': {'@type': 'Organization', 'name': 'Drivee', 'url': SITE + '/'},
         'mainEntity': {'@type': 'ItemList', 'itemListElement': [
             {'@type': 'ListItem', 'position': i + 1, 'name': f'{MAKES[m]} recalls', 'url': f'{SITE}/recalls/{slugify(MAKES[m])}/'}
             for i, (m, _) in enumerate(makes_sorted)]}},
        faq_ld(faqs),
        breadcrumb_ld(bc),
    ]}
    make_cards = ''.join(
        f'\n      <a class="rc-card" href="/recalls/{esc(slugify(MAKES[m]))}/"><span class="n">{fmt_int(len(d["recalls"]))}</span><span class="t">{esc(MAKES[m])}</span><span class="s">{plural(len(d["models"]), "model")}</span></a>'
        for m, d in makes_sorted)
    model_rows = '\n      '.join(
        f'<tr><td><a href="{esc(m["path"])}">{esc(MAKES[m["make"]] + " " + m["name"])}</a></td><td class="num">{m["count"]}</td><td>{esc(m["years"])}</td></tr>'
        for m in top_models)
    sys_chips = ' '.join(f'<span class="rc-chip">{esc(s)}: {fmt_int(c)}</span>' for s, c in collections.Counter(r['system'] or 'Not specified' for r in ctx['all_recs']).most_common())

    body = head(title, desc, path, ld)
    body += crumbs(bc)
    body += '\n  <h1 class="article-title">Vehicle recalls in Canada by make and model</h1>\n\n'
    body += meta_line(ctx, f'{fmt_int(total_recalls)} recalls')
    body += f'''
  <p class="lead">Safety and compliance recalls Transport Canada lists for passenger cars, SUVs, pickups, vans and minivans, sorted by make and model. Pick a make to see its models, or jump to the most recalled models below.</p>

'''
    body += stat_box([
        ('Recalls in the database', fmt_int(total_recalls)),
        ('Issued in the last 12 months', fmt_int(len(last12))),
        ('Newest recall', fmt_date(newest['date'])),
        ('Makes covered here', fmt_int(len(makes_data))),
    ])
    body += cta_html('model')
    body += '  <div class="body">\n\n'
    body += f'    <h2 id="makes">Recalls by make</h2>\n    <p>The number is the count of recalls for that make\'s passenger vehicles in the Transport Canada database, all years.</p>\n    <div class="rc-cards">{make_cards}\n    </div>\n\n'
    body += ('    <h2 id="most-recalled">Most recalled models</h2>\n    <p>Models with the most recalls in the database, all model years. Popular nameplates sold for decades top this list.</p>\n'
             '    <div class="rc-table-wrap"><table class="rc-table">\n      <thead><tr><th>Model</th><th class="num">Recalls</th><th>Model years</th></tr></thead>\n      <tbody>\n      '
             + model_rows + '\n      </tbody>\n    </table></div>\n\n')
    body += f'''    <h2 id="how">How vehicle recalls work in Canada</h2>
    <p>Vehicle recalls in Canada fall under the federal Motor Vehicle Safety Act, administered by Transport Canada. When a manufacturer or importer finds a safety defect, or that a vehicle does not meet a Canadian Motor Vehicle Safety Standard, it must notify Transport Canada and the owners of the affected vehicles. Transport Canada publishes each recall in its Motor Vehicle Safety Recalls Database.</p>
    <ul>
      <li><strong>Safety recalls</strong> fix a defect that creates a risk to safety, such as an air bag that may not deploy or a brake line that may leak.</li>
      <li><strong>Compliance recalls</strong> fix a vehicle that does not meet a Canadian safety standard, for example a wrong tire pressure label or a rearview camera image that does not display as required.</li>
      <li><strong>Owners are notified by the manufacturer</strong>, usually by mail. If you bought the car used or moved, the notice may not reach you.</li>
      <li><strong>Manufacturers must publish recall information online.</strong> Since January 1, 2025, federal rules require it, and designated manufacturers must offer a VIN lookup on their own websites.</li>
    </ul>
    <p>A recall number like 2024-123 is Transport Canada's own number. The same problem usually has a different number in the U.S. (NHTSA), and a Canadian vehicle can be covered by a recall that a U.S. tool does not show, or the other way around.</p>
    <h3>What the recalls involve</h3>
    <p class="rc-chips">{sys_chips}</p>

'''
    body += WHAT_TO_DO + '\n'
    body += faq_html(faqs) + '\n'
    body += source_html(ctx)
    body += '''
  </div>

  <div class="related">
    <h3>Related guides</h3>
    <div class="related-grid">
      <a class="related-card" href="/blog/free-vin-check-ontario.html"><div class="kicker">Buying</div><h4>Free VIN check in Ontario: what it shows and misses</h4></a>
      <a class="related-card" href="/blog/what-is-in-a-vehicle-history-report.html"><div class="kicker">Buying</div><h4>What is in a vehicle history report</h4></a>
    </div>
  </div>
'''
    body += FOOT
    size = write(path, body, ctx)
    ctx['examples'].append((path, title, desc, size, total_recalls))
    return size


CSS = '''/* Recalls section (generated by tools/build-recalls.py). Builds on /blog/blog.css. */
.rc-summary { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 10px; margin: 8px 0 28px; }
.rc-stat { background: var(--paper); border: 1px solid var(--line); border-radius: 12px; padding: 14px 16px; }
.rc-stat .k { display: block; font-family: var(--mono); font-size: 10.5px; font-weight: 700; letter-spacing: 1.2px; text-transform: uppercase; color: var(--ink3); margin-bottom: 6px; }
.rc-stat .v { display: block; font-size: 16px; font-weight: 700; color: var(--ink); line-height: 1.35; }
.rc-list { list-style: none; padding: 0; margin: 16px 0 32px; }
.body ol.rc-list { padding-left: 0; }
.rc-item { background: var(--paper); border: 1px solid var(--line); border-radius: 12px; padding: 16px 18px; margin: 0 0 12px; }
.body .rc-item p { font-size: 15px; line-height: 1.6; margin: 6px 0 0; }
.rc-head { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.body a.rc-no { font-family: var(--mono); font-size: 14px; font-weight: 700; }
.rc-date { font-size: 13px; color: var(--ink3); }
.rc-tag { font-family: var(--mono); font-size: 10.5px; font-weight: 700; letter-spacing: .6px; text-transform: uppercase; background: var(--blue-50); color: var(--blue-d); padding: 3px 8px; border-radius: 999px; }
.rc-tag.k { background: var(--bg2); color: var(--ink2); }
.body .rc-item p.rc-meta { font-size: 13px; color: var(--ink3); }
.body .rc-item p.rc-meta strong { color: var(--ink2); }
.body .rc-item p.rc-fix { font-size: 14px; }
.rc-chips { line-height: 2.1; }
.rc-chip { display: inline-block; background: var(--paper); border: 1px solid var(--line); border-radius: 999px; padding: 2px 10px; font-size: 13px; color: var(--ink2); margin: 0 4px 4px 0; line-height: 1.6; }
.rc-cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 10px; margin: 16px 0 32px; }
.body a.rc-card, a.rc-card { display: block; background: var(--paper); border: 1px solid var(--line); border-radius: 12px; padding: 14px 16px; color: var(--ink); font-weight: 600; }
a.rc-card:hover { border-color: var(--blue); text-decoration: none; }
.rc-card .n { display: block; font-family: var(--mono); font-size: 20px; font-weight: 800; color: var(--blue); }
.rc-card .t { display: block; font-size: 15px; margin-top: 2px; }
.rc-card .s { display: block; font-size: 12px; color: var(--ink3); font-weight: 500; margin-top: 2px; }
.rc-table-wrap { overflow-x: auto; margin: 16px 0 32px; }
.rc-table { width: 100%; border-collapse: collapse; background: var(--paper); border: 1px solid var(--line); border-radius: 12px; font-size: 14px; }
.rc-table th, .rc-table td { text-align: left; padding: 9px 12px; border-bottom: 1px solid var(--line-s); vertical-align: top; }
.rc-table th { font-family: var(--mono); font-size: 10.5px; font-weight: 700; letter-spacing: 1px; text-transform: uppercase; color: var(--ink3); }
.rc-table td.num, .rc-table th.num { text-align: right; font-variant-numeric: tabular-nums; }
.rc-table td { color: var(--ink2); }
'''


# --------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--data-dir', default=os.path.join(tempfile.gettempdir(), 'drivee-recalls-data'),
                    help='where the CSV is downloaded (keep it outside the repo)')
    ap.add_argument('--retrieved', default=datetime.date.today().isoformat(),
                    help='date the CSV was downloaded, YYYY-MM-DD (shown on every page)')
    ap.add_argument('--refresh', action='store_true', help='download the CSV again')
    args = ap.parse_args()

    csv_path = download(args.data_dir, args.refresh)
    recalls, total_rows = load(csv_path)
    merge_spellings(recalls)
    ctx = {'retrieved': args.retrieved, 'retrieved_h': fmt_date(args.retrieved),
           'written': [], 'examples': [], 'model_names': {}}
    ctx['all_recs'] = list(recalls.values())

    # aggregate per make and model
    per_make = {m: {'recalls': [], 'models': []} for m in MAKES}
    per_model = collections.defaultdict(list)
    for rec in recalls.values():
        mks = set()
        for (make, mk) in rec['vehicles']:
            if make in MAKES:
                per_model[(make, mk)].append(rec)
                mks.add(make)
        for make in mks:
            per_make[make]['recalls'].append(rec)

    for (make, mk) in per_model:
        ctx['model_names'][(make, mk)] = model_display(make, mk)

    model_info = {}
    for (make, mk), recs in per_model.items():
        years = set()
        for r in recs:
            for ys in r['vehicles'][(make, mk)].values():
                years |= ys
        model_info[(make, mk)] = {
            'make': make, 'mk': mk, 'name': model_display(make, mk),
            'slug': slugify(model_display(make, mk)), 'make_slug': slugify(MAKES[make]),
            'count': len(recs), 'recalls': recs,
            'years': f'{min(years)}-{max(years)}' if years else 'n/a',
            'max_year': max(years) if years else 0,
            'newest': max(r['date'] for r in recs),
        }

    # choose model pages
    chosen = []
    for make, (slots, prefer) in MODEL_SLOTS.items():
        picked = []
        for mk in prefer:
            info = model_info.get((make, mk))
            if info and info['count'] >= MIN_MODEL_RECALLS and len(picked) < slots:
                picked.append(info)
        rest = sorted((i for (m, _), i in model_info.items() if m == make and i not in picked
                       and i['count'] >= MIN_MODEL_RECALLS and i['max_year'] >= 2015),
                      key=lambda i: -i['count'])
        for info in rest:
            if len(picked) >= slots:
                break
            picked.append(info)
        for info in picked:
            info['path'] = f'/recalls/{info["make_slug"]}/{info["slug"]}/'
        chosen.extend(picked)

    for make in MAKES:
        per_make[make]['models'] = sorted((i for (m, _), i in model_info.items() if m == make),
                                          key=lambda i: (-i['count'], i['name']))

    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, 'recalls.css'), 'w', encoding='utf-8') as f:
        f.write(CSS)

    total = len(recalls)
    hub_page(ctx, per_make, chosen, total)
    for make in MAKES:
        make_page(ctx, make, per_make[make])
    for info in chosen:
        sibs = [i for i in chosen if i['make'] == info['make'] and i is not info]
        sibs = sorted(sibs, key=lambda i: -i['count'])[:4]
        if len(sibs) < 3:
            extra = [i for i in chosen if i['make'] != info['make']]
            extra = sorted(extra, key=lambda i: abs(i['count'] - info['count']))[:3 - len(sibs)]
            sibs += extra
        model_page(ctx, info['make'], info['mk'], info, sibs)

    with open(os.path.join(OUT, 'urls.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(ctx['written']) + '\n')

    print(f'csv rows: {total_rows}; passenger recalls kept: {total}')
    print(f'pages: hub 1, makes {len(MAKES)}, models {len(chosen)}; total {len(ctx["written"])}')
    biggest = max(ctx['examples'], key=lambda e: e[3])
    print('largest page:', biggest[0], biggest[3], 'bytes')


if __name__ == '__main__':
    main()
