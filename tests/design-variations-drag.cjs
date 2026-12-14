// Run with Playwright available against the local example preview.
// node tests/design-variations-drag.cjs http://127.0.0.1:8787/
const assert = require("node:assert/strict");
const { test } = require("node:test");
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || "playwright");

test("Shift-drag from the margin annotates the intersected frame without panning", async t => {
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH });
  t.after(() => browser.close());
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto(process.argv[2]);
  const frame = page.locator('iframe[title="Classic"]');
  const before = await frame.boundingBox();
  await page.keyboard.down("Shift");
  await page.mouse.move(before.x - 12, before.y + 15);
  await page.mouse.down();
  await page.mouse.move(before.x + 108, before.y + 165, { steps: 4 });
  await page.keyboard.up("Shift");
  await page.mouse.up();

  assert.deepEqual(await frame.boundingBox(), before);
  const dialog = page.getByRole("dialog");
  assert.match(await dialog.innerText(), /Classic/);
  assert.ok(await dialog.getByRole("textbox", { name: "Region" }).isVisible());
  const area = await page.locator(".outline").boundingBox();
  assert.ok(Math.abs(area.x - before.x) < 1);
  assert.ok(Math.abs(area.width - 108) < 1);
});
