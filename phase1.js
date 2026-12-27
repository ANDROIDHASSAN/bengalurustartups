// BrowserOS neo `run` body. Phase 1: collect coworking spaces across Bangalore from Google Maps.
// Pops search queries from data/q1.queue.json via the local sink. Paste as `code`; repeat until {empty:true}.
const PER_ROUND = 3, BUDGET_MS = 35000;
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
let done = 0, rowsN = 0;
while (Date.now() - t0 < BUDGET_MS) {
  const qs = await next('q1', PER_ROUND);
  if (!qs.length) return {empty: true, done, rowsN};
  const pages = await Promise.all(qs.map(q => browser.open('https://www.google.com/maps/search/' + encodeURIComponent(q))));
  const res = await Promise.all(pages.map((p, i) => feedPlaces(p, 5).then(rs => (rs.forEach(r => r.query = qs[i]), rs)).catch(() => [])));
  await Promise.all(pages.map(p => p.close()));
  await sink('spaces', res.flat());
  await sink('q1done', qs.map((q, i) => ({query: q, n: res[i].length})));
  done += qs.length; rowsN += res.flat().length;
}
return {empty: false, done, rowsN};
