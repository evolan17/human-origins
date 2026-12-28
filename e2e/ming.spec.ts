import { test, expect } from "@playwright/test";

test("未定年的作品单列，生平首条显示幼时经历", async ({ page }) => {
  await page.goto("/people/han-yu");
  await expect(page.locator(".moment").first()).toContainText("幼时");
  await expect(page.locator(".moment").last()).toContainText("824 年");
  await expect(page.locator(".entry").first()).toContainText("《师说》成篇");
  await expect(page.locator(".stage option")).toHaveCount(4);
});
for (const width of [360, 768, 1280])
  test("明史卷选人、切换人生阶段与对读史料 " + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/ming");
    await expect(page.locator("h1")).toContainText("明史卷");
    await expect(
      page.locator(".mingShelf .portrait:not(.monogram)"),
    ).toHaveCount(5);
    await page.getByRole("link", { name: "戚继光 · 将领" }).click();
    await expect(page.locator("#record h2")).toHaveText("戚继光");
    const stages = page.locator("#record select");
    await expect(stages.locator("option")).toHaveCount(3);
    await stages.selectOption({ index: 0 });
    await expect(page.locator("#record .stage")).toContainText("台州战后");
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(width);
    const entry = page.locator(".moment").filter({ hasText: "横屿" }).first();
    await entry.locator("summary").click();
    await expect(entry.locator("blockquote")).toHaveText("人持草一束");
    await entry.locator(".proof").click();
    await expect(page.locator(".excerpt:target")).toContainText("人持草一束");
  });

test("五卷肖像资源均可解码", async ({ page }) => {
  await page.goto("/people");
  const urls = await page
    .locator(".person .portrait:not(.monogram)")
    .evaluateAll((nodes) =>
      nodes.map((n) => getComputedStyle(n).backgroundImage.split('"')[1]),
    );
  for (const sheet of ["i", "ii", "iii", "iv", "v"]) {
    const matching = urls.filter((u) =>
      u?.endsWith("/portrait-scroll-" + sheet + ".webp"),
    );
    expect(matching).toHaveLength(5);
    expect(
      await page.evaluate(async (src) => {
        const img = new Image();
        img.src = src;
        await img.decode();
        return img.naturalWidth;
      }, matching[0]),
    ).toBeGreaterThan(1000);
  }
});
