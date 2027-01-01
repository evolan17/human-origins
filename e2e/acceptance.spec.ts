import { execFileSync } from "node:child_process";
import { test, expect, Page } from "@playwright/test";
import { randomUUID } from "node:crypto";

test.beforeAll(() => {
  if (
    process.env.E2E_PROVIDER !== "test" ||
    process.env.E2E_ORIGIN !== "http://localhost:18080"
  )
    throw Error("Requires isolated acceptance environment");
});
async function adminLogin(page: Page) {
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
  await page.goto("/admin/");
  await page.getByLabel("邮箱").fill(email);
  await page.getByLabel("密码").fill(password);
  await page.getByText("管理员登录").click();
  await expect(page.getByText("采集与导入")).toBeVisible();
  return email;
}

test("达尔文身后问题、观点与译文、历史恢复、研读签到", async ({ page }) => {
  await page.addInitScript(() => {
    const reader = Object.assign(new EventTarget(), {
      getVoices: () => [],
      cancel: () => {},
      speak: () => {},
    });
    Object.defineProperty(window, "speechSynthesis", {
      value: reader,
      configurable: true,
    });
  });
  await page.goto("/auth?next=/people/charles-darwin");
  await page.getByText(/还没有账号/).click();
  await page.getByLabel("邮箱").fill(randomUUID() + "@example.org");
  await page.getByLabel("密码").fill(randomUUID());
  await page.getByText("注册并登录").click();
  await page.getByText("与达尔文对话").click();
  await expect(page.locator(".topline")).toContainText("1859");
  const ask = async (text: string) => {
    await page.getByLabel("输入问题").fill(text);
    await page.getByRole("button", { name: "发送", exact: true }).click();
  };
  await ask("你知道你死后社会达尔文主义十分盛行吗");
  await expect(page.locator(".reflection")).toContainText("自然界", {
    timeout: 15000,
  });
  await ask("你的观点有哪些");
  const answer = page
    .locator(".simulation")
    .filter({ hasText: "生存斗争" })
    .last();
  await expect(answer).toContainText("有利的变异", { timeout: 15000 });
  await expect(
    answer.locator("button").filter({ hasText: /第[三四]章/ }),
  ).toHaveCount(2);
  await page.getByText("人物朗读设置").click();
  await page.getByLabel("朗读时显示视频讲解员").check();
  await page.reload();
  await expect(answer).toContainText("依赖");
  await answer.getByRole("button", { name: "朗读", exact: true }).click();
  await expect(answer.locator("video")).toBeVisible();
  await answer.getByRole("button", { name: "停止朗读" }).click();
  await expect(answer.locator("video")).toHaveCount(0);
  await answer.getByRole("button", { name: "翻译", exact: true }).click();
  await answer.getByRole("button", { name: "生成译文" }).click();
  await expect(answer).toContainText("Test translation", { timeout: 14000 });
  await page.getByText("跨会话偏好").click();
  await page.getByLabel("对话偏好").fill("多从作品举例");
  await page.getByText("保存偏好").click();
  await expect(page.getByText("已保存，下轮对话起生效")).toBeVisible();
  const downloaded = page.waitForEvent("download");
  await page.getByRole("button", { name: "导出对话" }).click();
  expect((await downloaded).suggestedFilename()).toContain("对话.txt");
  await page.goto("/me");
  await page.locator("summary").filter({ hasText: "对话偏好" }).click();
  await expect(page.getByText("多从作品举例")).toBeVisible();
  await page.getByRole("button", { name: "忘记偏好" }).click();
  await expect(page.getByText("多从作品举例")).toHaveCount(0);
  await page.getByRole("button", { name: "每日签到" }).click();
  await expect(page.getByText("今日已签到")).toBeDisabled();
  await page.reload();
  await expect(page.getByText("今日已签到")).toBeDisabled();
  await expect(page.getByText(/前往 Stripe/)).toHaveCount(0);
});
test("明史卷年表、十六帝与郑和航路", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 850 });
  await page.goto("/volumes/ming");
  await expect(page.locator("article.moment")).toHaveCount(32);
  await page.getByLabel("查找事件").fill("1405");
  await page.getByText("筛选年表 →").click();
  await expect(page.locator("article.moment").first()).toContainText("1405");
  await page.getByRole("link", { name: "帝王世系" }).click();
  await expect(page.locator(".reigns li")).toHaveCount(17);
  await expect(
    page.locator(".reigns li").filter({ hasText: "朱祁镇" }),
  ).toHaveCount(2);
  await page.goto("/ming/atlas");
  await expect(page.getByLabel("行程时间")).toHaveAttribute("max", "8");
  expect(
    await page.evaluate(() => document.body.scrollWidth <= window.innerWidth),
  ).toBeTruthy();
});
test("编研工作台加载现行版并切换素材与对账", async ({ page }) => {
  await adminLogin(page);
  await page.getByText("分卷工作台").click();
  await expect(page.getByText("保存并送审")).toBeVisible();
  await page.getByRole("tab", { name: "地点与路线" }).click();
  await expect(page.getByText("新增路线")).toBeVisible();
  await page.getByRole("tab", { name: "肖像素材库" }).click();
  await page.getByRole("tab", { name: "支付核对" }).click();
  await expect(page.getByText(/核对已入账款项/)).toBeVisible();
});
test("窄屏图谱检索与行程播放", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 850 });
  await page.goto("/explore/relations");
  await page.getByLabel("图谱检索").fill("达尔文");
  await page.getByRole("button", { name: "查找", exact: true }).click();
  await expect(page.locator(".folio").last()).toContainText("达尔文");
  await expect(page.getByRole("button", { name: /物种起源/ })).toHaveCount(5);
  await page.getByRole("button", { name: /主张 2/ }).click();
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(360);
  await page.goto("/explore/atlas");
  await page.getByText("播放行程").first().click();
  await expect(page.getByText(/1832-01-06/)).toBeVisible();
  await page.getByText("暂停", { exact: true }).click();
  await expect(page.getByText(/因防疫未能登陆/)).toBeVisible();
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(360);
});

test("管理员录入独立史料，校验证据，预览并发布新档案", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  const email = await adminLogin(page);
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
  await page.getByRole("tab", { name: "预览与发布" }).click();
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
  await page.getByRole("tab", { name: "人物肖像" }).click();
  const data = await page.evaluate(() => {
    const canvas = document.createElement("canvas");
    canvas.width = 240;
    canvas.height = 300;
    return canvas.toDataURL("image/png").split(",")[1];
  });
  await page.getByLabel("选择肖像").setInputFiles({
    name: "portrait.png",
    mimeType: "image/png",
    buffer: Buffer.from(data, "base64"),
  });
  await page.getByLabel("肖像出处").fill("验收用图");
  await page.getByRole("button", { name: "保存肖像至草稿" }).click();
  await expect(page.getByText("肖像草稿已更新，发布后公开")).toBeVisible();
  await expect(page.getByRole("img", { name: /肖像预览/ }).first()).toHaveCSS(
    "background-image",
    /admin\/portraits/,
  );
  await page.getByRole("tab", { name: "预览与发布" }).click();
  await field("审核备注").fill("证据已核对");
  await page.getByText("确认发布").click();
  await expect(page.getByText(/v1 · 已发布/).first()).toBeVisible();
  await expect
    .poll(async () => (await page.request.get(api)).status())
    .toBe(200);
  await page.goto("/people/" + slug);
  await expect(page.getByText(/验收用图/)).toBeVisible();
  await expect(page.locator(".profile .portrait")).toHaveCSS(
    "background-image",
    /v1\/portraits/,
  );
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

test("文献批量导入、真实 PDF 与 OCR、AI 摘录及人工核准", async ({
  page,
  context,
}) => {
  test.setTimeout(110_000);
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await adminLogin(page);
  await page.getByText("采集与导入").click();
  await expect(page.getByText("本地模型在线")).toBeVisible();
  await page.getByLabel("OCR 识别语言").click();
  await page.getByText("仅英文", { exact: true }).click();
  const printable = await context.newPage();
  await printable.setContent(
    '<div style="padding:30px;width:900px;font:54px Arial">ARCHIVE RECORD 1863</div>',
  );
  const scan = await printable.locator("div").screenshot();
  const pdf = await printable.pdf();
  await printable.setContent(
    '<img width="670" src="data:image/png;base64,' +
      scan.toString("base64") +
      '"/>',
  );
  const scannedPdf = await printable.pdf();
  await printable.close();
  const book = {
    title: "导入校样" + randomUUID().slice(0, 6),
    author: "校对测试",
    original_date: "未定年",
    edition: "验收稿",
    license: "仅限隔离环境",
    url: "https://example.org/qa",
    passages: [{ locator: "首段", content: "用于验证待审稿的正确读取。" }],
  };
  const json = Buffer.from(
    JSON.stringify([book, { ...book, title: "副本校样" }, book]),
  );
  await page.getByLabel("导入史料文件").setInputFiles([
    { name: "batch.json", mimeType: "application/json", buffer: json },
    { name: "text.pdf", mimeType: "application/pdf", buffer: pdf },
    { name: "scan.png", mimeType: "image/png", buffer: scan },
    { name: "scan-copy.pdf", mimeType: "application/pdf", buffer: scannedPdf },
  ]);
  await expect(page.getByText(/跳过 1 份重复稿/)).toBeVisible();
  await expect(
    page.getByRole("row").filter({ hasText: "scan-copy" }),
  ).toBeVisible({ timeout: 50000 });
  const drawer = page.locator(".ant-drawer-content-wrapper").last();
  for (const [title, method] of [
    ["text", "PDF"],
    ["scan-copy", "OCR"],
    ["scan.png", "OCR"],
  ]) {
    const row = page
      .getByRole("row")
      .filter({ hasText: title === "scan.png" ? /scan\s*OCR/ : title });
    await expect(row).toContainText(method);
    await row.getByRole("button", { name: /校\s*订/ }).click();
    await expect(drawer.locator("textarea").first()).toHaveValue(/ARCHIVE/i);
    await page.keyboard.press("Escape");
    await expect(drawer).not.toBeVisible();
  }
  await page
    .getByRole("row")
    .filter({ hasText: book.title })
    .getByRole("button", { name: /校\s*订/ })
    .click();
  await page.getByText("请求摘录").click();
  await page.getByText("确认发送").click();
  await expect(page.getByText("仅保留建议短摘")).toBeVisible({
    timeout: 15000,
  });
  await expect(page.getByText("用于", { exact: true })).toBeVisible();
  await drawer.getByRole("switch").click();
  await drawer.getByRole("checkbox").check();
  await page.getByText("核对并入库").click();
  await expect(page.getByText(/已送入史料库/)).toBeVisible();
  await page.getByText("已入库", { exact: true }).click();
  await expect(
    page.getByRole("row").filter({ hasText: book.title }),
  ).toBeVisible();
  await page.getByText("史料库", { exact: true }).click();
  await expect(page.getByText(new RegExp(book.title))).toBeVisible();
  expect(errors).toEqual([]);
});
