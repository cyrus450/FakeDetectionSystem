// Run with Playwright installed outside the application dependency tree.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const base = process.env.WEB_URL || "http://127.0.0.1:3000";

(async () => {
  const browser = await chromium.launch({
    channel: process.env.CHROME_CHANNEL,
    args: ["--enable-unsafe-swiftshader"],
  });
  try {
    const page = await browser.newPage({ reducedMotion: "no-preference" });
    const errors = [];
    page.on("pageerror", e => errors.push(e.message));
    page.on("response", r => {
      if (r.url().includes("/auth/") && r.status() >= 400) errors.push(r.url());
    });
    await page.goto(base + "/login");
    const controls = page.getByRole("group", { name: "Detection animations" });
    for (const name of ["Image", "Video", "Audio", "Text"]) {
      const button = controls.getByRole("button", { name, exact: true });
      await button.click();
      await page.waitForFunction(el => el.getAttribute("aria-pressed") === "true", await button.elementHandle());
      const shot = () => page.screenshot({ clip: { x: 100, y: 130, width: 480, height: 340 } });
      const first = await shot();
      await page.waitForTimeout(500);
      assert(!first.equals(await shot()), name + " animation did not change");
    }
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(base + "/register");
    await page.getByRole("heading", {name: /create account/i}).first().waitFor();
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
