// Downloads the Oregon Lottery's monthly "Sports Betting Activity" PDFs from the
// FilesAnywhere folder the Lottery shares publicly ("Oregon Lottery Sports Betting
// Reports"). The share only works inside a browser session, so this uses Playwright.
//
//   node or_fetch.js <dest dir> <first year>
// Prints one JSON line per file: {"name", "key", "path"}; skips files already in <dest dir>.
const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");

const LINK = "906b648b8e65a9aa729e";
const PAGE = `https://private.filesanywhere.com/guest/fs?v=${LINK}&C=915`;

(async () => {
  const [dest, firstYear] = [process.argv[2], parseInt(process.argv[3] || "2024", 10)];
  fs.mkdirSync(dest, { recursive: true });
  const px = process.env.HTTPS_PROXY || process.env.https_proxy;
  const browser = await chromium.launch({ proxy: px ? { server: px } : undefined });
  const page = await (await browser.newContext({ acceptDownloads: true })).newPage();
  await page.goto(PAGE, { waitUntil: "networkidle", timeout: 90000 });
  const list = async (p) => page.evaluate(async ([p, link]) => {
    const q = new URLSearchParams({ continuationToken: "", path: p, sortColumn: "name", sortOrder: 0,
                                    IncludeCurrent: "true", page: 1, linkId: link });
    const r = await fetch("/guest/FileShare/Explorer?" + q,
      { headers: { "X-Requested-With": "XMLHttpRequest", "Content-Type": "application/json" } });
    return (await r.json()).exploreObjects.map(o => ({ key: o.key, name: o.displayText, type: o.entryType }));
  }, [p, LINK]);
  const roots = (await list("/")).filter(o => o.type === 0);
  for (const root of roots) {
    const years = (await list(root.key + "/")).filter(o => o.type === 0 && +o.name >= firstYear);
    for (const y of years) {
      for (const f of (await list(y.key + "/")).filter(o => o.type !== 0 && /\.pdf$/i.test(o.name))) {
        const out = path.join(dest, f.name.replace(/[^\w .-]/g, "_"));
        if (!fs.existsSync(out) || y.name >= String(new Date().getFullYear() - 1)) {
          const [d] = await Promise.all([
            page.waitForEvent("download", { timeout: 90000 }),
            page.evaluate(([k]) => directDownload(k, 8), [f.key]),
          ]);
          await d.saveAs(out);
        }
        console.log(JSON.stringify({ name: f.name, key: f.key, path: out }));
      }
    }
  }
  await browser.close();
})().catch(e => { console.error(e.message); process.exit(1); });
