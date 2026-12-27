"""Queue + output builder for the coworking-tenants agent.
  python3 build.py q1    -> data/q1.queue.json  (Maps search queries for coworking spaces; skips ones already done)
  python3 build.py q2    -> data/q2.queue.json  (deduped coworking buildings to scan for tenants; skips done)
  python3 build.py csv   -> spaces.csv + companies.csv
"""
import csv, json, math, re, sys
from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)
COWORK = re.compile(r"cowork|co-work|office space|business cent|shared office|workspace|serviced office|virtual office", re.I)


def load(name):
    f = DATA / f"{name}.jsonl"
    return [json.loads(l) for l in f.open()] if f.exists() else []


def dist_m(a, b):
    dy = (a["lat"] - b["lat"]) * 111_320
    dx = (a["lng"] - b["lng"]) * 111_320 * math.cos(math.radians(a["lat"]))
    return math.hypot(dx, dy)


def spaces():
    """Unique coworking places (by place_id), only ones Maps tags as coworking/office space."""
    seen = {}
    for r in load("spaces"):
        if COWORK.search(r["snippet"] + " " + r["name"]) and 12.7 < r["lat"] < 13.3 and 77.3 < r["lng"] < 77.9:
            seen.setdefault(r["place_id"], r)
    return list(seen.values())


def buildings(sp):
    """Cluster spaces within 40 m into one building, so a tower with 3 coworking brands is scanned once.
    ponytail: O(n^2) greedy clustering, fine for <2k spaces."""
    out = []
    for s in sp:
        for b in out:
            if dist_m(s, b) < 40:
                b["spaces"].append(s["name"])
                break
        else:
            out.append({"bid": s["place_id"], "lat": s["lat"], "lng": s["lng"], "spaces": [s["name"]]})
    return out


def q1():
    cfg = json.loads((ROOT / "queries.json").read_text())
    qs = [f"coworking space in {a} Bangalore" for a in cfg["areas"]] + [f"{b} Bangalore" for b in cfg["brands"]]
    done = {r["query"] for r in load("q1done")}
    todo = [q for q in qs if q not in done]
    (DATA / "q1.queue.json").write_text(json.dumps(todo))
    print(f"q1 queue: {len(todo)} of {len(qs)} queries")


def priority(b):
    """Known brands first, then buildings holding several coworking spaces."""
    brands = [x.lower().split()[0] for x in json.loads((ROOT / "queries.json").read_text())["brands"]]
    hit = any(n.lower().split()[0] in brands for n in b["spaces"])
    return (not hit, -len(b["spaces"]))


def q2(cap=300):
    bs = sorted(buildings(spaces()), key=priority)[:cap]
    done = {r["bid"] for r in load("q2done") if r["n"] > 0}  # n=0 rows get re-scanned (blocked scans look like n=0)
    todo = [b for b in bs if b["bid"] not in done]
    (DATA / "q2.queue.json").write_text(json.dumps(todo, ensure_ascii=False))
    print(f"spaces {sum(len(b['spaces']) for b in bs)} in {len(bs)} buildings; q2 queue: {len(todo)}")


def cell(v):  # keep spreadsheet apps from running scraped text as a formula; map.py strips the quote
    return "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


def to_csv():
    sp = spaces()
    with open(ROOT / "spaces.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["name", "snippet", "lat", "lng", "maps_url"])
        for s in sorted(sp, key=lambda s: s["name"]):
            w.writerow([cell(s["name"]), cell(s["snippet"]), s["lat"], s["lng"], s["url"]])
    space_ids = {s["place_id"] for s in sp}
    rows = {}
    for r in load("tenants"):
        if r["place_id"] in space_ids or COWORK.search(r["name"]):
            continue  # the coworking itself, not a tenant
        k = (r["place_id"], r["bid"])
        rows.setdefault(k, r)
    with open(ROOT / "companies.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["company", "category_address", "coworking_building", "in_building", "distance_m", "lat", "lng", "maps_url"])
        for r in sorted(rows.values(), key=lambda r: (r["building"], r["name"])):
            snip = r["snippet"].split("[")[0].strip()
            # confirmed = the company's own Maps address names the coworking brand (e.g. "BHIVE, L-148")
            brands = {n.split()[0].lower() for n in r["building"].split(" | ") if len(n.split()[0]) > 3}
            yes = "confirmed" if any(b in snip.lower() for b in brands) or r["d"] <= 15 else "nearby"
            w.writerow([cell(r["name"]), cell(snip), cell(r["building"]), yes, r["d"], r["lat"], r["lng"], r["url"]])
    print(f"spaces.csv {len(sp)} rows; companies.csv {len(rows)} rows "
          f"({len({r['name'] for r in rows.values()})} unique companies)")


if __name__ == "__main__":
    {"q1": q1, "q2": q2, "csv": to_csv}[sys.argv[1]]()
