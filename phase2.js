// BrowserOS neo `run` body. Phase 2: scan coworking buildings for companies at the same spot.
// Pops buildings from data/q2.queue.json via the local sink, searches Maps around each one at zoom 20,
// keeps places within RADIUS metres. Paste the whole file as the `code` of one run call; repeat until it returns {empty:true}.
const PER_ROUND = 2, BUDGET_MS = 38000, RADIUS = 60;
const SEARCHES = ["company"];
const t0 = Date.now();
const feedPlaces = async (p, scrolls) => {
  const w = await p.waitForSelector('div[role="feed"]', {timeout: 12000}); if (!w.matched) return [];
  for (let i = 0; i < scrolls; i++) { const r = await p.evaluateInPage(() => { const f = document.querySelector('div[role="feed"]'); if (!f) return 1; f.scrollTop = f.scrollHeight; return document.body.innerText.includes("You've reached the end") ? 1 : 0; }, null, {settle: true}); if (r && r.value === 1) break; }
  const t = await p.read('div[role="feed"]');
  const re = /\[([^\]]{2,120})\]\((https:\/\/www\.google\.com\/maps\/place\/[^)]*?!1s(0x[0-9a-f]+:0x[0-9a-f]+)[^)]*?!3d(-?[\d.]+)!4d(-?[\d.]+)[^)]*)\)/g;
  const out = {}; let m;
  while ((m = re.exec(t))) { const after = t.slice(re.lastIndex, re.lastIndex + 400).replace(/\[[^\]]*\]\([^)]*\)/g, ' '); const name = m[1]; let snip = after.startsWith(name) ? after.slice(name.length) : after; snip = snip.split('# Sponsored')[0].replace(/\s+/g, ' ').trim().slice(0, 160); out[m[3]] = {name, place_id: m[3], lat: +m[4], lng: +m[5], snippet: snip, url: m[2].split('?')[0]}; }
  return Object.values(out);
};
const local = async (path) => { const s = await browser.open('http://127.0.0.1:8765' + path); const t = await s.read(); await s.close(); return t; };
const sink = async (file, rows) => { let b = []; const flush = async () => { if (!b.length) return; const t = await local('/save?f=' + file + '&d=' + encodeURIComponent(JSON.stringify(b))); if (!/ok \d+/.test(t)) throw new Error('sink-fail'); b = []; }; for (const r of rows) { b.push(r); if (encodeURIComponent(JSON.stringify(b)).length > 40000) { b.pop(); await flush(); b.push(r); } } await flush(); };
const next = async (q, n) => { const t = await local(`/next?q=${q}&n=${n}`); const m = /```\w*\s*([\s\S]*?)```/.exec(t); return JSON.parse(m ? m[1] : '[]'); };
const dist = (a, b) => Math.hypot((a.lat - b.lat) * 111320, (a.lng - b.lng) * 111320 * Math.cos(a.lat * Math.PI / 180));
let scanned = 0, found = 0;
while (Date.now() - t0 < BUDGET_MS) {
  const bs = await next('q2', PER_ROUND);
  if (!bs.length) return {empty: true, scanned, found};
  const jobs = bs.flatMap(b => SEARCHES.map(s => ({b, s})));
  const pages = await Promise.all(jobs.map(j => browser.open(`https://www.google.com/maps/search/${encodeURIComponent(j.s)}/@${j.b.lat},${j.b.lng},20z`)));
  const res = await Promise.all(pages.map(p => feedPlaces(p, 2).catch(() => [])));
  await Promise.all(pages.map(p => p.close()));
  if (res.every(r => !r.length)) return {blocked: true, scanned, found, hint: 'all feeds empty - likely Google CAPTCHA; batch not marked done'};
  const rows = [];
  res.forEach((places, i) => { const b = jobs[i].b; for (const pl of places) { const d = Math.round(dist(pl, b)); if (d <= RADIUS) rows.push({...pl, d, bid: b.bid, building: b.spaces.join(' | ')}); } });
  await sink('tenants', rows);
  await sink('q2done', bs.map(b => ({bid: b.bid, n: rows.filter(r => r.bid === b.bid).length})));
  scanned += bs.length; found += rows.length;
}
return {empty: false, scanned, found};
