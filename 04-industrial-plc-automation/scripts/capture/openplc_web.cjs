// Screenshots of the OpenPLC v3 runtime web interface running plc/tt100.st:
// dashboard after "Start PLC" (status, program, runtime log with the RIO1 Modbus link).
// Start first: the remote I/O station (python3 -m sim.io_station --port 5502) and the OpenPLC web server
// (cd third_party/OpenPLC_v3/webserver && ../.venv/bin/python3 webserver.py), program tt100.st built and selected.
// Usage: node scripts/capture/openplc_web.cjs [outdir]
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const root = path.resolve(__dirname, '..', '..');
  const out = process.argv[2] || path.join(root, 'docs', 'figures');
  const base = process.env.OPENPLC_URL || 'http://localhost:8080';
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1360, height: 760 }, deviceScaleFactor: 1 });
  await page.goto(base + '/login');
  await page.fill('input[name=username]', process.env.OPENPLC_USER || 'openplc');
  await page.fill('input[name=password]', process.env.OPENPLC_PASS || 'openplc');
  await Promise.all([page.waitForNavigation(), page.click('form.login-form button')]);
  await page.goto(base + '/start_plc');
  await page.waitForTimeout(6000);
  await page.goto(base + '/dashboard');
  await page.waitForTimeout(1500);
  await page.screenshot({ path: path.join(out, 'openplc_dashboard.png') });
  await browser.close();
  console.log('saved', out);
})();
