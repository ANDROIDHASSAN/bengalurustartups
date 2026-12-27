# Bengaluru Startups

A map of the companies working out of Bengaluru's coworking spaces: who sits where, what they do, whether they are a startup, how far they have raised, and whether they are hiring.

**Live map:** https://bengalurustartups.vercel.app

- 811 coworking spaces from 44 areas and 22 brands (WeWork, IndiQube, BHIVE, 91springboard, Awfis, Smartworks and more)
- 277 coworking buildings, about 2,100 companies inside or right next to them
- Each company researched on the web: what it does, type (startup, scaleup, SME, MNC office), funding stage, last round, investors, headcount, hiring, with a source link
- Filters for area, sector, startups, funded, early stage, MNC offices and hiring now

Data collected in December 2026. Things change: companies move, raise or shut down.

## Where the data comes from

1. **Coworking spaces:** Google Maps searches for each brand and area, filtered to coworking listings inside Bengaluru (`phase1.js`).
2. **Companies at each building:** Google Maps searched around every building at street zoom, keeping places within 60 m (`phase2.js`). "In building" means the listing names the building or sits within 15 m; otherwise it is marked nearby.
3. **Companies found on the web:** registered addresses at each building from public company registries (Zauba, Tofler, Credhive). A registered address does not prove a team still works there.
4. **Research:** one web search per company for what it does, funding and hiring. Anything not found is left unknown, never guessed.

Raw results live in `data/` (`spaces.jsonl`, `tenants.jsonl`, `research/`). `companies.csv` and `spaces.csv` are the cleaned tables.

## Run it locally

```bash
python3 map.py                      # rebuild map/data.js from the CSVs and data/research
cd map && python3 -m http.server 8770
```

Open http://127.0.0.1:8770. Use a local server rather than opening the file directly, or the map tiles will not load.

## Re-scanning

The scan drives Google Maps in a real browser (BrowserOS) and posts results to a small local server:

```bash
python3 sink.py &          # 127.0.0.1:8765, writes data/*.jsonl
python3 build.py q1        # queue area x brand searches, then run phase1.js until it returns {empty:true}
python3 build.py q2        # queue buildings, then run phase2.js until {empty:true}
python3 build.py csv       # write companies.csv and spaces.csv
python3 map.py
```

Google shows a CAPTCHA after roughly 50 to 100 buildings; `phase2.js` stops and leaves the rest queued.

## CI and deploys

- GitHub Actions (`.github/workflows/ci.yml`) reruns `map.py` on every push and pull request, fails if `map/data.js` is stale, and checks that every row parses and sits inside Bengaluru.
- Vercel serves the `map/` folder as a static site (`vercel.json`). Pushes to `main` deploy to production.

Map tiles © OpenStreetMap contributors.
