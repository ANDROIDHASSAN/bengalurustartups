"""Build map/data.js from companies.csv + spaces.csv for map/index.html. Run: python3 map.py"""
import csv, json, re, math
from pathlib import Path

D = Path(__file__).parent
# ponytail: approximate area centres, nearest within 3 km wins; swap for ward polygons if precision matters
AREAS = {
    "Koramangala": (12.9352, 77.6245), "HSR Layout": (12.9116, 77.6474), "Indiranagar": (12.9719, 77.6412),
    "Whitefield": (12.9698, 77.7500), "Bellandur": (12.9304, 77.6784), "Marathahalli": (12.9569, 77.7011),
    "Electronic City": (12.8452, 77.6602), "Sarjapur Road": (12.9100, 77.6870), "JP Nagar": (12.9063, 77.5857),
    "Jayanagar": (12.9250, 77.5938), "BTM Layout": (12.9166, 77.6101), "MG Road": (12.9756, 77.6050),
    "Domlur": (12.9610, 77.6387), "Hebbal": (13.0358, 77.5970), "Manyata Tech Park": (13.0451, 77.6200),
    "Yelahanka": (13.1007, 77.5963), "Malleshwaram": (13.0035, 77.5710), "Rajajinagar": (12.9915, 77.5520),
    "Banashankari": (12.9255, 77.5468), "Bannerghatta Road": (12.8890, 77.5970), "KR Puram": (13.0076, 77.6950),
    "Mahadevapura": (12.9916, 77.7066), "Old Airport Road": (12.9600, 77.6550), "Vasanth Nagar": (12.9890, 77.5930),
    "Kalyan Nagar": (13.0240, 77.6400), "HBR Layout": (13.0350, 77.6320), "Yeshwanthpur": (13.0280, 77.5400),
    "Basavanagudi": (12.9420, 77.5750), "Ulsoor": (12.9810, 77.6200), "Brookefield": (12.9670, 77.7180),
    "Bommanahalli": (12.9020, 77.6230), "Hosur Road": (12.8900, 77.6380), "Kadubeesanahalli": (12.9380, 77.6970),
    "Frazer Town": (12.9970, 77.6140), "RT Nagar": (13.0210, 77.5950), "Residency Road": (12.9680, 77.6000),
}
SECTORS = [  # first match wins
    ("Coworking", r"cowork|office space|shared office|business cent|virtual office"),
    ("Real estate", r"real estate|builder|construction|propert|interior|architect"),
    ("Software & IT", r"software|\bit\b|information tech|technolog|computer|web|app develop|data|cloud|saas|digital|tech"),
    ("Consulting", r"consult|management|advisory|business service"),
    ("Finance", r"financ|account|bank|insurance|tax|chartered|invest|loan|audit"),
    ("Marketing & media", r"marketing|advertis|media|design|brand|print|photo|video|event"),
    ("Staffing & HR", r"recruit|staffing|employment|placement|\bhr\b|manpower"),
    ("Education", r"educat|training|institute|academy|school|coaching|college"),
    ("Health", r"health|medical|clinic|pharma|hospital|diagnos|wellness"),
    ("Manufacturing", r"manufactur|industr|engineering|electric|supplier|wholesal|export"),
    ("Legal", r"law|legal|advocate|attorney|notary"),
]

def area(lat, lng):
    best, bd = "Other", 3.0
    for n, (a, b) in AREAS.items():
        d = math.hypot((lat - a) * 111, (lng - b) * 108.5)
        if d < bd: best, bd = n, d
    return best

def category(snip):
    s = re.sub(r"^(No reviews|[\d.]+\(\d[\d,]*\))", "", snip).strip()
    head = re.split(r"\s{2}|\s[\ue000-\uf8ff]|\s·|Closed|Open|\d", s, 1)[0].strip()
    if head.startswith("Real Estate"): return "Real estate builder"
    w = head.split(" ")  # Maps categories are "Software company": words after the first are lowercase
    out = w[:1] + [x for x in __import__("itertools").takewhile(lambda x: x[:1].islower() or x in ("&", "-"), w[1:])]
    return " ".join(out).rstrip("&- ,")[:40]

def sector(cat, name):
    t = (cat + " " + name).lower()
    return next((n for n, rx in SECTORS if re.search(rx, t)), "Other")

def pid(url):
    m = re.search(r"!19s(ChIJ[\w-]+)", url); return m.group(1) if m else ""

rows = []
unq = lambda v: v[1:] if v[:2] in ("'=", "'+", "'-", "'@", "'\t", "'\r") else v  # undo build.cell()
for r in csv.DictReader(open(D / "companies.csv")):
    r = {k: unq(v) for k, v in r.items()}
    lat, lng = float(r["lat"]), float(r["lng"]); cat = category(r["category_address"])
    rows.append([r["company"], cat, sector(cat, r["company"]), r["coworking_building"],
                 r["in_building"] == "confirmed", round(lat, 6), round(lng, 6), area(lat, lng), pid(r["maps_url"])])
spaces = [[unq(r["name"]), round(float(r["lat"]), 6), round(float(r["lng"]), 6), pid(r["maps_url"])]
          for r in csv.DictReader(open(D / "spaces.csv"))]
EN = {}  # web research from data/research/enrich_out_*.jsonl, keyed by lowercase company name
for f in sorted((D / "data" / "research").glob("enrich_out_*.jsonl")):
    for line in open(f):
        try: e = json.loads(line)
        except ValueError: continue
        EN[str(e.get("company", "")).strip().lower()] = {
            k: e.get(src) for k, src in [("w", "website"), ("d", "what_they_do"), ("t", "type"), ("s", "sector"),
                                         ("y", "founded"), ("f", "funding_stage"), ("r", "last_round"), ("i", "investors"),
                                         ("h", "headcount"), ("x", "still_at_building"), ("j", "hiring"), ("n", "notable"),
                                         ("c", "confidence"), ("b", "brand")] if e.get(src) not in (None, "", [], "unknown")}
        src = [u for u in e.get("sources") or [] if isinstance(u, str) and u.startswith("http")]
        if src: EN[str(e.get("company", "")).strip().lower()]["u"] = src[0]
# tenants found on the web (registry addresses), pinned at their building's coordinates; r[9] = "w"
R = D / "data" / "research"
bpos = {b["building"]: (float(b["lat"]), float(b["lng"])) for f in sorted(R.glob("disc_in_*.json")) for b in json.load(open(f))}
have = {r[0].strip().lower() for r in rows}
for f in sorted(R.glob("disc_out_*.jsonl")):
    for line in open(f):
        try: d = json.loads(line)
        except ValueError: continue
        n, b = str(d.get("company", "")).strip(), d.get("building", "")
        if not n or n.lower() in have or b not in bpos: continue
        have.add(n.lower()); lat, lng = bpos[b]; e = EN.get(n.lower(), {})
        if "u" not in e and str(d.get("evidence_url", "")).startswith("http"): e["u"] = d["evidence_url"]; EN[n.lower()] = e
        rows.append([n, e.get("s", ""), sector(e.get("s", ""), n), b, False, round(lat, 6), round(lng, 6), area(lat, lng), "", "w"])
(D / "map").mkdir(exist_ok=True)
J =lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"))
(D / "map" / "data.js").write_text(f"window.CO={J(rows)};\nwindow.SP={J(spaces)};\nwindow.EN={J(EN)};\n")
if __name__ == "__main__":
    from collections import Counter
    assert area(12.9352, 77.6245) == "Koramangala" and area(13.5, 77.0) == "Other"
    assert sector("Software company", "") == "Software & IT"
    print(len(rows), "companies,", len(spaces), "spaces")
    print(Counter(r[2] for r in rows).most_common()); print(Counter(r[7] for r in rows).most_common(8))
    print(sum(1 for r in rows if not r[8]), "without place id")
    print(sum(1 for r in rows if r[0].strip().lower() in EN), "listings with web research;", len(EN), "researched")
