import { test, expect } from "@playwright/test";
import { randomUUID } from "node:crypto";

for (const width of [1280, 768, 360])
  test("查阅人物、原文和专题 " + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 880 });
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));
    async function check() {
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth),
      ).toBeLessThanOrEqual(width);
    }
    await page.goto("/");
    await check();
    await page.screenshot({ path: ".local/home" + width + ".png" });
    await page.getByLabel("搜索人物").fill("苏軾");
    await page.getByRole("button", { name: "搜索" }).click();
    await expect(page.locator(".person")).toHaveCount(1);
    await page.getByRole("link", { name: "词人", exact: true }).click();
    await page.locator(".person").first().click();
    await expect(page.locator("h1")).toHaveText("苏轼");
    await check();
    await page.locator(".proof").first().click();
    await expect(page.locator(".excerpt:target")).toContainText("沙湖");
    await check();
    await page.goto("/origins");
    await check();
    await page.getByText("北宋笔下的山水").click();
    await page.locator(".graph button").filter({ hasText: "王安石" }).click();
    await expect(page.locator(".entry").first()).toContainText("持火入洞");
    await check();
    await page.goto("/people?q=岳陽樓記");
    await expect(page.locator(".person h3")).toHaveText("范仲淹");
    await page.goto("/origins/printing");
    await page.getByRole("button", { name: /06/ }).click();
    await expect(page.locator(".entry").first()).toBeVisible();
    await page.locator(".graph button").nth(4).click();
    await page.getByText(/查看人物档案/).click();
    await expect(page.getByText("家庭与童年经历")).toBeVisible();
    await check();
    await page.goto("/admin/sources");
    await expect(page.getByText(/管理员登录|管 理 员 登 录/)).toBeVisible();
    expect(errors).toEqual([]);
  });
test("登录回跳与收藏持久化", async ({ page }) => {
  await page.goto("/people/li-qingzhao");
  await page.getByText("收藏", { exact: true }).click();
  await page.getByText(/还没有账号/).click();
  await page.getByLabel("邮箱").fill(randomUUID() + "@example.org");
  await page.getByLabel("密码").fill(randomUUID());
  await page.getByRole("button", { name: "注册并登录" }).click();
  await expect(page.locator("h1")).toHaveText("李清照");
  await page.getByText("收藏", { exact: true }).click();
  await expect(page.getByText("取消收藏")).toBeVisible();
  await page.goto("/me");
  await page.locator(".person").click();
  await page.getByText("取消收藏").click();
  await expect(page.getByText("收藏", { exact: true })).toBeVisible();
  await page.goto("/me");
  await expect(page.getByText("去人物馆收藏", { exact: false })).toBeVisible();
  await page.getByText("退出登录").click();
  await expect(page.getByText("登录", { exact: true })).toBeVisible();
});

for (const width of [390, 1280]) {
  test("首页赏画、人物翻页与对话阶段 " + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 850 });
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto("/");
    await page.getByRole("button", { name: "赏画", exact: true }).click();
    await expect(page.getByRole("dialog", { name: "赏画" })).toBeVisible();
    await page.keyboard.press("Escape");
    const first = page.locator(".person").first();
    await expect(first).toBeInViewport({ ratio: 0.95 });
    await page.getByRole("button", { name: "下一组人物" }).click();
    await expect(first).not.toBeInViewport();
    await page.getByRole("button", { name: "上一组人物" }).click();
    await expect(first).toBeInViewport({ ratio: 0.95 });
    await page.getByRole("button", { name: "选择苏轼的对话阶段" }).click();
    const dialog = page.getByRole("dialog", { name: "选择苏轼的对话阶段" });
    const stage = dialog.getByRole("combobox");
    await stage.selectOption({ index: 0 });
    const id = await stage.inputValue();
    await dialog.getByRole("button", { name: "与苏轼对话" }).click();
    await page.waitForURL("**/auth?next=*");
    expect(new URL(page.url()).searchParams.get("next")).toBe(
      "/people/su-shi?stage=" + id,
    );
    await page.getByText(/还没有账号/).click();
    await page.getByLabel("邮箱").fill(randomUUID() + "@example.org");
    await page.getByLabel("密码").fill(randomUUID());
    await page.getByRole("button", { name: "注册并登录" }).click();
    await expect(page.locator("h1")).toHaveText("苏轼");
    await expect(page.getByRole("combobox")).toHaveValue(id);
  });
}
