// Run this against a local Studio with Playwright installed for testing.
const assert = require("node:assert/strict");
const { chromium, firefox, webkit } = require("playwright");

async function main() {
  const root = new URL(process.argv[2]);
  assert.equal(root.protocol, "http:");
  assert.equal(root.hostname, "127.0.0.1");
  const engine = process.env.STUDIO_BROWSER || "chromium";
  const type = { chromium, firefox, webkit }[engine];
  assert.ok([chromium, firefox, webkit].includes(type), "Unsupported STUDIO_BROWSER");
  const browser = await type.launch(type === chromium ? { executablePath: process.env.CHROMIUM_PATH } : {});
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(60000);
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    await page.route("**/*", route =>
      new URL(route.request().url()).origin === root.origin ? route.continue() : route.abort());
    await page.goto(root.href, { waitUntil: "domcontentloaded" });
    await page.waitForFunction(() => [...document.images].some(i => i.complete && i.naturalWidth > 0));
    for (const width of [1280, 900, 800, 768, 420, 390, 360, 320]) {
      await page.setViewportSize({ width, height: 760 });
      await page.waitForFunction(w => innerWidth === w, width);
      await page.evaluate(() => new Promise(resolve =>
        requestAnimationFrame(() => requestAnimationFrame(resolve))));
      const view = await page.evaluate(() => {
        const fields = [...document.querySelectorAll("input:not([type=hidden]),textarea,select")];
        const missing = fields.filter(el => {
          const named = [...el.labels].some(label =>
            label.control === el && label.textContent.trim() !== "");
          return !named && !el.getAttribute("aria-label")?.trim();
        });
        const controls = [...fields, ...document.querySelectorAll("button, a[href]")];
        const outside = controls.filter(el => {
          const r = el.getBoundingClientRect();
          return r.width > 0 && (r.left < -2 || r.right > innerWidth + 2);
        });
        return {
          pageWidth: document.documentElement.scrollWidth,
          preview: Math.max(...[...document.images].map(i => i.clientWidth)),
          count: fields.length,
          unlabeled: missing.map(el => el.id),
          outside: outside.map(el => el.id || el.textContent.trim()),
        };
      });
      assert.ok(view.count > 0);
      assert.deepEqual(view.unlabeled, [], "Fields need an accessible name");
      assert.deepEqual(view.outside, [], "Controls must fit at " + width + " px");
      assert.equal(view.pageWidth, width);
      assert.ok(view.preview >= Math.min(200, width * 0.6), JSON.stringify(view));
    }
    const zoom = page.locator("#actual");
    await zoom.click();
    const stage = page.locator("#stage");
    assert.ok(await stage.evaluate(el => el.clientWidth < el.scrollWidth));
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 320);
    await zoom.click();
    assert.ok(await stage.evaluate(el => el.clientWidth === el.scrollWidth));
    const items = page.locator("#items_json");
    const valid = await items.inputValue();
    const preview = page.getByRole("button", { name: "Render Preview" });
    const save = page.getByRole("button", { name: "Export PNG" });
    let requests = 0;
    page.on("request", request => { if (request.method() === "POST") requests++; });
    await items.fill("[bad");
    await preview.click();
    await page.locator("#status").getByText(/JSON array/).waitFor();
    await save.click();
    await page.locator("#status").getByText(/Export failed/).waitFor();
    assert.equal(requests, 0);
    assert.equal(await page.locator("#preview_img").getAttribute("src"), null);
    await items.fill(valid);
    await page.locator("#speed").fill("0");
    await page.route("**/api/preview", route => route.abort(), {times: 1});
    await preview.click();
    await page.getByText(/Preview unavailable/).waitFor();
    const request = page.waitForRequest("**/api/preview");
    await preview.click();
    assert.equal((await request).postDataJSON().scroll_speed, 0);
    await page.waitForFunction(() => document.getElementById("preview_img").naturalWidth === 1920);
    const download = page.waitForEvent("download");
    await save.click();
    const file = await download;
    assert.equal(await file.failure(), null);
    const bytes = require("node:fs").readFileSync(await file.path());
    assert.equal(bytes.toString("hex", 0, 8), "89504e470d0a1a0a");
    assert.equal(bytes.readUInt32BE(16), 1920);
    assert.deepEqual(errors, []);
    console.log("Studio passed at eight widths");
  } finally {
    await browser.close();
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
