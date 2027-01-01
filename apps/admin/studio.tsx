import { api, Profile, Models } from "@origins/api";
import { useState, useEffect } from "react";
import {
  App,
  Button,
  Card,
  Drawer,
  Form,
  Input,
  InputNumber,
  Select,
  Space,
  Popconfirm,
  Tabs,
  Tag,
} from "antd";

type Book = Models["Volume"];
type Row<T> = { revision: number; live?: T; draft: T; pending?: boolean };
type Desk = {
  volumes: Row<Book>[];
  maps: Row<Models["Maps"]>;
  choices: {
    pid: string;
    id: string;
    name: string;
    slug: string;
    body: string;
  }[];
};
type Asset = {
  id: string;
  name: string;
  version: number;
  credit: string;
  kind: string;
  state: string;
};
const root = "/admin/studio";
const titles: Record<string, string> = {
  name: "名称",
  era: "时期",
  slug: "人物标识",
  theme: "专题",
  body: "内容",
  year: "纪年",
  source: "出处",
  url: "来源链接",
  lat: "纬度",
  lon: "经度",
  location: "地点依据链接",
  note: "说明",
  title: "标题",
  locator: "卷页或段落",
  date: "时间",
  translation: "英文说明",
  en: "英文名称",
  claim_id: "公开主张",
  intro: "导语",
};
export function Versions({
  pid,
  refresh,
}: {
  pid: string;
  refresh: () => Promise<void>;
}) {
  const [list, set] = useState<Profile[]>([]),
    { message } = App.useApp();
  return (
    <>
      <Button
        onClick={() =>
          api<Profile[]>(root + "/" + pid + "/versions")
            .then(set)
            .catch((e) => message.error(e.message))
        }
      >
        版本对比
      </Button>
      <Drawer
        open={!!list.length}
        size="large"
        title="版本对读 · 恢复后须重新审核发布"
        onClose={() => set([])}
      >
        {list.map((p) => (
          <Card
            key={p.version_id}
            title={p.name + "　v" + p.revision + "　" + p.state}
            style={{ marginBottom: 16 }}
          >
            <p>{p.bio}</p>
            <p>{p.stages.map((s) => s.label).join(" / ")}</p>
            <details>
              <summary>{p.claims.length} 条依据与主张</summary>
              {p.claims.map((c) => (
                <p key={c.id}>
                  {c.body}　{c.evidence.map((e) => e.title).join("、")}
                </p>
              ))}
            </details>
            {p.state === "historical" && (
              <Button
                disabled={list.some((x) => x.state === "draft")}
                onClick={async () => {
                  try {
                    await api(
                      root + "/" + pid + "/restore/" + p.version_id,
                      "POST",
                    );
                    await refresh();
                    set([]);
                    message.success("已复制为新草稿");
                  } catch (e) {
                    message.error((e as Error).message);
                  }
                }}
              >
                恢复为新草稿
              </Button>
            )}
          </Card>
        ))}
      </Drawer>
    </>
  );
}

export default function Studio({ editor = false }: { editor?: boolean }) {
  const { message } = App.useApp(),
    [desk, set] = useState<Desk>(),
    [assets, images] = useState<Asset[]>([]),
    [key, select] = useState("volumes"),
    [index, pick] = useState(0);
  const [form] = Form.useForm();
  function error(e: unknown) {
    message.error((e as Error).message);
  }
  const read = async () => {
    set(await api<Desk>(root));
    if (!editor) images(await api<Asset[]>(root + "/assets"));
  };
  useEffect(() => {
    void read().catch(error);
  }, []);
  const [ids, choose] = useState<string[]>([]),
    [jobs, show] = useState<Record<string, string>>({});
  const batch = async (start: boolean) => {
    try {
      const r = await api<{ results?: Record<string, string> }>(
        "/admin/biographies",
        start ? "POST" : "GET",
        start ? { people: ids, consent: true } : undefined,
      );
      show(r.results || {});
    } catch (e) {
      error(e);
    }
  };
  const map = key === "map",
    row = map ? desk?.maps : desk?.volumes[index];
  useEffect(() => {
    form.resetFields();
    if (row) form.setFieldsValue(structuredClone(row.draft));
  }, [form, row, key, index]);
  if (!desk) return <p>载入工作台…</p>;
  const send = async (action: string) => {
    try {
      const content =
        action === "submit" ? await form.validateFields() : row?.draft;
      await api(root, "PUT", { revision: row?.revision || 0, content, action });
      await read();
      if (index < 0) pick(desk.volumes.length);
      message.success("已保存处理结果");
    } catch (e) {
      if (e instanceof Error) error(e);
    }
  };
  const fields = (names: string, prefix: number[] = []) =>
    names.split(" ").map((k) => (
      <Form.Item
        key={k}
        name={[...prefix, k]}
        label={titles[k]}
        rules={k === "slug" && key === "volumes" ? [] : [{ required: true }]}
      >
        {k === "claim_id" ? (
          <Select
            showSearch={{ optionFilterProp: "label" }}
            options={desk.choices.map((c) => ({
              label: c.name + " · " + c.body,
              value: c.id,
            }))}
          />
        ) : k === "slug" ? (
          <Select
            allowClear={!map}
            options={[
              ...new Map(
                desk.choices.map((c) => [
                  c.slug,
                  { label: c.name, value: c.slug },
                ]),
              ).values(),
            ]}
          />
        ) : ["lat", "lon", "year"].includes(k) ? (
          <InputNumber />
        ) : k === "body" || k === "intro" ? (
          <Input.TextArea />
        ) : (
          <Input />
        )}
      </Form.Item>
    ));
  const block = (
    name: string | string[] | (number | string)[],
    label: string,
    keys: string,
    route = false,
  ) => (
    <Form.List name={name}>
      {(items, { add, remove, move }) => (
        <>
          {items.map(({ key: id, name: n }) => (
            <details
              key={id}
              style={{ marginBottom: 10, padding: 10, background: "#f5f7fb" }}
            >
              <summary style={{ cursor: "pointer" }}>
                {label} {n + 1}　
                {form.getFieldValue([...[name].flat(), n, "title"]) ||
                  form.getFieldValue([...[name].flat(), n, "name"])}
              </summary>
              {fields(keys, [n])}
              {route &&
                block(
                  [n, "stops"],
                  "停靠点",
                  "date name en lat lon note translation locator",
                )}
              <Space>
                <Button disabled={!n} onClick={() => move(n, n - 1)}>
                  上移
                </Button>
                <Button danger onClick={() => remove(n)}>
                  移除
                </Button>
              </Space>
            </details>
          ))}
          <Button onClick={() => add({ slug: map ? undefined : "" })}>
            新增{label}
          </Button>
        </>
      )}
    </Form.List>
  );
  return (
    <div style={{ padding: 18, maxWidth: 1050, margin: "auto" }}>
      <Tabs
        activeKey={key}
        onChange={select}
        items={[
          { key: "volumes", label: "分卷与事件" },
          { key: "map", label: "地点与路线" },
          ...(editor
            ? []
            : [
                { key: "bio", label: "AI 批量编传" },
                { key: "assets", label: "肖像素材库" },
                { key: "roles", label: "编研授权" },
                { key: "payments", label: "支付核对" },
              ]),
        ]}
      />
      {key === "payments" ? (
        <Payments />
      ) : key === "bio" ? (
        <Space orientation="vertical" style={{ width: "100%" }}>
          <p>
            从已发布人物的核准事实生成新版简传草稿。已有草稿的人物将跳过，审核请到人物与证据。
          </p>
          <Select
            mode="multiple"
            value={ids}
            maxCount={8}
            onChange={choose}
            style={{ width: "100%" }}
            options={[
              ...new Map(
                desk.choices.map((c) => [
                  c.slug,
                  { label: c.name, value: c.pid },
                ]),
              ).values(),
            ]}
          />
          <Space>
            <Popconfirm
              title="将所选人物的公开主张发送给已配置模型，可能产生费用，继续？"
              onConfirm={() => batch(true)}
            >
              <Button disabled={!ids.length}>生成待审稿</Button>
            </Popconfirm>
            <Button onClick={() => batch(false)}>刷新进度</Button>
          </Space>
          {Object.entries(jobs).map(([id, status]) => (
            <p key={id}>
              {desk.choices.find((c) => c.pid === id)?.name}　{status}
            </p>
          ))}
        </Space>
      ) : key === "assets" ? (
        <Space wrap>
          {!assets.length && "暂无自定义上传图。内置插画见人物档案。"}
          {assets.map((a) => (
            <Card
              key={a.id + a.version}
              title={a.name + " v" + a.version}
              style={{ width: 205 }}
            >
              <img
                width={155}
                src={"/api/v1/admin/portraits/" + a.id}
                alt={a.name}
              />
              <p>
                {a.state} / {a.kind}
              </p>
              {a.credit}
            </Card>
          ))}
        </Space>
      ) : key === "roles" ? (
        <Form
          onFinish={async (v) => {
            try {
              await api(root + "/role", "PUT", v);
              message.success("权限已更新，请对方重新登录");
            } catch (e) {
              error(e);
            }
          }}
        >
          <p>编研员可以拟定分卷、年表和地图修改，发布须由管理员复核。</p>
          <Form.Item
            name="email"
            label="已注册邮箱"
            rules={[{ required: true }]}
          >
            <Input />
          </Form.Item>
          <Form.Item name="role" initialValue="editor">
            <Select
              options={[
                { value: "editor", label: "分卷编研员" },
                { value: "user", label: "普通用户" },
              ]}
            />
          </Form.Item>
          <Button htmlType="submit">更新角色</Button>
        </Form>
      ) : (
        <>
          {!map && (
            <Select
              style={{ width: 240 }}
              value={index}
              onChange={pick}
              options={[
                ...desk.volumes.map((v, i) => ({
                  label: v.draft.title,
                  value: i,
                })),
                { label: "新建分卷", value: -1 },
              ]}
            />
          )}
          <Tag>{row?.pending ? "待审核" : row?.live ? "已发布" : "未发布"}</Tag>
          <Form form={form} layout="vertical">
            {map ? (
              <>
                {block(
                  "places",
                  "点位",
                  "name note lat lon source location claim_id",
                )}
                <hr />
                {block("routes", "路线", "title en slug source url", true)}
              </>
            ) : (
              <>
                <Form.Item
                  label="分卷标识（英文小写与短横线）"
                  name="slug"
                  rules={[{ required: true }]}
                >
                  <Input disabled={index >= 0} />
                </Form.Item>
                {fields("era title intro")}
                {block(
                  "events",
                  "事件",
                  "year theme title body slug source url",
                )}
              </>
            )}
          </Form>
          <Space wrap style={{ marginTop: 22 }}>
            <Button type="primary" onClick={() => send("submit")}>
              保存并送审
            </Button>
            {!editor && row?.pending && (
              <>
                <Popconfirm
                  title="发布已保存的送审版？"
                  onConfirm={() => send("publish")}
                >
                  <Button>审核发布</Button>
                </Popconfirm>
                <Button onClick={() => send("return")}>退回修改</Button>
              </>
            )}
            {!map && !editor && row?.live && (
              <Popconfirm title="下架公开年表？" onConfirm={() => send("hide")}>
                <Button danger>下架分卷年表</Button>
              </Popconfirm>
            )}
          </Space>
        </>
      )}
      {editor && (
        <Button
          onClick={async () => {
            await api("/auth/logout", "POST");
            location.reload();
          }}
        >
          退出编研
        </Button>
      )}
    </div>
  );
}
type Payment = {
  id: string;
  ref: string;
  time: string;
  amount: number | null;
  currency: string;
  payment: string | null;
  refunded: number;
};
function Payments() {
  const { message } = App.useApp(),
    [rows, set] = useState<Payment[]>([]),
    [offset, page] = useState(0),
    [version, refresh] = useState(0),
    [busy, wait] = useState(false);
  useEffect(() => {
    let active = true;
    void api<Payment[]>("/admin/billing?offset=" + offset)
      .then((x) => {
        if (active) set(x);
      })
      .catch((e) => message.error(e.message));
    return () => {
      active = false;
    };
  }, [offset, version, message]);
  async function check(row: Payment) {
    wait(true);
    try {
      await api("/admin/billing/" + row.id, "POST");
      refresh((x) => x + 1);
      message.success("已与 Stripe 核对并同步退款金额");
    } catch (e) {
      message.error((e as Error).message);
    } finally {
      wait(false);
    }
  }
  return (
    <div>
      <p>
        核对已入账款项，金额为币种最小单位。退款需在 Stripe
        发起，部分退款保留权益。
      </p>
      {rows.map((r) => (
        <Card
          key={r.id}
          size="small"
          title={new Date(r.time).toLocaleString()}
          extra={
            <Button disabled={!r.payment || busy} onClick={() => check(r)}>
              核对支付
            </Button>
          }
        >
          {r.ref} <br />
          {r.payment ? (
            <>
              {r.payment}　实付 {r.amount} {r.currency}　已退 {r.refunded}
            </>
          ) : (
            "旧记录无支付编号"
          )}
        </Card>
      ))}
      {!rows.length && <p>本页暂无入账记录</p>}
      <Space>
        <Button disabled={!offset} onClick={() => page(offset - 50)}>
          上一页
        </Button>
        <Button disabled={rows.length < 50} onClick={() => page(offset + 50)}>
          下一页
        </Button>
      </Space>
    </div>
  );
}
