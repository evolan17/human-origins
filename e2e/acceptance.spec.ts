import { execFileSync } from "node:child_process";
import { test, expect } from "@playwright/test";
import { randomUUID } from "node:crypto";

test.beforeAll(() => {
  if (
    process.env.E2E_PROVIDER !== "test" ||
    process.env.E2E_ORIGIN !== "http://localhost:18080"
  )
    throw Error("Requires isolated acceptance environment");
});
test("管理员录入独立史料，校验证据，预览并发布新档案", async ({ page }) => {
  const email = randomUUID() + "@example.org",
    password = randomUUID();
  execFileSync(
    "docker",
    [
      "compose",
      "-p",
      "origins-qa",
      "-f",
      "compose.yaml",
      "-f",
      "infra/acceptance.yaml",
      "exec",
      "-T",
      "api",
      "python",
      "-c",
      'import json,sys,os;from app.bootstrap import create;assert os.environ["APP_ENV"]=="test";create(**json.load(sys.stdin))',
    ],
    { input: JSON.stringify({ email, password }) },
  );
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/admin/");
  await page.getByLabel("邮箱").fill(email);
  await page.getByLabel("密码").fill(password);
  await page.getByText("管理员登录").click();
  await page.getByText("运营与模型").click();
  await expect(page.getByText(email)).toBeVisible();
  await page.getByLabel(/输出上限/).fill("512");
  await page.getByText("保存模型配置").click();
  await expect(page.getByText("后台配置")).toBeVisible();
  await page.reload();
  await expect(page.getByLabel(/输出上限/)).toHaveValue("512");
  await page.getByText("恢复部署默认值").click();
  await expect(page.getByText("部署默认值", { exact: true })).toBeVisible();
  await page.getByText("专题管理").click();
  await page
    .getByRole("row")
    .filter({ hasText: "北宋笔下的山水" })
    .getByRole("button", { name: /编\s*排/ })
    .click();
  await page.getByText("预览关系").click();
  await expect(page.getByText("关系预览 · 北宋笔下的山水")).toBeVisible();
  await page.keyboard.press("Escape");
  await page.getByText("史料库").click();
  await page.getByText("录入史料").click();
  const slug = "qa-" + randomUUID().slice(0, 8);
  const name = "验收" + slug;
  const field = (label: string) =>
    page.getByLabel(label, { exact: true }).last();
  await field("标题").fill(name);
  await field("作者").fill("测试");
  await field("文本版本").fill("测试版");
  await field("已核对的出处链接").fill("https://example.org/");
  await field("原始纪年").fill("测试");
  await field("取得日期").fill("2026-12-13");
  await page.getByRole("switch").click();
  await field("许可说明").fill("仅用于测试");
  await field("段落定位").fill("测试章");
  await field("原文").fill("这是验收测试材料");
  await page.getByText("保存新版本").click();
  await expect(
    page.locator("table").getByText(name, { exact: false }).first(),
  ).toBeVisible();
  await page.getByText("人物与证据").click();
  await page.getByText("新增人物").click();
  await page.getByLabel(/^人物标识/).fill(slug);
  await field("姓名").fill(name);
  await field("时期").fill("验收");
  await field("身份").fill("验收");
  await field("简传").fill("独立测试环境");
  await field("资料覆盖说明").fill("仅验收");
  await field("阶段名").fill("第一阶段");
  await field("截止年份").fill("1");
  await field("说明").fill("测试");
  await page.getByText("保存草稿").click();
  await page.getByText("新增主张").click();
  await field("事实主张").fill("验收主张");
  await page.getByText("保存草稿").click();
  await expect(page.getByText("验收主张", { exact: false })).toBeVisible();
  const api = "/api/v1/persons/" + slug;
  expect((await page.request.get(api)).status()).toBe(404);
  await page.getByText("预览与发布").click();
  await page.getByText("确认发布").click();
  await expect(page.getByText(/已核实主张须关联/)).toBeVisible();
  await page.getByText("主张与证据").click();
  await page.getByText("编辑证据与时间").click();
  await page.getByText("添加证据").click();
  await field("关联原文").click();
  await page
    .locator(".ant-select-item-option")
    .filter({ hasText: name })
    .first()
    .click();
  await field("关系").click();
  await page
    .locator(".ant-select-item-option")
    .filter({ hasText: "支持" })
    .click();
  await page.getByText("保存草稿").click();
  await expect(page.getByText(/已关联 1 条证据/)).toBeVisible();
  await page.getByText("预览与发布").click();
  await field("审核备注").fill("证据已核对");
  await page.getByText("确认发布").click();
  await expect(page.getByText(/v1 · 已发布/).first()).toBeVisible();
  await expect
    .poll(async () => (await page.request.get(api)).status())
    .toBe(200);
  await page.goto("/people/" + slug);
  await expect(page.getByText("验收主张")).toBeVisible();
  await page.locator(".proof").first().click();
  await expect(page.locator(".excerpt:target")).toContainText("验收测试材料");
  expect(errors).toEqual([]);
});

test("流中停止与超时重试", async ({ page }) => {
  await page.goto("/auth?next=/people/su-shi");
  await page.getByText(/还没有账号/).click();
  await page.getByLabel("邮箱").fill(randomUUID() + "@example.org");
  await page.getByLabel("密码").fill(randomUUID());
  await page.getByText("注册并登录").click();
  await page.getByText("与苏轼对话").click();
  await expect(page.locator(".topline")).toContainText("已连接");
  const ask = async (text: string) => {
    await page.getByLabel("输入问题").fill(text);
    await page.getByRole("button", { name: "发送" }).click();
  };
  await ask("沙湖遇雨 停止");
  await expect(page.locator(".simulation")).toBeVisible();
  await page.getByRole("button", { name: "停止" }).click();
  await expect(page.locator(".warning")).toContainText("已停止");
  await ask("超时");
  await expect(page.locator(".warning").last()).toContainText("超时", {
    timeout: 9000,
  });
  await page.getByText("重试").last().click();
  await expect(page.locator(".warning")).toHaveCount(3, { timeout: 9000 });
  await page.reload();
  await expect(page.locator(".warning")).toHaveCount(3);
});
test("浏览器断流后仅恢复原任务", async ({ page }) => {
  let disconnected = false;
  const sent: string[] = [];
  await page.routeWebSocket("**/api/v1/realtime", (socket) => {
    const server = socket.connectToServer();
    socket.onMessage((msg) => {
      sent.push(JSON.parse(String(msg)).type);
      server.send(msg);
    });
    server.onMessage((msg) => {
      if (!disconnected && JSON.parse(String(msg)).type === "message.block") {
        disconnected = true;
        void socket.close({ code: 4000, reason: "test interruption" });
        void server.close();
      } else socket.send(msg);
    });
  });
  await page.goto("/auth?next=/people/su-shi");
  await page.getByText(/还没有账号/).click();
  await page.getByLabel("邮箱").fill(randomUUID() + "@example.org");
  await page.getByLabel("密码").fill(randomUUID());
  await page.getByText("注册并登录").click();
  await page.getByText("与苏轼对话").click();
  await expect(page.locator(".topline")).toContainText("已连接");
  await page.getByLabel("输入问题").fill("沙湖遇雨 重连");
  await page.getByRole("button", { name: "发送" }).click();
  await expect(page.locator(".quote")).toContainText("三月七日", {
    timeout: 12000,
  });
  expect(disconnected).toBeTruthy();
  expect(sent.filter((t) => t === "message.send")).toHaveLength(1);
  expect(sent).toContain("run.resume");
  await page.reload();
  await expect(page.locator(".user")).toHaveCount(1);
  await expect(page.locator(".simulation")).toHaveCount(1);
});
