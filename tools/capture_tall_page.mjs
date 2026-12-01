// Screenshots of the built page at phone width and 250% text, in segments.
// One full-page capture taller than 16,384 px repeats the top of the page from that row on
// (qa/screenshots/phone-text-250.png), so each segment here is a plain viewport capture at a scroll offset.
// Run from the toolkit's QA folder, whose node_modules holds Playwright:
//   cd <toolkit>/qa && node <package>/tools/capture_tall_page.mjs <package>
import { createRequire } from "node:module";
import crypto from "node:crypto";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";

const { chromium } = createRequire(path.join(process.cwd(), "package.json"))("playwright");
const pkg = path.resolve(process.argv[2] || ".");
const dist = path.join(pkg, "website/dist");
const shots = path.join(pkg, "qa/screenshots");
const cfg = JSON.parse(fs.readFileSync(path.join(pkg, "website/qa.config.json"), "utf8"));
const WIDTH = 390, SEGMENT = 5000, SCALE = 250;
const TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".json": "application/json",
  ".woff2": "font/woff2", ".svg": "image/svg+xml", ".png": "image/png", ".txt": "text/plain; charset=utf-8" };
const sha = (buf) => crypto.createHash("sha256").update(buf).digest("hex");

const server = http.createServer((req, res) => {
  const rel = decodeURIComponent(new URL(req.url, "http://x").pathname).replace(/^\/+/, "") || "index.html";
  const file = path.join(dist, rel);
  if (!file.startsWith(dist) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { "content-type": TYPES[path.extname(file)] || "application/octet-stream", "cache-control": "no-store" });
  res.end(fs.readFileSync(file));
});
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const browser = await chromium.launch({ channel: cfg.chromeChannel || "chrome", headless: true });
let report;
try {
  const context = await browser.newContext({ viewport: { width: WIDTH, height: 844 } });
  const page = await context.newPage();
  await page.goto(`http://127.0.0.1:${server.address().port}/`, { waitUntil: "domcontentloaded" });
  await page.waitForSelector(cfg.readySelector, { state: "attached", timeout: 15000 });
  await page.evaluate((s) => { document.documentElement.style.fontSize = s + "%"; }, SCALE);
  await page.waitForTimeout(300);
  const total = await page.evaluate(() => document.documentElement.scrollHeight);
  // The page has no viewport-height units, so a taller viewport changes no layout, only how much one capture holds.
  await page.setViewportSize({ width: WIDTH, height: SEGMENT });
  await page.waitForTimeout(300);
  const segments = [];
  for (let y = 0, i = 1; y < total; y += SEGMENT, i++) {
    await page.evaluate((top) => window.scrollTo(0, top), y);
    await page.waitForTimeout(150);
    const top = await page.evaluate(() => window.scrollY);
    const file = `phone-text-${SCALE}-part-${i}.png`;
    const png = await page.screenshot({ path: path.join(shots, file) });
    segments.push({ file, page_rows: [top, top + SEGMENT], sha256: sha(png) });
  }
  const after = await page.evaluate(() => document.documentElement.scrollHeight);
  report = {
    generated_at: new Date().toISOString(), viewport_width: WIDTH, text_scale_percent: SCALE, segment_height: SEGMENT,
    page_height_before: total, page_height_after: after, segments,
    covered_to_bottom: segments.length > 0 && segments[segments.length - 1].page_rows[1] >= after,
    index_html_sha256: sha(fs.readFileSync(path.join(dist, "index.html"))),
  };
  await context.close();
} finally {
  await browser.close();
  server.close();
}
fs.writeFileSync(path.join(pkg, "qa/tall-capture.json"), JSON.stringify(report, null, 1) + "\n");
console.log(`${report.segments.length} segments, page height ${report.page_height_after} px, covered to bottom: ${report.covered_to_bottom}`);
process.exit(report.covered_to_bottom && report.page_height_before === report.page_height_after ? 0 : 1);
