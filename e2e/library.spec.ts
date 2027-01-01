import { test, expect } from "@playwright/test";
import { randomUUID } from "node:crypto";

for (const width of [360, 768, 1280])
  test("馆藏探索与双语阅读 " + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));
    const check = async () =>
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth),
      ).toBeLessThanOrEqual(width);
    await page.goto("/explore");
    await page.getByLabel("检索证据").fill("evolution");
    await page.getByRole("button", { name: "查找" }).click();
    await expect(page.locator(".folio").first()).toContainText("达尔文");
    await page.getByRole("button", { name: "中文 / English" }).click();
    await expect(page.locator(".folio").first()).toContainText("Darwin");
    await check();
    await page.reload();
    await expect(page.locator("h1")).toHaveText("Start with a question");
    await page.getByRole("button", { name: "中文 / English" }).click();
    await page.getByText("人物关系", { exact: true }).click();
    await page.locator(".choices button").filter({ hasText: "苏辙" }).click();
    await expect(page.locator("aside")).toContainText("苏轼");
    await check();
    await page.getByText("作品馆", { exact: true }).click();
    await page.getByLabel("搜索作品").fill("林肯");
    await page.getByRole("button", { name: "检索", exact: true }).click();
    await expect(page.locator(".folio")).toHaveCount(2);
    await expect(page.getByText("《葛底斯堡演说 · 补读》")).toBeVisible();
    await page.getByText("《葛底斯堡演说》").click();
    await expect(
      page.getByRole("button", { name: "朗读" }).first(),
    ).toBeVisible();
    await page.goto("/explore/timeline");
    await page.getByLabel("起始年").fill("1800");
    await page.getByLabel("截止年").fill("1900");
    await page.getByRole("button", { name: "查看", exact: true }).click();
    await expect(
      page.locator("h3").filter({ hasText: "1863 年" }),
    ).toBeVisible();
    await check();
    await page.getByText("历史地图", { exact: true }).click();
    await page
      .getByRole("button", { name: "美国 · 葛底斯堡", exact: true })
      .click();
    await expect(page.locator(".folio")).toContainText("林肯");
    await check();
    await page.goto("/origins");
    await page.getByLabel("溯源主题").fill("风雨");
    await page.getByRole("button", { name: "溯源" }).click();
    await expect(page.locator(".graph")).toContainText("杜甫");
    await check();
    expect(errors).toEqual([]);
  });

test("圆桌依次发言并恢复", async ({ page }) => {
  test.skip(
    process.env.E2E_PROVIDER !== "test" ||
      process.env.E2E_ORIGIN !== "http://localhost:18080",
    "仅限隔离栈",
  );
  await page.goto("/auth?next=/explore/roundtable");
  await page.getByText(/还没有账号/).click();
  await page.getByLabel("邮箱").fill(randomUUID() + "@example.org");
  await page.getByLabel("密码").fill(randomUUID());
  await page.getByText("注册并登录").click();
  await page.getByRole("checkbox", { name: /苏轼/ }).check();
  await page.getByRole("checkbox", { name: /杜甫/ }).check();
  await page.getByText(/创建圆桌 · 2 人/).click();
  await page.getByLabel("圆桌议题").fill("风雨");
  await page.getByRole("button", { name: "依次发言" }).click();
  await expect(
    page.locator("article .proof").filter({ hasText: "茅屋" }).first(),
  ).toBeVisible({ timeout: 15000 });
  await expect(page.getByLabel("圆桌议题")).toBeVisible();
  await page.reload();
  await expect(
    page.locator("article .proof").filter({ hasText: "茅屋" }).first(),
  ).toBeVisible();
  await expect(
    page.locator("article .proof").filter({ hasText: "定风波" }).first(),
  ).toBeVisible();
  await expect(page.getByRole("button", { name: "语音输入" })).toBeVisible();
  await page.addInitScript(() => {
    Object.defineProperty(window, "SpeechRecognition", {
      value: undefined,
      configurable: true,
    });
    Object.defineProperty(window, "webkitSpeechRecognition", {
      value: undefined,
      configurable: true,
    });
    Object.defineProperty(window, "speechSynthesis", {
      value: undefined,
      configurable: true,
    });
  });
  await page.reload();
  await page.getByRole("button", { name: "语音输入" }).click();
  await expect(page.getByText(/不支持听写/)).toBeVisible();
  await page.getByRole("button", { name: "朗读" }).first().click();
  await expect(page.getByText(/检查设备语音包/)).toBeVisible();
  await page.getByLabel("圆桌议题").fill("键盘输入可用");
  await expect(page.getByLabel("圆桌议题")).toHaveValue("键盘输入可用");
});
