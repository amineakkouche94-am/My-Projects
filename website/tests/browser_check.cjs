// Browser checks of the built site (production files in ../docs/, served over HTTP):
// console errors, failed requests, broken images, horizontal overflow, keyboard focus, at 3 widths.
// Usage: node tests/browser_check.cjs [port]   (expects `python3 -m http.server <port> -d ../docs` running)
//        SITE_BASE=https://<user>.github.io/portfolio-site/ node tests/browser_check.cjs   (deployed copy)
const { chromium } = require('playwright');
const fs = require('node:fs');
(async () => {

const port = process.argv[2] || '8765';
const base = process.env.SITE_BASE || `http://127.0.0.1:${port}/`;  // SITE_BASE: check a deployed copy
const pages = ['index.html', ...fs.readdirSync(require('path').join(__dirname, '..', '..', 'docs', 'projects')).filter(f => f.endsWith('.html')).map(f => `projects/${f}`)];
const widths = [{ name: 'mobile', width: 375, height: 812 }, { name: 'tablet', width: 768, height: 1024 },
                { name: 'desktop', width: 1280, height: 900 }];
const browser = await chromium.launch();
const report = [];
let failures = 0;
for (const vp of widths) {
  const ctx = await browser.newContext({ viewport: { width: vp.width, height: vp.height }, deviceScaleFactor: 1 });
  for (const path of pages) {
    const page = await ctx.newPage();
    const errors = [];
    page.on('console', m => { if (m.type() === 'error') errors.push(`console: ${m.text()}`); });
    page.on('pageerror', e => errors.push(`pageerror: ${e.message}`));
    page.on('requestfailed', r => errors.push(`requestfailed: ${r.url()}`));
    page.on('response', r => { if (r.status() >= 400) errors.push(`HTTP ${r.status()}: ${r.url()}`); });
    await page.goto(base + path, { waitUntil: 'networkidle' });
    // load lazy images
    await page.evaluate(async () => { for (const img of document.images) { img.loading = 'eager'; } window.scrollTo(0, document.body.scrollHeight); });
    await page.waitForTimeout(300);
    const res = await page.evaluate(() => {
      const broken = [...document.images].filter(i => !i.complete || i.naturalWidth === 0).map(i => i.src);
      const overflow = document.documentElement.scrollWidth - window.innerWidth;
      const wide = [...document.querySelectorAll('body *')].filter(el => el.getBoundingClientRect().right > window.innerWidth + 1)
        .slice(0, 3).map(el => el.tagName + '.' + el.className);
      return { broken, overflow, wide, h1: document.querySelectorAll('h1').length, title: document.title };
    });
    if (path === 'index.html' || path.includes('ros2') || path.includes('industrial')) {
      const name = `${vp.name}_${path.replace('projects/', '').replace('.html', '')}.png`;
      await page.screenshot({ path: require('path').join(__dirname, '..', 'results', 'screenshots', name), fullPage: true });
    }
    // keyboard: first Tab focuses the skip link, which becomes visible
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.keyboard.press('Tab');
    const focus = await page.evaluate(() => {
      const el = document.activeElement; const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
      return { text: el.textContent.trim(), visible: r.left >= 0 && r.width > 0, outline: cs.outlineStyle };
    });
    const ok = errors.length === 0 && res.broken.length === 0 && res.overflow <= 0 && res.h1 === 1
      && focus.text === 'Skip to content' && focus.visible;
    if (!ok) failures++;
    report.push({ viewport: vp.name, page: path, ok, errors, broken: res.broken, overflow_px: res.overflow,
                  wide: res.wide, focus });
    await page.close();
  }
  await ctx.close();
}
await browser.close();
fs.writeFileSync(require('path').join(__dirname, '..', 'results', 'browser_check.json'), JSON.stringify(report, null, 2));
console.log(`${report.length} page loads, ${failures} with problems`);
for (const r of report.filter(r => !r.ok)) console.log(JSON.stringify(r));
process.exit(failures ? 1 : 0);
})();
