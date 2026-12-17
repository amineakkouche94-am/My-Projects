// Browser half of scripts/hmi_screenshots.py: real clicks on the HMI, screenshots of each state.
import { createRequire } from "module";
const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const out = process.argv[2];
const HMI = "http://127.0.0.1:8080/";
const ctrl = (op, body = {}) => fetch(`http://127.0.0.1:8081/${op}`, {method: "POST",
  headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)}).then(r => r.json());
const sleep = (ms) => new Promise(r => setTimeout(r, ms));

const browser = await chromium.launch();
const page = await browser.newPage({viewport: {width: 1440, height: 900}, deviceScaleFactor: 2});
const waitText = (sel, text, timeout = 30000) =>
  page.waitForFunction(([s, t]) => document.querySelector(s).textContent.includes(t), [sel, text], {timeout});
async function shot(name, note) {
  await page.screenshot({path: `${out}/${name}.png`});
  await ctrl("note", {screen: name, note});
  console.log("captured", name);
}
try {
  await page.goto(HMI);
  await waitText("#c-data", "LIVE");
  await sleep(1500);
  await shot("hmi_01_manual_stopped", "after power-up: MANUAL, STOPPED, all outputs off");

  await page.click("#b-auto");
  await waitText("#c-mode", "AUTO");
  await page.click("button[data-cmd=START]");
  await page.click("#b-con-on");
  await waitText("#c-state", "TRANSFER");
  await ctrl("wait", {key: "lvl201_true", ge: 45, timeout: 30});
  await sleep(800);
  await shot("hmi_02_auto_transfer", "AUTO, transfer running, consumer on (all clicked on the HMI)");

  await ctrl("inject", {fault: "estop"});
  await waitText("#c-state", "TRIP");
  await sleep(1500);
  await shot("hmi_03_estop_trip", "E-stop pressed during transfer: trip, first-out, IL5, horn");

  await ctrl("clear", {fault: "estop"});
  await sleep(500);
  await page.click("button[data-cmd=ACK]");
  await sleep(300);
  await page.click("button[data-cmd=RESET]");
  await sleep(300);
  await page.click("button[data-cmd=START]");
  await waitText("#c-state", "TRANSFER");
  await sleep(1000);
  await ctrl("link", {up: false});
  await waitText("#c-io", "LOST");
  await sleep(1500);
  await shot("hmi_04_remote_io_lost", "remote I/O link down: COMM trip, outputs de-energised by both sides");

  await ctrl("link", {up: true});
  await sleep(2500);
  await page.click("button[data-cmd=ACK]");
  await sleep(300);
  await page.click("button[data-cmd=RESET]");
  await sleep(500);
  await page.click("#b-manual");
  await waitText("#c-mode", "MANUAL");
  await sleep(300);
  await page.click("button[data-out=P101]");
  await sleep(1500);
  await shot("hmi_05_manual_interlock", "MANUAL, pump requested alone: refused by interlock IL2 (no open path)");

  await ctrl("kill");
  await waitText("#c-data", "STALE", 10000);
  await sleep(500);
  await shot("hmi_06_plc_stale", "PLC runtime killed: the HMI marks its data stale within 2 s");
} finally {
  await browser.close();
}
