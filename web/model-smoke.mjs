import { chromium } from "playwright";
import { zipSync, strToU8 } from "fflate";
import assert from "node:assert/strict";
const file = (start, size) => {
  let text =
    "trans_num,trans_date_trans_time,amt,category,cc_num,lat,long,merch_lat,merch_long,is_fraud\r\n";
  for (let i = start; i < start + size; i++) {
    const date = new Date(1600000000000 + Math.floor(i / 2) * 60000)
      .toISOString()
      .slice(0, 19)
      .replace("T", " ");
    text += `id${i},${date},${i % 17 ? 22 : 1000},"home, shopping",${i % 23},40,-74,41,-75,${i % 17 ? 0 : 1}\r\n`;
  }
  const lines = text.trimEnd().split("\r\n");
  if (start === 0) [lines[10], lines[30]] = [lines[30], lines[10]];
  return strToU8(lines.join("\r\n") + "\r\n");
};
const browser = await chromium.launch({
  executablePath: process.env.CHROME || "/usr/bin/chromium",
  args: ["--no-sandbox"],
});
try {
  const page = await browser.newPage();
  page.on("pageerror", console.error);
  page.on("console", (msg) => {
    if (msg.type() === "error") console.error(msg.text());
  });
  await page.goto(process.argv[2]);
  await page.getByText("Model lab", { exact: true }).click();
  const amount = page.locator(".hosted input[name=amount]");
  if (await amount.count()) {
    assert.equal(
      await amount.evaluate((el) => getComputedStyle(el).opacity),
      "1",
    );
    assert.equal(await page.locator("[name=engine]").inputValue(), "history");
    await page.locator("[name=engine]").selectOption("default");
    assert.equal(await page.locator("[name=previous]").count(), 0);
    await page.locator("[name=engine]").selectOption("history");
    assert.equal(await page.locator("[name=previous]").count(), 1);
  }
  const input = page.locator("input[type=file]");
  const choose = async (start) =>
    input.setInputFiles({
      name: "dataset.zip",
      mimeType: "application/zip",
      buffer: Buffer.from(
        zipSync({
          "fraudTest.csv": file(start, 1000),
          "fraudTrain.csv": file(0, 5000),
        }),
      ),
    });
  await choose(5000);
  const status = page.getByRole("status");
  await page
    .getByText("Evaluation complete", { exact: true })
    .waitFor({ timeout: 20000 })
    .catch(async (e) => {
      console.error(await status.innerText());
      throw e;
    });
  const download = page.waitForEvent("download");
  await page.getByText("Download report").click();
  const report = JSON.parse(
    await (await download).createReadStream().then(async (s) => {
      let t = "";
      for await (const c of s) t += c;
      return t;
    }),
  );
  assert.equal(report.tp + report.tn + report.fp + report.fn, 1000);
  assert(report.recall > 0.95 && report.precision > 0.95);
  await choose(4990);
  await status
    .filter({ hasText: /strictly separated/ })
    .waitFor({ timeout: 6000 })
    .catch(async (e) => {
      console.error(await status.innerText());
      throw e;
    });
  console.log("Model lab passed synthetic ZIP, report, and overlap rejection");
} finally {
  await browser.close();
}
