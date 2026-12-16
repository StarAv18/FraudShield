import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch({
  executablePath: process.env.CHROME || "/usr/bin/chromium",
});
try {
  const page = await browser.newPage({
    viewport: { width: 1400, height: 990 },
    ignoreHTTPSErrors: process.env.TEST_PROXY === "1",
  });
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.setDefaultTimeout(20000);
  await page.goto(process.argv[2], {
    waitUntil: "domcontentloaded",
    timeout: 90000,
  });
  await page.locator("button.line").first().waitFor();
  await page.getByText("sparkov-4", { exact: true }).first().waitFor();
  const snap = async (name) => {
    if (process.env.CAPTURE)
      await page.screenshot({ path: "../reports/" + name + ".png" });
  };
  const click = (text) => page.getByText(text, { exact: true }).first().click();
  await page.waitForTimeout(1000);
  await snap("overview");
  await click("Payment simulator");
  await page.locator(".form select").nth(1).selectOption("Blue Bottle");
  await page.locator(".form input[type=number]").fill("700");
  await page
    .locator(".form input[type=datetime-local]")
    .fill("2026-01-06T23:00");
  await click("Submit payment");
  await page.getByText("Simulate pass").waitFor();
  await snap("verification");
  await click("Simulate fail");
  await page.getByText(/fail · Verification pending/).waitFor();
  await click("Simulate pass");
  await page.getByText(/pass · Verified/).waitFor();
  await page.keyboard.press("Escape");
  await click("Model lab");
  await click("Compare models");
  await page.getByText(/Raw outputs/).waitFor();
  await snap("comparison");
  for (const width of [1400, 390]) {
    await page.setViewportSize({ width, height: 900 });
    for (let i = 0; i < 10; i++) {
      await page.locator("nav button").nth(i).click();
      await page.waitForTimeout(180);
      const overflow = await page.evaluate(
        () => document.body.scrollWidth - innerWidth,
      );
      if (overflow > 1) console.log("overflow", width, i, overflow);
      assert(overflow <= 1);
    }
  }
  assert.deepEqual(errors, []);
  console.log(
    "Checkout → verification fail/pass → preview → 10 tabs on desktop and mobile passed",
  );
} finally {
  await browser.close();
}
