#!/usr/bin/env python3
"""Build the "Toronto parking ticket hotspots" data page.

Source: City of Toronto Open Data, package "parking-tickets"
(https://open.toronto.ca/dataset/parking-tickets/), Open Government Licence - Toronto.

What it does
  1. Reads the CKAN package metadata and downloads the yearly ZIP files
     (cached in --cache, outside the repo).
  2. Streams every CSV row (no pandas, Python 3 stdlib only) and aggregates
     tickets / set fines by address, street, infraction, hour, weekday,
     month and plate province.
  3. Writes toronto-parking-ticket-hotspots/data.json (small summary) and
     toronto-parking-ticket-hotspots/index.html (the page).

Usage
  python3 tools/build-ticket-hotspots.py --cache /path/outside/repo [--year 2025] [--prev 2024]
  python3 tools/build-ticket-hotspots.py --cache ... --json-only    # data only

The editorial sentences in render_html() were written for the 2025 file. They
use the computed numbers, but if you rebuild for another year read the page
again before publishing: the story may change.

Raw downloads are treated as data only: they are parsed with the csv module and
nothing from them is executed.
"""
import argparse
import collections
import csv
import datetime as dt
import html
import io
import json
import os
import re
import sys
import tempfile
import urllib.request
import zipfile

CKAN = "https://ckan0.cf.opendata.inter.prod-toronto.ca/api/3/action/package_show?id=parking-tickets"
DATASET_PAGE = "https://open.toronto.ca/dataset/parking-tickets/"
LICENCE_URL = "https://open.toronto.ca/open-data-licence/"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "toronto-parking-ticket-hotspots")
PROCESSED = "December 13, 2026"
PROCESSED_ISO = "2026-12-13"

# ───────────────────────── download ─────────────────────────

def fetch_package():
    req = urllib.request.Request(CKAN, headers={"User-Agent": "drivee-data-build/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)["result"]


def resource_for(pkg, year):
    for r in pkg["resources"]:
        if r.get("name") == f"parking-tickets-{year}":
            return r
    raise SystemExit(f"No resource parking-tickets-{year} in the package")


def download(res, cache, year):
    d = os.path.join(cache, f"y{year}")
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, "p.zip")
    size = res.get("size")
    if os.path.exists(path) and (not size or os.path.getsize(path) == int(size)):
        return path
    print(f"downloading {res['url']}", file=sys.stderr)
    req = urllib.request.Request(res["url"], headers={"User-Agent": "drivee-data-build/1.0"})
    with urllib.request.urlopen(req, timeout=600) as r, open(path + ".part", "wb") as f:
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            f.write(b)
    os.replace(path + ".part", path)
    return path


# ───────────────────────── cleaning ─────────────────────────

SUFFIX = {
    "STREET": "ST", "STR": "ST", "AVENUE": "AVE", "AV": "AVE", "ROAD": "RD", "BOULEVARD": "BLVD",
    "BLV": "BLVD", "DRIVE": "DR", "DRV": "DR", "TRAIL": "TRL", "CRESCENT": "CRES", "CRESC": "CRES",
    "COURT": "CRT", "CT": "CRT", "PLACE": "PL", "PARKWAY": "PKWY", "CIRCLE": "CIR", "CIRCUIT": "CIRT",
    "SQUARE": "SQ", "TERRACE": "TERR", "GARDENS": "GDNS", "HEIGHTS": "HTS", "GATE": "GATE",
    "LANE": "LANE", "LN": "LANE", "HIGHWAY": "HWY", "PATHWAY": "PTWY",
}
DIRS = {"EAST": "E", "WEST": "W", "NORTH": "N", "SOUTH": "S"}
SIDE = {"N/S": "north side", "S/S": "south side", "E/S": "east side", "W/S": "west side"}
OFF = {"N/O": "north of", "S/O": "south of", "E/O": "east of", "W/O": "west of",
       "N/OF": "north of", "S/OF": "south of", "E/OF": "east of", "W/OF": "west of"}
# Spelling variants seen in the files that refer to the same street.
STREET_ALIAS = {"PRINCESS BLVD": "PRINCES' BLVD", "PRINCES BLVD": "PRINCES' BLVD"}
HOUSE = re.compile(r"^(\d+[A-Z]?(?:\s?[-+&/]\s?\d+[A-Z]?)?)\s*([A-Z]\b)?\s*(.*)$")


def norm(s):
    s = s.upper().replace(".", " ").replace(",", " ").replace("`", " ")
    return re.sub(r"\s+", " ", s).strip()


def norm_street(s):
    """Uppercase street name with standard suffix and direction abbreviations."""
    toks = norm(s).split(" ")
    out = []
    for i, t in enumerate(toks):
        if i > 0 and t in SUFFIX:
            t = SUFFIX[t]
        out.append(t)
    if len(out) > 1 and out[-1] in DIRS:
        out[-1] = DIRS[out[-1]]
    s = " ".join(out)
    return STREET_ALIAS.get(s, s)


def split_address(l2):
    """'4700KEELE STREET' -> ('4700', 'KEELE ST'); 'YONGE ST' -> (None, 'YONGE ST')."""
    s = norm(l2)
    if not s or not s[0].isdigit():
        return None, norm_street(s) if s else ""
    m = HOUSE.match(s)
    if not m:
        return None, norm_street(s)
    num, letter, rest = m.group(1), m.group(2), m.group(3)
    num = num.replace(" ", "")
    if letter and rest:  # "31 A PARLIAMENT ST" -> 31A
        num += letter
    elif letter and not rest:
        rest = letter
    rest = rest.strip()
    if not rest or not re.search(r"[A-Z]{2}", rest):
        return None, ""
    return num, norm_street(rest)


def title(s):
    words = []
    for w in s.split(" "):
        if w in ("N", "S", "E", "W") or re.match(r"^\d", w):
            words.append(w)
        elif "'" in w:
            words.append("'".join(p.capitalize() for p in w.split("'")))
        else:
            words.append(w.capitalize())
    return " ".join(words)


# ───────────────────────── aggregation ─────────────────────────

def rows(zpath):
    z = zipfile.ZipFile(zpath)
    for name in sorted(z.namelist()):
        if not name.lower().endswith(".csv"):
            continue
        with z.open(name) as f:
            for row in csv.reader(io.TextIOWrapper(f, encoding="utf-8", errors="replace", newline="")):
                if len(row) != 11:
                    continue  # blank lines and the trailing "N rows selected." line
                if row[0].strip().lower() == "tag_number_masked":
                    continue
                yield row


def aggregate(zpath, year):
    C = collections.Counter
    a = {
        "rows": 0, "fines": 0, "bad_date": 0, "no_time": 0, "no_location": 0,
        "loc_n": C(), "loc_f": C(), "loc_inf": collections.defaultdict(C),
        "loc_label": {},
        "street_n": C(), "street_f": C(),
        "inf_n": C(), "inf_f": C(), "inf_desc": collections.defaultdict(C), "inf_fine": collections.defaultdict(C),
        "hour": C(), "dow": C(), "month": C(), "month_f": C(), "prov": C(),
        "fine_first": {}, "night_inf": C(),
    }
    for r in rows(zpath):
        tag, date, code, desc, fine, tm, l1, l2, l3, l4, prov = (x.strip() for x in r)
        a["rows"] += 1
        try:
            fine_v = int(float(fine)) if fine else 0
        except ValueError:
            fine_v = 0
        a["fines"] += fine_v
        code = code.lstrip("0") or "0"
        a["inf_n"][code] += 1
        a["inf_f"][code] += fine_v
        a["inf_desc"][code][norm(desc)] += 1
        a["inf_fine"][code][fine_v] += 1
        k = (code, fine_v)
        if k not in a["fine_first"] or date < a["fine_first"][k]:
            a["fine_first"][k] = date
        try:
            d = dt.date(int(date[:4]), int(date[4:6]), int(date[6:8]))
            if d.year != year:
                raise ValueError
            a["dow"][d.weekday()] += 1
            a["month"][d.month] += 1
            a["month_f"][d.month] += fine_v
        except ValueError:
            a["bad_date"] += 1
        if len(tm) == 4 and tm.isdigit() and int(tm[:2]) < 24:
            a["hour"][int(tm[:2])] += 1
            if int(tm[:2]) < 6:
                a["night_inf"][code] += 1
        else:
            a["no_time"] += 1
        p = norm(prov) or "??"
        if p == "PQ":
            p = "QC"  # older Quebec code
        a["prov"][p] += 1

        num, street = split_address(l2)
        if not street:
            a["no_location"] += 1
            continue
        a["street_n"][street] += 1
        a["street_f"][street] += fine_v
        if num:
            key = f"{num} {street}"
            label = title(key)
        else:
            c3, c4 = norm(l3), norm_street(l4) if l4.strip() else ""
            if c3 in OFF and c4:
                key = f"{street} | {c3} | {c4}"
                label = f"{title(street)}, {OFF[c3]} {title(c4)}"
            elif c3 in ("AT", "AND", "&") and c4:
                key = f"{street} | AT | {c4}"
                label = f"{title(street)} at {title(c4)}"
            else:
                continue  # a bare street name is not an address-level location
        a["loc_n"][key] += 1
        a["loc_f"][key] += fine_v
        a["loc_inf"][key][code] += 1
        a["loc_label"].setdefault(key, label)
    return a


PROV_NAMES = {
    "ON": "Ontario", "QC": "Quebec", "AB": "Alberta", "BC": "British Columbia", "NS": "Nova Scotia",
    "MB": "Manitoba", "NB": "New Brunswick", "SK": "Saskatchewan", "NL": "Newfoundland and Labrador",
    "NF": "Newfoundland and Labrador", "PE": "Prince Edward Island", "NT": "Northwest Territories",
    "YT": "Yukon", "NU": "Nunavut", "AZ": "Arizona", "NY": "New York", "MI": "Michigan", "OH": "Ohio",
    "FL": "Florida", "NJ": "New Jersey", "PA": "Pennsylvania", "TX": "Texas", "IL": "Illinois",
    "CA": "California", "IN": "Indiana", "MA": "Massachusetts", "VA": "Virginia", "GA": "Georgia",
    "NC": "North Carolina", "MD": "Maryland", "CT": "Connecticut", "VT": "Vermont", "ME": "Maine",
    "WI": "Wisconsin", "MN": "Minnesota", "TN": "Tennessee", "KY": "Kentucky", "MO": "Missouri",
    "OK": "Oklahoma", "IA": "Iowa", "DE": "Delaware", "NH": "New Hampshire", "WA": "Washington",
    "CO": "Colorado", "SC": "South Carolina", "AL": "Alabama", "OR": "Oregon", "NV": "Nevada",
    "UT": "Utah", "LA": "Louisiana", "NE": "Nebraska", "KS": "Kansas", "AR": "Arkansas",
    "MS": "Mississippi", "WV": "West Virginia", "RI": "Rhode Island", "DC": "Washington DC",
    "ID": "Idaho", "NM": "New Mexico", "MT": "Montana", "ND": "North Dakota", "SD": "South Dakota",
    "WY": "Wyoming", "HI": "Hawaii", "AK": "Alaska", "GO": "Government plates", "DP": "Diplomatic plates",
}
CA_PROV = {"ON", "QC", "AB", "BC", "NS", "MB", "NB", "SK", "NL", "NF", "PE", "NT", "YT", "NU"}


def summarize(a, year, top_loc=25, top_street=20, top_inf=15):
    def top_desc(code):
        return a["inf_desc"][code].most_common(1)[0][0]

    def modal_fine(code):
        return a["inf_fine"][code].most_common(1)[0][0]

    fines_rank = {k: i for i, (k, _) in enumerate(a["loc_f"].most_common(200), 1)}
    locs = []
    for key, n in a["loc_n"].most_common(top_loc):
        inf_code, inf_n = a["loc_inf"][key].most_common(1)[0]
        locs.append({
            "key": key, "location": a["loc_label"][key], "tickets": n, "fines": a["loc_f"][key],
            "top_infraction_code": inf_code, "top_infraction": top_desc(inf_code),
            "top_infraction_share": round(inf_n / n, 4),
            "top_infraction_typical_fine": modal_fine(inf_code),
            "rank_by_set_fines": fines_rank.get(key),
        })
    streets = [{"street": title(s), "key": s, "tickets": n, "fines": a["street_f"][s]}
               for s, n in a["street_n"].most_common(top_street)]
    infs = []
    for code, n in a["inf_n"].most_common(top_inf):
        fines = a["inf_fine"][code]
        infs.append({
            "code": code, "description": top_desc(code), "tickets": n, "fines": a["inf_f"][code],
            "typical_fine": modal_fine(code),
            "fine_amounts": sorted(f for f, c in fines.items() if c >= max(50, n * 0.01)),
        })
    out_prov = [(p, n) for p, n in a["prov"].most_common() if p != "ON"]
    return {
        "year": year,
        "rows": a["rows"],
        "total_set_fines": a["fines"],
        "rows_without_usable_location": a["no_location"],
        "rows_without_time": a["no_time"],
        "rows_with_bad_date": a["bad_date"],
        "address_level_locations": len(a["loc_n"]),
        "top_locations": locs,
        "top_streets": streets,
        "top_infractions": infs,
        "by_hour": [a["hour"][h] for h in range(24)],
        "by_weekday_mon_first": [a["dow"][d] for d in range(7)],
        "by_month": [a["month"][m] for m in range(1, 13)],
        "fines_by_month": [a["month_f"][m] for m in range(1, 13)],
        "plates": {
            "ontario": a["prov"]["ON"],
            "out_of_province": sum(n for _, n in out_prov),
            "other_canada": sum(n for p, n in out_prov if p in CA_PROV),
            "top_out_of_province": [{"code": p, "name": PROV_NAMES.get(p, p), "tickets": n} for p, n in out_prov[:12]],
        },
        "night_top_infractions": [{"code": c, "description": top_desc(c), "tickets": n}
                                  for c, n in a["night_inf"].most_common(5)],
        "_loc_n": a["loc_n"], "_street_n": a["street_n"], "_fine_first": a["fine_first"],
        "_inf_amounts": {c: sorted(f for f, k in a["inf_fine"][c].items() if f > 0 and k >= max(50, a["inf_n"][c] * 0.01))
                         for c in a["inf_n"]},
    }


# ───────────────────────── helpers for the page ─────────────────────────

def n0(x):
    return f"{x:,}"


def money(x):
    return f"${x:,.0f}"


def millions(x, d=1):
    return f"${x / 1e6:,.{d}f} million"


def pct(a, b, d=1):
    return f"{100 * a / b:.{d}f}%"


def chg(new, old, d=1):
    v = 100 * (new - old) / old
    return f"{'+' if v >= 0 else '-'}{abs(v):.{d}f}%"


def esc(s):
    return html.escape(str(s), quote=True)


# Only well-known, unambiguous addresses are named on the page.
KNOWN_PLACES = {
    "4700 KEELE ST": "York University's Keele campus",
    "1750 FINCH AVE E": "Seneca Polytechnic's Newnham campus",
    "2075 BAYVIEW AVE": "Sunnybrook hospital",
}

INF_PLAIN = {
    "3": "Parking on private property",
    "5": "Parking where signs prohibit it",
    "29": "Parking in a permit-only area without a permit",
    "207": "Not paying at a pay-and-display machine",
    "9": "Stopping where signs prohibit it",
    "2": "Parking longer than 3 hours",
    "312": "Parking machine not used, no fee paid",
    "8": "Standing where signs prohibit it",
    "403": "Stopping in a rush-hour route",
    "4": "Parking on municipal property",
    "6": "Parking past the permitted time",
    "257": "Parking contrary to posted conditions",
    "337": "Parking on a boulevard",
    "15": "Parking within 3 m of a fire hydrant",
    "28": "Overnight winter parking in North York",
    "415": "Commercial loading zone, not loading",
    "347": "Parking in a fire route",
    "134": "Parking in a public lane",
    "192": "Standing at a transit stop",
    "30": "Stopping on a sidewalk or footpath",
    "384": "Stopping in a bike lane",
}

ORD = {1: "first", 2: "second", 3: "third", 4: "fourth", 5: "fifth"}
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
DAYS_LONG = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MONTHS_LONG = ["January", "February", "March", "April", "May", "June", "July", "August",
               "September", "October", "November", "December"]


def hour_label(h):
    if h == 0:
        return "12 am"
    if h < 12:
        return f"{h} am"
    if h == 12:
        return "12 pm"
    return f"{h - 12} pm"


def bar_chart(values, labels, title_txt, desc, highlight=None, every=1, unit="tickets"):
    """Inline SVG vertical bar chart, no JS. Scales with the viewBox."""
    W, H, pl, pr, pt, pb = 720, 260, 8, 8, 22, 34
    n = len(values)
    mx = max(values) or 1
    bw = (W - pl - pr) / n
    tid = re.sub(r"[^a-z0-9]+", "-", title_txt.lower()).strip("-")
    parts = [f'<svg class="chart" viewBox="0 0 {W} {H}" role="img" aria-labelledby="{tid}-t {tid}-d" preserveAspectRatio="xMidYMid meet">',
             f'<title id="{tid}-t">{esc(title_txt)}</title><desc id="{tid}-d">{esc(desc)}</desc>']
    for g in (0.5, 1.0):
        y = pt + (H - pt - pb) * (1 - g)
        parts.append(f'<line x1="{pl}" x2="{W - pr}" y1="{y:.1f}" y2="{y:.1f}" class="grid"/>')
    for i, v in enumerate(values):
        h = (H - pt - pb) * v / mx
        x = pl + i * bw + bw * 0.14
        y = pt + (H - pt - pb) - h
        cls = "bar hi" if highlight is not None and i in highlight else "bar"
        parts.append(f'<rect class="{cls}" x="{x:.1f}" y="{y:.1f}" width="{bw * 0.72:.1f}" height="{h:.1f}" rx="2">'
                     f'<title>{esc(labels[i])}: {n0(v)} {unit}</title></rect>')
        if highlight is not None and i in highlight:
            parts.append(f'<text class="val" x="{x + bw * 0.36:.1f}" y="{y - 6:.1f}" text-anchor="middle">{n0(v)}</text>')
        if i % every == 0:
            parts.append(f'<text class="lbl" x="{x + bw * 0.36:.1f}" y="{H - 12}" text-anchor="middle">{esc(labels[i])}</text>')
    parts.append("</svg>")
    return "".join(parts)


def table(headers, rows_, num_cols=(), caption=None, cls=""):
    h = ['<div class="table-wrap"><table' + (f' class="{cls}"' if cls else "") + ">"]
    if caption:
        h.append(f"<caption>{caption}</caption>")
    h.append("<thead><tr>" + "".join(
        f'<th{" class=num" if i in num_cols else ""} scope="col">{x}</th>' for i, x in enumerate(headers)) + "</tr></thead><tbody>")
    for r in rows_:
        h.append("<tr>" + "".join(f'<td{" class=num" if i in num_cols else ""}>{x}</td>' for i, x in enumerate(r)) + "</tr>")
    h.append("</tbody></table></div>")
    return "".join(h)


# ───────────────────────── page ─────────────────────────

def render_html(cur, prev, meta):
    Y, P = cur["year"], (prev["year"] if prev else None)
    T, F = cur["rows"], cur["total_set_fines"]
    locs, streets, infs = cur["top_locations"], cur["top_streets"], cur["top_infractions"]
    top = locs[0]
    second = locs[1]
    per_day = T / (366 if Y % 4 == 0 else 365)
    top25_share = sum(l["tickets"] for l in locs) / T
    priv = next((i for i in infs if i["code"] == "3"), None)
    days_in_year = 366 if Y % 4 == 0 else 365

    def place(l):
        return KNOWN_PLACES.get(l["key"], "")

    off_street = [l for l in locs if l["top_infraction_code"] in ("3", "4")]
    # the location with the highest set fines after the #1 spot
    rich = max(locs[1:], key=lambda l: l["fines"])
    jumps = []
    if prev:
        jumps = sorted((l for l in locs if prev["_loc_n"].get(l["key"], 0) >= 50),
                       key=lambda l: l["tickets"] / prev["_loc_n"][l["key"]], reverse=True)[:3]

    hours = cur["by_hour"]
    peak_h = max(range(24), key=lambda h: hours[h])
    low_h = min(range(24), key=lambda h: hours[h])
    night = sum(hours[h] for h in (0, 1, 2, 3, 4, 5))
    dows = cur["by_weekday_mon_first"]
    peak_d = max(range(7), key=lambda d: dows[d])
    low_d = min(range(7), key=lambda d: dows[d])
    months = cur["by_month"]
    peak_m = max(range(12), key=lambda m: months[m])
    low_m = min(range(12), key=lambda m: months[m])

    plates = cur["plates"]
    oop = plates["out_of_province"]
    us = oop - plates["other_canada"]
    tp = plates["top_out_of_province"]

    # Year over year
    yoy = None
    if prev:
        yoy = {
            "tickets": chg(T, prev["rows"]), "fines": chg(F, prev["total_set_fines"]),
            "avg_cur": F / T, "avg_prev": prev["total_set_fines"] / prev["rows"],
        }
        ff = prev["_fine_first"]
        raise_date = None
        for code in ("207", "29", "5", "9"):
            amounts = prev["_inf_amounts"].get(code, [])
            if len(amounts) >= 2:
                d = ff[(code, amounts[-1])]
                if raise_date is None or d < raise_date:
                    raise_date = d
        prev_inf = {}
        for code in [i["code"] for i in infs]:
            prev_inf[code] = prev["_inf_amounts"].get(code, [])

    rd = None
    if prev and raise_date:
        rd = dt.date(int(raise_date[:4]), int(raise_date[4:6]), int(raise_date[6:8]))

    def prev_loc(key):
        return prev["_loc_n"].get(key, 0) if prev else 0

    # ── Tables
    loc_rows = []
    for i, l in enumerate(locs, 1):
        p = prev_loc(l["key"])
        loc_rows.append([
            str(i), esc(l["location"]), n0(l["tickets"]), money(l["fines"]),
            esc(INF_PLAIN.get(l["top_infraction_code"], title(l["top_infraction"]))) +
            f' <span class="muted">({round(100 * l["top_infraction_share"])}%)</span>',
            (n0(p) if p else "-") if prev else "",
        ])
    loc_head = ["#", "Location", "Tickets", "Set fines", "Most common infraction"]
    if prev:
        loc_head.append(f"In {P}")
    else:
        loc_rows = [r[:-1] for r in loc_rows]
    loc_table = table(loc_head, loc_rows, num_cols=(0, 2, 3, 5), cls="loc")

    st_rows = []
    for i, s in enumerate(streets, 1):
        p = prev["_street_n"].get(s["key"], 0) if prev else 0
        row = [str(i), esc(s["street"]), n0(s["tickets"]), money(s["fines"])]
        if prev:
            row.append(chg(s["tickets"], p) if p else "-")
        st_rows.append(row)
    st_head = ["#", "Street", f"Tickets {Y}", "Set fines"] + ([f"Change vs {P}"] if prev else [])
    st_table = table(st_head, st_rows, num_cols=(0, 2, 3, 4))

    inf_rows = []
    for i, x in enumerate(infs, 1):
        amounts = x["fine_amounts"]
        fine_txt = money(x["typical_fine"])
        if len(amounts) > 1:
            fine_txt += f' <span class="muted">({", ".join(money(a) for a in amounts if a != x["typical_fine"])} also used)</span>'
        prev_fines = ""
        if prev:
            pa = [a for a in prev_inf.get(x["code"], [])]
            prev_fines = " / ".join(money(a) for a in pa) if pa else "-"
        row = [str(i), esc(INF_PLAIN.get(x["code"], title(x["description"]))) +
               f'<br><span class="muted code">Code {esc(x["code"])} - {esc(x["description"])}</span>',
               n0(x["tickets"]), fine_txt, money(x["fines"])]
        if prev:
            row.append(prev_fines)
        inf_rows.append(row)
    inf_head = ["#", "Infraction", "Tickets", "Typical set fine", "Total set fines"] + ([f"Set fine in {P}"] if prev else [])
    inf_table = table(inf_head, inf_rows, num_cols=(0, 2, 3, 4, 5), cls="inf")

    prov_rows = [[str(i), esc(p["name"]), n0(p["tickets"])] for i, p in enumerate(tp[:10], 1)]
    prov_table = table(["#", "Plate from", "Tickets"], prov_rows, num_cols=(0, 2), cls="prov")

    jumps_html = ""
    if jumps:
        jumps_html = (f'<p>The biggest jumps from {P} among these 25: '
                      + "; ".join(f"{esc(l['location'])}, from {n0(prev_loc(l['key']))} to {n0(l['tickets'])}" for l in jumps)
                      + ". Part of a change at one address can come from how officers typed it in each year, so treat single-address changes with some care.</p>")

    # ── Charts
    hour_svg = bar_chart(hours, [hour_label(h) for h in range(24)], f"Tickets by hour of day, {Y}",
                         f"Bar chart of {Y} Toronto parking tickets by hour. Peak at {hour_label(peak_h)} with {n0(hours[peak_h])} tickets; low at {hour_label(low_h)} with {n0(hours[low_h])}.",
                         highlight={peak_h}, every=3)
    dow_svg = bar_chart(dows, DAYS, f"Tickets by day of week, {Y}",
                        f"Bar chart by weekday. Most tickets on {DAYS_LONG[peak_d]} ({n0(dows[peak_d])}), fewest on {DAYS_LONG[low_d]} ({n0(dows[low_d])}).",
                        highlight={peak_d, low_d})
    mon_svg = bar_chart(months, MONTHS, f"Tickets by month, {Y}",
                        f"Bar chart by month. Most tickets in {MONTHS_LONG[peak_m]} ({n0(months[peak_m])}), fewest in {MONTHS_LONG[low_m]} ({n0(months[low_m])}).",
                        highlight={peak_m, low_m})

    # ── Copy
    title_tag = f"Toronto's Most Ticketed Parking Spots ({Y}) - Drivee"
    h1 = f"Where Toronto hands out the most parking tickets: {Y} data"
    descr = meta["description"]
    url = "https://www.drivee.ca/toronto-parking-ticket-hotspots/"

    lead_points = []
    who = f", {place(top)}," if place(top) else ""
    lead_points.append(
        f'<li><strong>One address got {n0(top["tickets"])} tickets.</strong> {esc(top["location"])}{esc(who)} '
        f'had {top["tickets"] / second["tickets"]:.1f} times as many as the next spot on the list. That is about {round(top["tickets"] / days_in_year)} a day, '
        f'and {money(top["fines"])} in set fines.</li>')
    if prev and rd:
        lead_points.append(
            f'<li><strong>Fewer tickets, bigger bill.</strong> Toronto wrote {chg(T, prev["rows"])[1:]} '
            f'{"fewer" if T < prev["rows"] else "more"} tickets in {Y} than in {P}, but total set fines went {"up" if F > prev["total_set_fines"] else "down"} {chg(F, prev["total_set_fines"])[1:]}. '
            f'The average set fine per ticket rose from {money(yoy["avg_prev"])} to {money(yoy["avg_cur"])}, after higher fines that show up in the data from {rd.strftime("%B")} {rd.day}, {rd.year}.</li>')
    if hours[3] > hours[8]:
        lead_points.append(
            f'<li><strong>3 am is busier than 8 am.</strong> {n0(hours[3])} tickets were written between 3 and 4 am, against {n0(hours[8])} between 8 and 9 am. '
            f'About one in {round(T / night)} tickets in {Y} was written between midnight and 6 am.</li>')
    lead_points = [p for p in lead_points if p]

    faq = [
        (f"Where does Toronto issue the most parking tickets?",
         f"In {Y}, the single most-ticketed address in the City of Toronto open data was {top['location']}" + (f" ({place(top)})" if place(top) else "") + f", with {n0(top['tickets'])} tickets and {money(top['fines'])} in set fines. "
         f"The busiest street overall was {streets[0]['street']}, with {n0(streets[0]['tickets'])} tickets across all its addresses and blocks."),
        (f"How many parking tickets did Toronto issue in {Y}?",
         f"The City of Toronto parking tickets dataset has {n0(T)} tickets dated {Y}, carrying {millions(F)} in set fines. "
         + (f"That is {chg(T, prev['rows'])[1:]} {'fewer' if T < prev['rows'] else 'more'} than the {n0(prev['rows'])} tickets in {P}. " if prev else "")
         + "The file covers tickets issued, not what was actually paid, and the City leaves out incomplete records."),
        ("What is the most common parking ticket in Toronto?",
         f"{INF_PLAIN.get(infs[0]['code'], title(infs[0]['description']))} (code {infs[0]['code']}), with {n0(infs[0]['tickets'])} tickets in {Y} and a typical set fine of {money(infs[0]['typical_fine'])}. "
         f"Next were {INF_PLAIN.get(infs[1]['code'], title(infs[1]['description'])).lower()} ({n0(infs[1]['tickets'])}) and {INF_PLAIN.get(infs[2]['code'], title(infs[2]['description'])).lower()} ({n0(infs[2]['tickets'])})."),
        ("What time of day do most Toronto parking tickets get written?",
         f"The busiest hour in {Y} was {hour_label(peak_h)} to {hour_label((peak_h + 1) % 24)}, with {n0(hours[peak_h])} tickets. "
         f"{DAYS_LONG[peak_d]} was the busiest day of the week and {DAYS_LONG[low_d]} the quietest. About {pct(night, T, 0)} of tickets were written between midnight and 6 am."),
    ]

    article_ld = {
        "@type": "Article",
        "headline": h1,
        "description": descr,
        "author": {"@type": "Person", "name": "Mike", "worksFor": {"@type": "Organization", "name": "Drivee", "url": "https://www.drivee.ca/"}},
        "publisher": {"@type": "Organization", "name": "Drivee", "url": "https://www.drivee.ca/",
                      "logo": {"@type": "ImageObject", "url": "https://www.drivee.ca/og-image.png"}},
        "datePublished": PROCESSED_ISO, "dateModified": PROCESSED_ISO,
        "mainEntityOfPage": url, "image": "https://www.drivee.ca/og-image.png",
        "isBasedOn": DATASET_PAGE,
    }
    dataset_ld = {
        "@type": "Dataset",
        "name": f"Toronto parking tickets by location, infraction and time, {Y} summary",
        "description": f"Aggregated counts and set fines for {n0(T)} City of Toronto parking tickets dated {Y}"
                       + (f", with {P} comparison" if prev else "")
                       + ": top locations, streets, infractions, hour, weekday, month and plate province. Derived from the City of Toronto Parking Tickets open dataset.",
        "url": url,
        "creator": {"@type": "Organization", "name": "City of Toronto", "url": "https://www.toronto.ca/"},
        "license": LICENCE_URL,
        "isBasedOn": DATASET_PAGE,
        "temporalCoverage": f"{Y}-01-01/{Y}-12-31",
        "spatialCoverage": {"@type": "Place", "name": "Toronto, Ontario, Canada"},
        "distribution": [
            {"@type": "DataDownload", "encodingFormat": "application/zip", "contentUrl": meta["resource_url"]},
            {"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": url + "data.json"},
        ],
    }
    crumbs_ld = {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Drivee", "item": "https://www.drivee.ca/"},
        {"@type": "ListItem", "position": 2, "name": "Toronto parking ticket hotspots", "item": url},
    ]}
    faq_ld = {"@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}
    ld = json.dumps({"@context": "https://schema.org", "@graph": [article_ld, dataset_ld, crumbs_ld, faq_ld]},
                    indent=2, ensure_ascii=False)

    top_streets_txt = ", ".join(s["street"] for s in streets[:3])
    oop_list = ", ".join(f'{p["name"]} ({n0(p["tickets"])})' for p in tp[:4])

    rows_note = ""
    if prev:
        rows_note = f" and {n0(prev['rows'])} for {P}"

    css = """
<style>
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:8px 0 32px}
.kpi{background:var(--paper);border:1px solid var(--line);border-radius:14px;padding:16px}
.kpi b{display:block;font-size:24px;font-weight:800;letter-spacing:-.5px;color:var(--ink)}
.kpi span{display:block;margin-top:4px;font-size:12.5px;line-height:1.35;color:var(--ink3)}
.findings{margin:0 0 28px 20px;font-family:var(--serif);font-size:18px;line-height:1.55;color:var(--ink2)}
.findings li{margin-bottom:12px}.findings strong{color:var(--ink)}
.body td.num,.body th.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.body td{font-size:14.5px}.body .muted{color:var(--ink3);font-weight:400;font-size:13px}
.body .code{font-family:var(--mono);font-size:11.5px}
.body table.loc{min-width:600px}.body table.loc td:nth-child(5){min-width:170px}.body table.inf{min-width:620px}.body .table-wrap table.prov{min-width:0;max-width:440px}.body table.inf td:nth-child(2){min-width:200px}
.body caption{caption-side:bottom;text-align:left;font-size:13px;color:var(--ink3);padding-top:8px}
figure.chart-fig{margin:8px 0 28px;background:var(--paper);border:1px solid var(--line);border-radius:14px;padding:16px 14px 10px}
figure.chart-fig figcaption{font-size:13.5px;color:var(--ink2);margin:0 4px 8px;font-weight:600}
svg.chart{display:block;width:100%;height:auto}
svg.chart .bar{fill:#A9BFF5}svg.chart .bar.hi{fill:var(--blue)}
svg.chart .grid{stroke:var(--line);stroke-width:1}
svg.chart .lbl{font:600 12px var(--font);fill:var(--ink3)}
svg.chart .val{font:700 12px var(--font);fill:var(--ink)}
.cite{background:var(--paper);border:1px solid var(--line);border-radius:12px;padding:14px 16px;font-family:var(--mono);font-size:12.5px;line-height:1.6;color:var(--ink2);word-break:break-word}
@media (max-width:720px){.kpis{grid-template-columns:repeat(2,1fr)}.kpi b{font-size:20px}.findings{font-size:16.5px}svg.chart .lbl{font-size:15px}}
</style>"""

    kpis = [
        (n0(T), f"tickets dated {Y}"),
        (millions(F), "in set fines"),
        (n0(round(per_day)), "tickets a day, on average"),
        ((chg(T, prev["rows"]) if prev else money(F / T)), (f"tickets vs {P}" if prev else "average set fine")),
    ]
    kpi_html = "".join(f'<div class="kpi"><b>{esc(v)}</b><span>{esc(l)}</span></div>' for v, l in kpis)

    page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>{esc(title_tag)}</title>
<meta name="description" content="{esc(descr)}"/>
<link rel="canonical" href="{url}"/>

<meta property="og:type" content="article"/>
<meta property="og:site_name" content="Drivee"/>
<meta property="og:title" content="{esc(h1)}"/>
<meta property="og:description" content="{esc(descr)}"/>
<meta property="og:url" content="{url}"/>
<meta property="og:image" content="https://www.drivee.ca/og-image.png"/>
<meta name="twitter:card" content="summary_large_image"/>
<meta property="og:locale" content="en_CA"/>
<meta property="article:published_time" content="{PROCESSED_ISO}"/>
<meta property="article:modified_time" content="{PROCESSED_ISO}"/>

<link rel="preconnect" href="https://fonts.googleapis.com"/>
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin/>
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=IBM+Plex+Serif:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600;700;800&display=swap" rel="stylesheet"/>
<link rel="stylesheet" href="/blog/blog.css"/>
{css}

<script type="application/ld+json">
{ld}
</script>
<script src="/assets/js/dv-analytics.js"></script>
</head>
<body>

<nav class="top">
  <a href="/" class="brand" style="text-decoration:none">Drivee<span class="dot">.</span></a>
  <div class="links">
    <a href="/">Home</a>
    <a href="/blog/">Blog</a>
    <a href="/#app">Get the app</a>
  </div>
  <a href="/#scan" class="cta">Scan your ticket →</a>
</nav>

<article class="article-wrap">

  <div class="crumbs">
    <a href="/">Drivee</a><span class="sep">/</span>Parking ticket hotspots
  </div>

  <h1 class="article-title">{esc(h1)}</h1>

  <div class="article-meta">
    <span class="author">Mike, Drivee Editorial</span>
    <span class="dot"></span>
    <span>Updated {PROCESSED}</span>
    <span class="dot"></span>
    <span>Source: City of Toronto Open Data</span>
  </div>

  <p class="lead">
    We counted every one of the {n0(T)} parking tickets in the City of Toronto's open data for {Y}{f", and compared them with {P}" if prev else ""}. Three things stood out.
  </p>

  <ol class="findings">
    {"".join(lead_points)}
  </ol>

  <div class="kpis">{kpi_html}</div>

  <div class="toc">
    <h4>On this page</h4>
    <ol>
      <li><a href="#locations">The 25 most-ticketed locations</a></li>
      <li><a href="#streets">The most-ticketed streets</a></li>
      <li><a href="#infractions">What people get ticketed for</a></li>
      <li><a href="#when">When tickets get written</a></li>
      <li><a href="#plates">Out-of-province plates</a></li>
      <li><a href="#practical">What this means if you park in Toronto</a></li>
      <li><a href="#faq">Common questions</a></li>
      <li><a href="#method">Methodology and caveats</a></li>
      <li><a href="#cite">How to cite this</a></li>
    </ol>
  </div>

  <div class="body">

    <h2 id="locations">The 25 most-ticketed locations in Toronto, {Y}</h2>
    <p>Ranked by number of tickets at one address or one block. Tickets written "near", "at" or "opposite" the same address are counted together. Set fines are the amounts printed on the tickets, not what was collected.</p>
    {loc_table}
    <p>Together these {len(locs)} locations account for {n0(sum(l["tickets"] for l in locs))} tickets, or {pct(sum(l["tickets"] for l in locs), T)} of the city total. {"; ".join(f"{esc(l['location'])} is {esc(place(l))}" for l in locs[:5] if place(l))}. At {len(off_street)} of the 25, the main charge is parking on private or municipal property: lots and grounds off the street, not curbside spots.</p>
    <p>{esc(rich["location"])} is the odd one out. {round(100 * rich["top_infraction_share"])}% of its {n0(rich["tickets"])} tickets were for {esc(INF_PLAIN.get(rich["top_infraction_code"], title(rich["top_infraction"])).lower())}, with a set fine of {money(rich["top_infraction_typical_fine"])}. That puts it {ORD.get(rich["rank_by_set_fines"], "#" + str(rich["rank_by_set_fines"]))} in the city by set fines, at {money(rich["fines"])}.</p>
    {jumps_html}

    <h2 id="streets">The most-ticketed streets</h2>
    <p>Here we add up every address and block on the same street, after removing house numbers and normalizing spellings (for example "Avenue" and "Ave"). Long streets naturally collect more tickets, so read this as where enforcement happens most, not where it is most likely per parked car.</p>
    {st_table}
    <p>{esc(top_streets_txt)} lead the list. {esc(streets[0]["street"])} alone had {n0(streets[0]["tickets"])} tickets and {money(streets[0]["fines"])} in set fines.</p>

    <h2 id="infractions">What people get ticketed for</h2>
    <p>The {len(infs)} most common infraction codes in {Y}. "Typical set fine" is the amount on most tickets for that code.{f" The last column shows the amounts used in {P}, before and after the {rd.strftime('%B')} {rd.year} increase." if prev and rd else ""}</p>
    {inf_table}
    <p>The top {len(infs)} codes cover {pct(sum(i["tickets"] for i in infs), T)} of all tickets.{(" Several everyday fines went up in " + rd.strftime("%B %Y") + ": in the data, the set fine for an unpaid pay-and-display machine went from " + " to ".join(money(a) for a in prev_inf.get("207", [])) + ", and for parking in a permit area without a permit from " + " to ".join(money(a) for a in prev_inf.get("29", [])) + ".") if prev and rd and len(prev_inf.get("207", [])) == 2 and len(prev_inf.get("29", [])) == 2 else ""}</p>

    <h2 id="when">When tickets get written</h2>
    <figure class="chart-fig">
      <figcaption>Tickets by hour of day, {Y}</figcaption>
      {hour_svg}
    </figure>
    <p>The busiest hour was {hour_label(peak_h)} to {hour_label((peak_h + 1) % 24)}, with {n0(hours[peak_h])} tickets. The quietest was {hour_label(low_h)} to {hour_label((low_h + 1) % 24)}. Enforcement never really stops: {n0(night)} tickets ({pct(night, T)}) were written between midnight and 6 am. The most common overnight charges were {"; ".join(f"{esc(INF_PLAIN.get(x['code'], title(x['description'])).lower())} ({n0(x['tickets'])})" for x in cur["night_top_infractions"][:3])}.</p>
    <figure class="chart-fig">
      <figcaption>Tickets by day of week, {Y}</figcaption>
      {dow_svg}
    </figure>
    <p>{DAYS_LONG[peak_d]} was the busiest day ({n0(dows[peak_d])} tickets) and {DAYS_LONG[low_d]} the quietest ({n0(dows[low_d])}).</p>
    <figure class="chart-fig">
      <figcaption>Tickets by month, {Y}</figcaption>
      {mon_svg}
    </figure>
    <p>{MONTHS_LONG[peak_m]} had the most tickets ({n0(months[peak_m])}) and {MONTHS_LONG[low_m]} the fewest ({n0(months[low_m])}). February is also the shortest month.</p>

    <h2 id="plates">Out-of-province plates</h2>
    <p>{n0(plates["ontario"])} tickets ({pct(plates["ontario"], T)}) went to Ontario plates. The other {n0(oop)} ({pct(oop, T)}) went to plates from elsewhere: {n0(plates["other_canada"])} from other provinces and territories and {n0(us)} from the US or other codes. The most common were {esc(oop_list)}.</p>
    {prov_table}
    <p>The dataset does not say why a plate is out of province, so we can't tell visitors from rental or fleet vehicles. The City also notes that some tickets on out-of-province vehicles are missing from the file because the record was incomplete, so the real share is likely a bit higher.</p>

    <h2 id="practical">What this means if you park in Toronto</h2>
    <ul>
      <li><strong>Private lots are where the volume is.</strong> The biggest single source of tickets is parking on private property, and the top of the location list is a university, a college and a hospital. Read the lot's own signs and pay at its machine or app, even if the street outside is free.</li>
      <li><strong>The machine is the second trap.</strong> Unpaid or unused pay-and-display machines produced {n0(sum(i["tickets"] for i in infs if i["code"] in ("207", "312")))} tickets in {Y}. Keep the receipt or the app confirmation. It is your best evidence if you dispute.</li>
      <li><strong>Permit streets are enforced at night.</strong> Parking in a permit area without a permit is one of the top codes, and {n0(next((x["tickets"] for x in cur["night_top_infractions"] if x["code"] == "29"), 0))} of those tickets were written between midnight and 6 am. If a sign mentions permits, assume it applies overnight. Our <a href="/parking-signs/">guide to Toronto parking signs</a> explains each one.</li>
      <li><strong>Rush-hour routes are expensive.</strong> Stopping on a signed rush-hour route had a set fine of {" or ".join(money(a) for a in next((i["fine_amounts"] for i in infs if i["code"] == "403"), []))} in {Y}, one of the highest on the list.</li>
      <li><strong>You can dispute.</strong> A ticket is an allegation, and errors in the location, time or plate happen. Here is <a href="/blog/how-to-dispute-parking-ticket-toronto.html">how to dispute a parking ticket in Toronto</a>. If you decide to pay, pay on time: see <a href="/blog/toronto-parking-ticket-late-fees.html">what late fees add to a Toronto ticket</a>.</li>
    </ul>

    <div class="scan-cta">
      <div class="scan-cta-txt">
        <h3>Got the ticket in front of you?</h3>
        <p>Snap a photo. Drivee reads it in seconds and tells you if it’s worth fighting, how many days you have left, and who can take it for a free case review. No signup.</p>
      </div>
      <a class="scan-cta-btn" href="/#scan">Check my ticket - free</a>
    </div>

    <h2 id="faq">Common questions</h2>
    {"".join(f"<h3>{esc(q)}</h3><p>{esc(a)}</p>" for q, a in faq)}

    <h2 id="method">Methodology and caveats</h2>
    <p><strong>Source.</strong> City of Toronto Open Data, <a href="{DATASET_PAGE}" rel="noopener">Parking Tickets</a> (Revenue Services), files <a href="{esc(meta["resource_url"])}" rel="noopener">parking-tickets-{Y}</a>{f' and <a href="{esc(meta["prev_resource_url"])}" rel="noopener">parking-tickets-{P}</a>' if prev else ""}. The {Y} file was last refreshed on the portal on {esc(meta["resource_modified"])}. Data processed {PROCESSED}.</p>
    <p><strong>Rows.</strong> {n0(T)} ticket records for {Y}{rows_note}. Every record was counted; no sampling.</p>
    <p><strong>Cleaning.</strong></p>
    <ul>
      <li>Locations were upper-cased, punctuation removed and spacing collapsed. Street types and directions were standardized (Street to St, Avenue to Ave, Boulevard to Blvd, East to E, and so on). A house number stuck to the street name, like "4700KEELE ST", was split.</li>
      <li>The location prefix (NR = near, AT = at, OPP = opposite, R/O = rear of, or a side of the street) was ignored, so all tickets tied to one address count together.</li>
      <li>Tickets recorded as a block ("east side of Nursewood Rd, south of Queen St E") are ranked as that block. Tickets with only a street name and no number or cross street count toward the street totals but not the location ranking. {n0(cur["rows_without_usable_location"])} records had no usable location and were left out of the location and street tables only.</li>
      <li>For streets, house numbers and ranges were removed and the rest of the address kept as the street name.</li>
      <li>Hours come from the time of infraction ({n0(cur["rows_without_time"])} records had no time). Days of the week come from the date of infraction.</li>
      <li>Plate code "PQ" (an older code for Quebec) was merged with "QC".</li>
    </ul>
    <p><strong>Caveats.</strong></p>
    <ul>
      <li>This is tickets issued, with the set fine printed on them. It does not show which tickets were paid, cancelled, reduced or won in a dispute, and it does not include late fees.</li>
      <li>The City says the file contains complete records only. Incomplete records, for example some out-of-province registrations or tickets paid before data entry, are left out. The City describes that volume as low.</li>
      <li>Addresses are typed by officers. Spelling variants we could not safely merge are counted separately, so counts per address and per street are, if anything, slightly low.</li>
      <li>The City says tickets are issued by Toronto Police Service personnel and by people the police certify and authorize to issue them. That is how tickets written on private property end up in the file.</li>
      <li>The City's dataset description says roughly 2.8 million tickets a year; the {Y} file has {n0(T)}. We report what is in the file.</li>
    </ul>
    <p>The summary numbers on this page are in <a href="/toronto-parking-ticket-hotspots/data.json">data.json</a>. The script that downloads and aggregates the data is <code>tools/build-ticket-hotspots.py</code> in our site repository and uses only the Python standard library.</p>
    <p><em>Contains information licensed under the <a href="{LICENCE_URL}" rel="noopener license">Open Government Licence - Toronto</a>.</em> Drivee is not affiliated with the City of Toronto or the Toronto Police Service.</p>

    <h2 id="cite">How to cite this</h2>
    <div class="cite">Drivee, "Where Toronto hands out the most parking tickets: {Y} data", {PROCESSED}. {url}<br>Data: City of Toronto Open Data, Parking Tickets, Open Government Licence - Toronto.</div>
    <p>You are welcome to use these figures and charts with a link to this page.</p>

  </div>

  <div class="related">
    <h3>Related guides</h3>
    <div class="related-grid">
      <a class="related-card" href="/blog/how-to-dispute-parking-ticket-toronto.html">
        <div class="kicker">Tickets</div>
        <h4>How to dispute a parking ticket in Toronto</h4>
      </a>
      <a class="related-card" href="/parking-signs/">
        <div class="kicker">Signs</div>
        <h4>Toronto parking signs, explained</h4>
      </a>
    </div>
  </div>

</article>

<footer class="foot">
  <p style="margin-bottom: 8px;">Drivee Editorial is independent. Not affiliated with the City of Toronto or the Toronto Police Service. Figures come from the City of Toronto open data and describe tickets issued, not legal advice about any single ticket.</p>
  <p><a href="/">Home</a><a href="/blog/">Blog</a><a href="/privacy.html">Privacy</a><a href="mailto:drivee.canada@gmail.com">Contact</a></p>
</footer>

</body>
</html>
"""
    return page


def public(summary):
    return {k: v for k, v in summary.items() if not k.startswith("_")}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cache", default=os.path.join(tempfile.gettempdir(), "drivee-parking-tickets"))
    ap.add_argument("--year", type=int, default=2025)
    ap.add_argument("--prev", type=int, default=2024, help="comparison year, 0 to skip")
    ap.add_argument("--json-only", action="store_true")
    args = ap.parse_args()

    pkg = fetch_package()
    res = resource_for(pkg, args.year)
    cur_zip = download(res, args.cache, args.year)
    print(f"aggregating {args.year}", file=sys.stderr)
    cur = summarize(aggregate(cur_zip, args.year), args.year)
    prev, pres = None, None
    if args.prev:
        pres = resource_for(pkg, args.prev)
        print(f"aggregating {args.prev}", file=sys.stderr)
        prev = summarize(aggregate(download(pres, args.cache, args.prev), args.prev), args.prev)

    os.makedirs(OUT_DIR, exist_ok=True)
    data = {
        "title": f"Toronto parking tickets {args.year}: summary",
        "source": DATASET_PAGE,
        "source_files": [res["url"]] + ([pres["url"]] if pres else []),
        "licence": "Open Government Licence - Toronto",
        "licence_url": LICENCE_URL,
        "attribution": "Contains information licensed under the Open Government Licence - Toronto.",
        "processed": PROCESSED_ISO,
        "notes": "Tickets issued with their set fine; not payments. Location counts merge NR/AT/OPP prefixes for the same address.",
        "current": public(cur),
    }
    if prev:
        p = public(prev)
        data["previous"] = {k: p[k] for k in ("year", "rows", "total_set_fines", "by_hour", "by_weekday_mon_first", "by_month", "plates")}
        data["previous"]["top_locations_current_keys"] = {
            l["key"]: prev["_loc_n"].get(l["key"], 0) for l in cur["top_locations"]}
    with open(os.path.join(OUT_DIR, "data.json"), "w") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    if args.json_only:
        return
    meta = {
        "resource_url": res["url"],
        "prev_resource_url": pres["url"] if pres else "",
        "resource_modified": dt.date.fromisoformat(res["last_modified"][:10]).strftime("%B %-d, %Y"),
    }
    T, F = cur["rows"], cur["total_set_fines"]
    meta["description"] = (f"{T:,} tickets and {millions(F)} in set fines: the Toronto addresses, streets, "
                           f"hours and infractions that drew the most parking tickets in {args.year}.")
    html_out = render_html(cur, prev, meta)
    with open(os.path.join(OUT_DIR, "index.html"), "w") as f:
        f.write(html_out)
    print(f"wrote {OUT_DIR}/index.html ({len(html_out.encode()):,} bytes)", file=sys.stderr)


if __name__ == "__main__":
    main()
