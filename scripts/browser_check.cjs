// Run with Playwright installed outside the application dependency tree.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const base = process.env.WEB_URL || "http://127.0.0.1:3000";

// Exercise routing without depending on a database, credentials or model downloads.
async function checkWorkspace(page) {
  let rejectLogin = true;
  const api = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";
  await page.route(api + "/**", route => {
    const path = new URL(route.request().url()).pathname;
    const reply = (status, json) => route.fulfill({ status, json });
    if (path === "/auth/login" && !rejectLogin) return reply(200, { access_token: "test-session" });
    if (path === "/auth/me") {
      if (route.request().headers().authorization !== "Bearer test-session") return reply(401, {});
      return reply(200, { logged_in_user: { id: 1, name: "Demo Analyst" } });
    }
    if (path === "/history/") return reply(200, []);
    if (path === "/dashboard/") return reply(401, { detail: "Session expired" });
    if (path === "/auth/login") return reply(401, { detail: "Invalid credentials" });
    return reply(404, {});
  });

  await page.goto(base + "/upload/video");
  await page.waitForURL(url => url.pathname === "/login" && url.searchParams.get("next") === "/upload/video");
  await page.getByPlaceholder("Enter your email").fill("demo@example.com");
  await page.getByPlaceholder("Enter your password").fill("test-only");
  const submit = page.getByRole("button", { name: "Sign In", exact: true });
  await submit.click();
  await page.getByRole("alert").filter({ hasText: "Invalid credentials" }).waitFor();
  assert.equal(new URL(page.url()).searchParams.get("next"), "/upload/video");
  rejectLogin = false;
  await submit.click();
  await page.waitForURL(base + "/upload/video");
  await page.locator('img[src="/auth/cinema.webp"]').first().evaluate(async img => {
    await img.decode();
    if (img.loading !== "eager") throw new Error("Video artwork should load eagerly");
  });
  assert.equal(await page.evaluate(() => document.documentElement.dataset.scrollBehavior), "smooth");
  assert.equal(await page.evaluate(() => getComputedStyle(document.documentElement).scrollBehavior), "smooth");

  const documents = [];
  page.on("request", r => { if (r.resourceType() === "document") documents.push(r.url()); });
  await page.locator('nav a[href="/dashboard"]').first().click();
  await page.waitForURL(base + "/login");
  await page.getByPlaceholder("Enter your email").waitFor();
  assert.equal(await page.evaluate(() => localStorage.getItem("access_token")), null);
  assert.deepEqual(documents, [], "Session expiry should use client-side navigation");

  // A stored session can also expire before the workspace first renders.
  await page.evaluate(() => localStorage.setItem("access_token", "expired-session"));
  await page.goto(base + "/upload/video");
  await page.waitForURL(base + "/login");
  assert.equal(await page.evaluate(() => localStorage.getItem("access_token")), null);
}

(async () => {
  const browser = await chromium.launch({
    channel: process.env.CHROME_CHANNEL,
    args: ["--enable-unsafe-swiftshader"],
  });
  try {
    const page = await browser.newPage({ reducedMotion: "no-preference" });
    const errors = [];
    page.on("pageerror", e => errors.push(e.message));
    page.on("console", message => {
      if (message.type() === "warning" && /scroll-behavior|Largest Contentful Paint/i.test(message.text())) {
        errors.push(message.text());
      }
    });
    page.on("response", r => {
      if (r.url().startsWith(base + "/auth/") && r.status() >= 400) errors.push(r.url());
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
    await page.setViewportSize({ width: 1280, height: 800 });
    await checkWorkspace(page);
    await page.setViewportSize({ width: 390, height: 844 });
    await page.route("**/auth/forgot-password", route =>
      route.fulfill({ status: 202, json: { delivery: "email" } }));
    await page.route("**/auth/reset-password", route =>
      route.fulfill({ json: { status: "success" } }));
    await page.getByRole("link", { name: "Forgot password?" }).click();
    await page.waitForURL(base + "/forgot-password");
    await page.getByPlaceholder("Enter your email").fill("demo@example.com");
    await page.getByRole("button", { name: "Continue", exact: true }).click();
    await page.getByText(/check your inbox/).waitFor();
    assert.equal(await page.getByText(/terminal|backend.recovery_code/).count(), 0);
    await page.getByPlaceholder("Paste your code").fill("a".repeat(32));
    await page.getByPlaceholder("At least 12 characters").fill("test-only-password");
    await page.getByPlaceholder("Repeat your new password").fill("test-only-password");
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await page.getByRole("button", { name: "Reset password", exact: true }).click();
    await page.getByRole("heading", { name: "Password updated" }).waitFor();
    await page.getByRole("link", { name: "Sign in" }).click();
    await page.waitForURL(base + "/login");
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
