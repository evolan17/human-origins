import { useState, useEffect, useRef, ReactNode } from "react";
import {
  Alert,
  App,
  Button,
  Card,
  Checkbox,
  Drawer,
  Form,
  Input,
  Popconfirm,
  Segmented,
  Select,
  Space,
  Table,
  Tag,
  Typography,
} from "antd";
import { api, Models } from "@origins/api";

const base = "/admin/intake";
type Receipt = Models["Receipt"];
type Detail = Models["Detail"];
type Entry = Models["Entry"];
type IndexInfo = Models["IndexInfo"];
type Picked = { number: number; quote: string; keywords: string[] };
const example = [
  {
    title: "",
    author: "",
    edition: "",
    url: "",
    original_date: "",
    formed_year: null,
    license: "",
    passages: [{ locator: "", content: "" }],
  },
];
const template =
  "data:application/json;charset=utf-8," +
  encodeURIComponent(JSON.stringify(example, null, 2));
const errorText = (e: unknown) =>
  e instanceof Error ? e.message : "操作失败，请稍后重试";
const aiNames: Record<string, string> = {
  ready: "已摘录",
  failed: "摘录失败",
  running: "整理中",
  queued: "已排队",
};

export default function IntakePanel({
  fields,
  refresh,
}: {
  fields: ReactNode;
  refresh: () => Promise<void>;
}) {
  const { message } = App.useApp();
  const [active, change] = useState("pending"),
    [page, turn] = useState(1);
  const [data, list] = useState<Models["IntakePage"]>();
  const [status, index] = useState<IndexInfo>();
  const [detail, view] = useState<Detail>();
  const [busy, work] = useState(false),
    [force, ocr] = useState(false);
  const [log, report] = useState<string[]>([]);
  const [title, entry] = useState("");
  const picker = useRef<HTMLInputElement>(null);
  const [language, setLanguage] = useState("simplified");
  const [currentFile, setFile] = useState("");
  async function load(state = active, n = page) {
    const result = await api<Models["IntakePage"]>(
      base + "?state=" + state + "&page=" + n,
    );
    if (n > 1 && !result.rows.length) {
      turn(n - 1);
      return;
    }
    list(result);
  }
  async function run(task: () => Promise<void>) {
    work(true);
    try {
      await task();
    } catch (e) {
      message.error(errorText(e));
    } finally {
      work(false);
    }
  }
  useEffect(() => {
    void run(() => load());
  }, [page, active]);
  useEffect(() => {
    api<IndexInfo>(base + "/index")
      .then(index)
      .catch((e) => message.error(errorText(e)));
  }, []);
  async function reset() {
    change("pending");
    turn(1);
    await load("pending", 1);
  }
  function summary(name: string, rows: Receipt[]) {
    const dup = rows.filter((r) => r.duplicate).length;
    return (
      name +
      "　新增 " +
      (rows.length - dup) +
      " 份" +
      (dup ? "，跳过 " + dup + " 份重复稿" : "")
    );
  }
  async function upload(files: File[]) {
    if (!files.length) return;
    if (files.length > 10) throw Error("一次最多选择 10 个文件");
    report([]);
    for (const file of files) {
      setFile(file.name);
      let line = "";
      try {
        if (file.name.toLowerCase().endsWith(".json")) {
          if (file.size > 950000) throw Error("JSON 超过 950 KB，请分批导入");
          const items = JSON.parse(await file.text());
          if (!Array.isArray(items) || !items.length || items.length > 20)
            throw Error("JSON 应包含 1 至 20 份文献，请参考模板");
          line = summary(
            file.name,
            await api<Receipt[]>(base + "/batch", "POST", items),
          );
        } else {
          if (file.size > 8 * 1024 * 1024) throw Error("文件超过 8 MiB");
          const row = await api<Receipt>(
            base +
              "/file?name=" +
              encodeURIComponent(file.name) +
              "&force=" +
              force +
              "&language=" +
              language,
            "POST",
            file,
          );
          line = summary(file.name, [row]);
        }
      } catch (e) {
        line = file.name + "　失败　" + errorText(e);
      }
      report((old) => [...old, line]);
    }
    setFile("");
    await reset();
  }
  return (
    <Space orientation="vertical" size="large" style={{ width: "100%" }}>
      <div>
        <Typography.Title level={4} style={{ marginTop: 0 }}>
          史料采集与校订
        </Typography.Title>
        <Typography.Text type="secondary">
          导入稿仅本人可见。核对原文、版本和许可后送入史料库，关联人物主张并发布后读者才能检索。
        </Typography.Text>
      </div>
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit,minmax(min(100%,320px),1fr))",
          gap: 16,
        }}
      >
        <Card
          size="small"
          title="批量文件"
          extra={
            <a href={template} download="史料模板.json">
              下载 JSON 模板
            </a>
          }
        >
          <Space orientation="vertical">
            <Typography.Text type="secondary">
              每次最多 10 个文件。JSON 每份最多 20 篇，PDF 最多 12 页，单个 PDF
              或图片不超过 8 MiB。
            </Typography.Text>
            <Space wrap>
              <Select
                aria-label="OCR 识别语言"
                disabled={busy}
                value={language}
                onChange={setLanguage}
                options={[
                  { value: "simplified", label: "简体中文与英文" },
                  { value: "traditional", label: "繁体中文与英文" },
                  { value: "english", label: "仅英文" },
                ]}
              />
              <Checkbox
                disabled={busy}
                checked={force}
                onChange={(e) => ocr(e.target.checked)}
              >
                整份 PDF 使用 OCR
              </Checkbox>
            </Space>
            <input
              type="file"
              ref={picker}
              hidden
              aria-label="导入史料文件"
              accept=".json,.pdf,.png,.jpeg,.jpg"
              multiple
              disabled={busy}
              style={{ maxWidth: "100%" }}
              onChange={(e) => {
                const files = Array.from(e.target.files || []);
                e.target.value = "";
                void run(() => upload(files));
              }}
            />
            <Space wrap>
              <Button
                type="primary"
                disabled={busy}
                loading={!!currentFile}
                onClick={() => picker.current?.click()}
              >
                选择文件并导入
              </Button>
              {currentFile && (
                <Typography.Text>正在读取 {currentFile}</Typography.Text>
              )}
            </Space>
            <Typography.Text type="secondary">
              无文本层的页面会自动识别。请保留原件并核对字形和标点。更改识别语言后重导，请先丢弃旧待审稿。
            </Typography.Text>
          </Space>
        </Card>
        <Card size="small" title="中文维基文库">
          <Space orientation="vertical" style={{ width: "100%" }}>
            <Typography.Text type="secondary">
              每行填写一个作品页名，每批最多 6
              页。系统逐页提取正文和出处，请核对异文、注释及许可。
            </Typography.Text>
            <Input.TextArea
              value={title}
              autoSize={{ minRows: 2, maxRows: 6 }}
              disabled={busy}
              onChange={(e) => entry(e.target.value)}
              aria-label="文库作品页名"
              placeholder="例如 師說"
            />
            <Button
              loading={busy}
              disabled={!title.trim()}
              onClick={() =>
                run(async () => {
                  const names = [
                    ...new Set(
                      title
                        .split(/\r?\n/)
                        .map((s) => s.trim())
                        .filter(Boolean),
                    ),
                  ];
                  if (names.length > 6 || names.some((s) => s.length > 80))
                    throw Error("请填写至多 6 个页名，每个不超过 80 字");
                  const failed: string[] = [];
                  report([]);
                  for (const name of names) {
                    if (name !== names[0])
                      await new Promise((resolve) => setTimeout(resolve, 1200));
                    try {
                      const row = await api<Receipt>(base + "/wiki", "POST", {
                        title: name,
                      });
                      report((old) => [...old, summary(name, [row])]);
                    } catch (e) {
                      failed.push(name);
                      report((old) => [
                        ...old,
                        name + "　失败　" + errorText(e),
                      ]);
                    }
                  }
                  entry(failed.join("\n"));
                  await reset();
                })
              }
            >
              采集正文
            </Button>
          </Space>
        </Card>
      </div>
      {log.length > 0 && (
        <Alert
          type={log.some((line) => line.includes("失败")) ? "warning" : "info"}
          title={log.map((s, i) => (
            <div key={i}>{s}</div>
          ))}
          closable
        />
      )}
      <Space wrap>
        <Segmented
          value={active}
          disabled={busy}
          onChange={(v) => {
            change(String(v));
            turn(1);
          }}
          options={[
            { label: "待校订", value: "pending" },
            { label: "已入库", value: "approved" },
          ]}
        />
        <Button disabled={busy} onClick={() => run(() => load())}>
          刷新列表
        </Button>
      </Space>
      <Table<Entry>
        loading={busy}
        dataSource={data?.rows}
        rowKey="id"
        scroll={{ x: 670 }}
        size="middle"
        pagination={{
          current: page,
          pageSize: 20,
          total: data?.total,
          showSizeChanger: false,
          onChange: turn,
        }}
        columns={[
          {
            title: "文献",
            render: (_, r) => (
              <>
                {r.title} {r.ai && <Tag>{aiNames[r.ai]}</Tag>}
              </>
            ),
          },
          { title: "来源", render: (_, r) => <Tag>{r.method}</Tag> },
          { title: "片段", dataIndex: "count" },
          {
            title: "取得时间",
            render: (_, r) => new Date(r.created_at).toLocaleString(),
          },
          {
            title: "操作",
            render: (_, r) => (
              <Space>
                <Button
                  type="link"
                  onClick={() =>
                    run(async () => view(await api<Detail>(base + "/" + r.id)))
                  }
                >
                  {r.state === "pending" ? "校订" : "查看"}
                </Button>
                {r.state === "pending" && (
                  <Popconfirm
                    title="丢弃该待审稿？"
                    onConfirm={() =>
                      run(async () => {
                        await api(
                          base + "/" + r.id + "?revision=" + r.revision,
                          "DELETE",
                        );
                        await load();
                      })
                    }
                  >
                    <Button type="link" danger>
                      丢弃
                    </Button>
                  </Popconfirm>
                )}
              </Space>
            ),
          },
        ]}
      />
      {status && (
        <Card size="small" title="公开证据语义索引">
          <Space wrap>
            <Tag color={status.available ? "green" : "orange"}>
              {status.available ? "本地模型在线" : "已退回词项检索"}
            </Tag>
            <span>
              已索引 {status.indexed} 条　待补建 {status.missing} 条
            </span>
            <Typography.Text type="secondary">{status.model}</Typography.Text>
            <Button
              disabled={busy}
              onClick={() =>
                run(async () => index(await api<IndexInfo>(base + "/index")))
              }
            >
              检查状态
            </Button>
            <Button
              disabled={busy || !status.available || !status.missing}
              onClick={() =>
                run(async () => {
                  const next = await api<IndexInfo>(base + "/index", "POST");
                  index(next);
                  if (next.missing >= status.missing)
                    message.warning("未新增向量，请检查模型服务");
                })
              }
            >
              补建缺失索引
            </Button>
          </Space>
        </Card>
      )}
      {detail && (
        <Review
          key={detail.id}
          item={detail}
          fields={fields}
          close={async (completed) => {
            view(undefined);
            await run(async () => {
              await load();
              if (completed) await refresh();
            });
          }}
        />
      )}
    </Space>
  );
}

function Review({
  item,
  fields,
  close,
}: {
  item: Detail;
  fields: ReactNode;
  close: (completed: boolean) => Promise<void>;
}) {
  const { message } = App.useApp();
  const [form] = Form.useForm();
  const [current, update] = useState(item),
    [busy, wait] = useState(false),
    [dirty, edit] = useState(false);
  const [verified, verify] = useState(false);
  const url = base + "/" + item.id,
    readonly = item.state === "approved";
  const ai = current.assistance as {
    state?: string;
    error?: string;
    picks?: Picked[];
    until?: number;
  };
  const polling =
    !!ai.state &&
    ["running", "queued"].includes(ai.state) &&
    Number(ai.until) * 1000 > Date.now();
  useEffect(() => {
    if (!polling) return;
    let active = true;
    const timer = setInterval(async () => {
      try {
        const r = await api<Detail>(url);
        if (!active) return;
        if (r.revision !== current.revision) {
          clearInterval(timer);
          message.warning("记录已变更，请重新打开");
          return;
        }
        update(r);
      } catch (e) {
        clearInterval(timer);
        message.error(errorText(e));
      }
    }, 1800);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [polling, current.revision, url]);
  async function run(fn: () => Promise<void>) {
    wait(true);
    try {
      await fn();
    } catch (e) {
      if (e instanceof Error) message.error(e.message);
    } finally {
      wait(false);
    }
  }
  async function store() {
    const draft = { ...form.getFieldsValue() };
    delete draft.allowed;
    update(
      await api<Detail>(url, "PUT", { revision: current.revision, draft }),
    );
    edit(false);
    verify(false);
    message.success("已保存校订稿");
  }
  return (
    <Drawer
      title={readonly ? "入库记录" : "校订待审稿"}
      open
      size={740}
      onClose={() => {
        if (!busy) void close(false);
      }}
    >
      <Space orientation="vertical" style={{ width: "100%" }} size="middle">
        <Typography.Text type="secondary" style={{ overflowWrap: "anywhere" }}>
          {current.method}　{current.source}
          <br />
          SHA-256　{current.digest}
        </Typography.Text>
        {!readonly && (
          <Card
            size="small"
            title="AI 辅助摘录"
            extra={
              <Popconfirm
                title="已获准向当前模型供应商发送这份材料？"
                description="最多发送前 12 段、合计 3600 字，产生模型用量。"
                okText="确认发送"
                onConfirm={() =>
                  run(async () => {
                    update(
                      await api<Detail>(url + "/assist", "POST", {
                        revision: current.revision,
                        permit_model: true,
                      }),
                    );
                  })
                }
              >
                <Button disabled={busy || dirty || polling}>请求摘录</Button>
              </Popconfirm>
            }
          >
            {dirty ? (
              "请先保存改动。保存后原摘录建议会清空。"
            ) : polling ? (
              "正在整理已保存的原文…"
            ) : ai.error ? (
              <Alert type="warning" title={ai.error} />
            ) : ai.picks ? (
              <Space orientation="vertical">
                {ai.picks.map((p, i) => (
                  <div key={i}>
                    <Typography.Text strong>
                      {current.draft.passages[p.number - 1].locator}
                    </Typography.Text>
                    　
                    {p.keywords.map((k) => (
                      <Tag key={k}>{k}</Tag>
                    ))}
                    <Typography.Paragraph copyable>
                      {p.quote}
                    </Typography.Paragraph>
                  </div>
                ))}
                <Popconfirm
                  title="以所选短摘替换表单内的全文？"
                  description="保存前可关闭抽屉撤销。"
                  onConfirm={() => {
                    form.setFieldsValue({
                      passages: ai.picks?.map((p, i) => ({
                        locator:
                          current.draft.passages[p.number - 1].locator +
                          " · 摘录 " +
                          (i + 1),
                        content: p.quote,
                      })),
                    });
                    edit(true);
                    verify(false);
                  }}
                >
                  <Button>仅保留建议短摘</Button>
                </Popconfirm>
              </Space>
            ) : ai.state ? (
              "任务已过期，可重新申请。"
            ) : (
              "只返回原文中可以逐字比对的短摘及关键词，不代填作者、年代或许可。"
            )}
          </Card>
        )}
        <Form
          form={form}
          layout="vertical"
          disabled={readonly || busy}
          initialValues={{ ...current.draft, allowed: readonly }}
          onValuesChange={() => {
            edit(true);
            verify(false);
          }}
        >
          {fields}
        </Form>
        {!readonly && (
          <>
            <Checkbox
              checked={verified}
              onChange={(e) => verify(e.target.checked)}
            >
              已逐段比对原件，确认版本、定位、出处与许可
            </Checkbox>
            <Space wrap>
              <Button
                loading={busy}
                disabled={!dirty}
                onClick={() => run(store)}
              >
                保存校订稿
              </Button>
              <Button
                loading={busy}
                type="primary"
                disabled={!verified}
                onClick={() =>
                  run(async () => {
                    const book = await form.validateFields();
                    if (!book.allowed)
                      throw Error("请先确认获准公开及模型使用");
                    await api(url + "/approve", "POST", {
                      book,
                      revision: current.revision,
                      reviewed: true,
                    });
                    message.success("已送入史料库，可关联人物主张");
                    await close(true);
                  })
                }
              >
                核对并入库
              </Button>
            </Space>
          </>
        )}
      </Space>
    </Drawer>
  );
}
