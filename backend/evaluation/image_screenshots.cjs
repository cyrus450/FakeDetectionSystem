// Optional rendering probe. Only image bytes from the local pilot enter Chrome.
const fs = require("node:fs");
const { chromium } = require("playwright-core");

async function capture() {
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 640, height: 480 }, offline: true });
    await page.setContent('<body style="margin:0;background:#202020"><img style="width:100%;height:100%;object-fit:contain">');
    for (const [source, destination] of JSON.parse(fs.readFileSync(0, "utf8"))) {
      const bytes = fs.readFileSync(source).toString("base64");
      await page.locator("img").evaluate(async (img, data) => {
        img.src = "data:image/" + data.mime + ";base64," + data.bytes;
        await img.decode();
      }, { bytes, mime: source.endsWith(".png") ? "png" : "jpeg" });
      await page.screenshot({path: destination});
    }
    console.log(browser.version());
  } finally {
    await browser.close();
  }
}

capture().catch(error => { console.error(error); process.exitCode = 1; });
