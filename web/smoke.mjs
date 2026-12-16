import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch({
  executablePath: process.env.CHROME || "/usr/bin/chromium",
  args: ["--no-sandbox"],
});
try {
  const page = await browser.newPage({
    viewport: { width: 1320, height: 960 },
    recordVideo: process.env.RECORD ? { dir: "/tmp/walk" } : undefined,
  });
  page.setDefaultTimeout(9000);
  page.on("pageerror", console.error);
  const click = (text) => page.getByText(text, { exact: true }).first().click();
  await page.goto(process.argv[2]);
  await page.waitForSelector("button.line");
  await page.waitForTimeout(1200);
  assert.equal(await page.locator("button.line").count(), 6);
  await page.screenshot({ path: "/tmp/dashboard.png" });
  await click("New transaction");
  await click("Submit payment");
  await page.waitForSelector("aside");
  if (await page.locator("[name=key]").count())
    await page.fill("[name=key]", process.env.ANALYST_KEY);
  await page.fill("[name=note]", "Verified with demo customer");
  await page.locator("aside form button").click();
  await page.getByText(/Verified with demo customer/).waitFor();
  await page.keyboard.press("Escape");
  await click("Retry last ID");
  await page.waitForSelector("aside");
  await page.reload();
  await page.waitForSelector("button.line");
  assert.equal(await page.locator("button.line").count(), 7);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.waitForTimeout(500);
  assert(await page.evaluate(() => document.body.scrollWidth <= 390));
  await click("Business impact");
  await page.locator("[type=range]").first().press("ArrowLeft");
  await page.close();
  console.log("Checkout, review, retry, refresh, mobile and lab passed");
} finally {
  await browser.close();
}
