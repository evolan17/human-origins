import { test, expect, Page } from "@playwright/test";
import { randomUUID } from "node:crypto";
const testProvider = process.env.E2E_PROVIDER === "test";
async function login(
  page: Page,
  email: string,
  password: string,
  register = false,
) {
  await page.goto("/auth?next=/people/su-shi");
  if (register) await page.getByText(/还没有账号/).click();
  await page.getByLabel("邮箱").fill(email);
  await page.getByLabel("密码").fill(password);
  await page.locator(".sheet .btn").click();
  await expect(page.locator("h1")).toHaveText("苏轼");
}
for (const width of [1280, 768, 360])
  test("阶段对话和重新登录 " + width, async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.setViewportSize({ width, height: 840 });
    const email = randomUUID() + "@example.org",
      password = randomUUID();
    await login(page, email, password, true);
    await page.getByText("与苏轼对话").click();
    await expect(page.locator(".topline")).toContainText("已连接");
    await expect(page.locator(".topline")).toContainText("1083");
    await page.getByLabel("输入问题").fill("沙湖遇雨的经历");
    await page.getByRole("button", { name: "发送" }).click();
    if (testProvider) {
      await expect(page.locator(".simulation")).toBeVisible();
      await page
        .locator(".quote")
        .getByRole("button", { name: /小序 · 首句/ })
        .click();
      await expect(page.locator(".citation")).toContainText("沙湖");
      if (width < 981) await page.getByLabel("关闭史料").click();
    } else {
      await expect(page.locator(".warning")).toContainText("模型未配置", {
        timeout: 16000,
      });
    }
    await page.screenshot({ path: ".local/chat" + width + ".png" });
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBe(width);
    await page.reload();
    await expect(page.locator(".user")).toContainText("沙湖遇雨的经历");
    if (width < 981) {
      await page.getByLabel("史料观察员").click();
      await expect(page.locator(".right")).toBeVisible();
      await page.getByText("小序 · 首句", { exact: true }).last().click();
      await expect(page.locator(".citation")).toContainText("三月七日");
      await page.getByLabel("关闭史料").click();
      await page.getByLabel("人物档案").click();
    }
    await page.locator(".stage select").selectOption({ label: "1081 年" });
    await page.getByText("开启新会话").click();
    await expect(page.locator(".topline")).toContainText("1081");
    await expect(page.locator(".user")).toHaveCount(0);
    await page.goto("/me");
    await expect(page.locator(".history .row a")).toHaveCount(2);
    await page.getByText("退出登录").click();
    await page.waitForURL("**/");
    await login(page, email, password);
    await page.goto("/me");
    await page.getByText(/1083/).click();
    await expect(page.locator(".user")).toContainText("沙湖遇雨");
    await page.goto("/me");
    page.on("dialog", (d) => d.accept());
    await page.getByLabel("删除会话").last().click();
    await expect(page.locator(".history .row a")).toHaveCount(1);
    await page.reload();
    await expect(page.locator(".history .row a")).toHaveCount(1);
    expect(errors).toEqual([]);
  });
