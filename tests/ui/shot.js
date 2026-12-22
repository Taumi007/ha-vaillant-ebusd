// Screenshots of the panel with the data of the integration test.
//   UI_DUMP=1 pytest -q tests/test_integration.py -k panel
//   python3 -m http.server 8765 --bind 127.0.0.1   (repository root)
//   node tests/ui/shot.js [out-dir]                (Playwright, Chromium)
const { chromium, devices } = require("playwright");

const BASE = "http://127.0.0.1:8765/tests/ui/index.html";
const out = process.argv[2] ?? ".";
const tabs = ["overview", "heating", "hot_water", "ventilation", "energy", "service"];

(async () => {
  const browser = await chromium.launch();
  for (const [name, options, query] of [
    ["desktop", { viewport: { width: 1280, height: 860 } }, ""],
    ["dark", { viewport: { width: 1280, height: 860 } }, "?dark"],
    ["phone", { ...devices["iPhone 14"] }, "?narrow"],
  ]) {
    const page = await (await browser.newContext(options)).newPage();
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.stack));
    page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
    await page.goto(BASE + query);
    await page.waitForTimeout(600);
    for (const tab of tabs) {
      await page.evaluate((key) => panel.setTab(key), tab);
      await page.waitForTimeout(100);
      await page.screenshot({ path: `${out}/${name}-${tab}.png` });
      const wide = await page.evaluate(() => { const v = panel.shadowRoot.querySelector(".view"); return v.scrollWidth - v.clientWidth; });
      if (wide > 0) errors.push(`${tab} is ${wide}px too wide`);
    }
    // Change a setting and write a program.
    await page.evaluate(() => panel.setTab("heating"));
    await page.getByRole("button", { name: "Heizkurve +" }).click();
    await page.getByRole("button", { name: "Heizkurve +" }).click();
    await page.waitForTimeout(1200);
    await page.getByRole("button", { name: "Bearbeiten" }).first().click();
    await page.waitForTimeout(300);
    await page.getByRole("button", { name: "Zeitfenster hinzufügen" }).click();
    await page.screenshot({ path: `${out}/${name}-editor.png` });
    await page.getByRole("button", { name: "Speichern" }).click();
    await page.waitForTimeout(300);
    const calls = await page.evaluate(() => window.calls.filter((c) => !c.type?.endsWith("/get")));
    console.log(name, JSON.stringify(calls), "errors:", errors);
  }
  await browser.close();
})();
