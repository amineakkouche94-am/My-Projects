// Screenshot of the gcovr HTML coverage report (make coverage writes build/cov/html/index.html).
// Usage: node scripts/capture/coverage_shot.cjs [out.png]
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const root = path.resolve(__dirname, '..', '..');
  const out = process.argv[2] || path.join(root, 'docs', 'figures', 'gcovr_coverage.png');
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 470 }, deviceScaleFactor: 1 });
  await page.goto('file://' + path.join(root, 'build', 'cov', 'html', 'index.html'));
  await page.waitForTimeout(500);
  await page.screenshot({ path: out, fullPage: false });
  await browser.close();
  console.log('saved', out);
})();
