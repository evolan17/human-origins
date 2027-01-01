import { createRoot } from "react-dom/client";
import Operations from "./operations";
import Studio, { Versions } from "./studio";
import PortraitEditor, { PreviewPortrait } from "./portrait";
import Topics from "./topics";
import IntakePanel from "./intake";
import { useState, useEffect, ReactNode } from "react";
import {
  App,
  ConfigProvider,
  Button,
  Form,
  Input,
  InputNumber,
  Switch,
  Select,
  Space,
  Table,
  Card,
  Drawer,
  Tabs,
  Typography,
  Popconfirm,
  Alert,
  Tag,
  Spin,
  Empty,
} from "antd";
import zh from "antd/locale/zh_CN";
import {
  BrowserRouter,
  Link,
  useLocation,
  useNavigate,
} from "react-router-dom";
import { api, Account, Card as Person, Profile, Models } from "@origins/api";

type Source = Models["AdminSource"];
type Claim = Models["DraftClaim"];
const I = Form.Item;
const required = [{ required: true, message: "请填写此项" }];
function Field({
  name,
  label,
  kind = "",
  opt = false,
}: {
  name: string | (string | number)[];
  label: string;
  kind?: string;
  opt?: boolean;
}) {
  return (
    <I
      name={name}
      label={label}
      rules={opt ? [] : required}
      getValueFromEvent={
        kind === "num" || kind === "tags"
          ? undefined
          : (e) => (opt && e.target.value === "" ? null : e.target.value)
      }
    >
      {kind === "area" ? (
        <Input.TextArea autoSize={{ minRows: 2 }} />
      ) : kind === "num" ? (
        <InputNumber precision={0} style={{ width: "100%" }} />
      ) : kind === "tags" ? (
        <Select
          mode="tags"
          tokenSeparators={["，", ","]}
          open={false}
          placeholder="按回车添加"
        />
      ) : (
        <Input type={kind || "text"} />
      )}
    </I>
  );
}
function Repeat({
  name,
  title,
  children,
}: {
  name: string;
  title: string;
  children: (i: number) => ReactNode;
}) {
  return (
    <Form.List name={name}>
      {(fields, { add, remove }) => (
        <>
          <h3>{title}</h3>
          {fields.map((f) => (
            <Card key={f.key} size="small" style={{ marginBottom: 12 }}>
              {children(f.name)}
              <Button danger type="link" onClick={() => remove(f.name)}>
                移除
              </Button>
            </Card>
          ))}
          <Button onClick={() => add({})}>添加{title}</Button>
        </>
      )}
    </Form.List>
  );
}
function BioFields() {
  return (
    <>
      <Field
        name="slug"
        label="人物标识（小写字母、数字、短横线，创建后不可改）"
      />
      <Space wrap>
        <Field name="name" label="姓名" />
        <Field name="era" label="时期" />
        <Field name="identity" label="身份" />
      </Space>
      <Field name="aliases" label="别名" kind="tags" opt />
      <Field name="bio" label="简传" kind="area" />
      <Field name="coverage" label="资料覆盖说明" />
      <Field name="unknowns" label="未知项" kind="tags" opt />
      <I name="limited" label="资料有限" valuePropName="checked">
        <Switch />
      </I>
      <Repeat name="stages" title="人生阶段">
        {(i) => (
          <>
            <Field name={[i, "label"]} label="阶段名" />
            <Space wrap>
              <Field name={[i, "as_of_year"]} label="截止年份" kind="num" opt />
              <Field
                name={[i, "boundary"]}
                label="或相对事件标识（与年份二选一）"
                opt
              />
            </Space>
            <Field name={[i, "description"]} label="说明" />
          </>
        )}
      </Repeat>
    </>
  );
}
function BookFields() {
  return (
    <>
      <Space wrap>
        <Field name="title" label="标题" />
        <Field name="author" label="作者" />
      </Space>
      <Field name="edition" label="文本版本" />
      <Field name="url" label="已核对的出处链接" kind="url" />
      <Space wrap>
        <Field name="original_date" label="原始纪年" />
        <Field name="formed_year" label="成文年份" kind="num" opt />
        <Field name="accessed" label="取得日期" kind="date" />
      </Space>
      <Field name="license" label="许可说明" />
      <I name="allowed" label="获准公开及模型使用" valuePropName="checked">
        <Switch />
      </I>
      <Repeat name="passages" title="原文片段">
        {(i) => (
          <>
            <Field name={[i, "locator"]} label="段落定位" />
            <Field name={[i, "content"]} label="原文" kind="area" />
          </>
        )}
      </Repeat>
    </>
  );
}
const statuses = { verified: "有据", disputed: "争议", unknown: "未知" };
const options = (o: Record<string, string>) =>
  Object.entries(o).map(([value, label]) => ({ value, label }));
function ClaimFields({ books }: { books: Source[] }) {
  return (
    <>
      <Field name="body" label="事实主张" kind="area" />
      <Space wrap>
        <I name="status" label="状态" rules={required}>
          <Select options={options(statuses)} />
        </I>
        <Field name="category" label="分类" />
        <I name="precision" label="时间精度" rules={required}>
          <Select
            options={options({
              year: "年",
              event: "相对事件",
              unknown: "未知",
            })}
          />
        </I>
      </Space>
      <Space wrap>
        {["event_start", "event_end", "known_start", "known_end"].map(
          (name, i) => (
            <Field
              key={name}
              name={name}
              label={["事件起年", "事件止年", "可知起年", "可知止年"][i]}
              kind="num"
              opt
            />
          ),
        )}
      </Space>
      <Field name="timeline" label="时间轴标题（留空不展示）" opt />
      <Field name="boundary" label="相对事件标识（与阶段一致）" opt />
      <Field
        name="memory"
        label="经审核的人物可知表述（不含后世文献，留空仅供观察员使用）"
        kind="area"
        opt
      />
      <Field name="keywords" label="检索词" kind="tags" opt />
      <Repeat name="links" title="证据">
        {(i) => (
          <>
            <I label="关联原文" name={[i, "passage_id"]} rules={required}>
              <Select
                showSearch={{ optionFilterProp: "label" }}
                options={books.flatMap((b) =>
                  b.passages.map((p) => ({
                    value: p.id,
                    disabled: !b.allowed || b.withdrawn,
                    label:
                      b.title +
                      " v" +
                      b.revision +
                      " · " +
                      p.locator +
                      " · " +
                      p.content,
                  })),
                )}
              />
            </I>
            <I name={[i, "relation"]} label="关系" rules={required}>
              <Select
                options={options({ supports: "支持", refutes: "反驳" })}
              />
            </I>
          </>
        )}
      </Repeat>
    </>
  );
}
type Edit =
  | { kind: "book"; item?: Source }
  | { kind: "bio"; item?: Profile }
  | { kind: "claim"; item?: Claim };
function Panel() {
  const { message } = App.useApp(),
    nav = useNavigate(),
    path = useLocation().pathname;
  const [user, login] = useState<Account | null>(),
    [persons, setPersons] = useState<Person[]>([]),
    [books, setBooks] = useState<Source[]>([]),
    [logs, setLogs] = useState<Models["Log"][]>([]);
  const [edit, setEdit] = useState<Edit>(),
    [draft, setDraft] = useState<Profile>(),
    [claims, setClaims] = useState<Claim[]>([]),
    [busy, wait] = useState(false),
    [tab, choose] = useState("facts");
  const run = async (fn: () => Promise<void>) => {
    wait(true);
    try {
      await fn();
    } catch (e) {
      message.error((e as Error).message);
    } finally {
      wait(false);
    }
  };
  async function refresh() {
    const [p, b, l] = await Promise.all([
      api<Person[]>("/admin/persons"),
      api<Source[]>("/admin/sources"),
      api<Models["Log"][]>("/admin/reviews"),
    ]);
    setPersons(p);
    setBooks(b);
    setLogs(l);
  }
  async function start() {
    const u = await api<Account | null>("/auth/me");
    login(u);
    if (u?.role === "admin") await refresh();
  }
  useEffect(() => {
    void run(start);
  }, []);
  async function open(id: string, create = true) {
    const p = await api<Profile>(
      "/admin/persons/" + id + (create ? "/draft" : "/preview"),
      create ? "POST" : "GET",
    );
    setClaims(await api("/admin/claims?person_id=" + id));
    setDraft(p);
  }
  async function submit(data: unknown) {
    if (!edit) return;
    await run(async () => {
      const method = edit.item ? "PUT" : "POST";
      if (edit.kind === "book")
        await api(
          "/admin/sources" + (edit.item ? "/" + edit.item.document_id : ""),
          method,
          data,
        );
      if (edit.kind === "bio") {
        const p = await api<Profile>(
          "/admin/persons" + (edit.item ? "/" + edit.item.id : ""),
          method,
          data,
        );
        await open(p.id, false);
        choose("facts");
      }
      if (edit.kind === "claim" && draft) {
        await api(
          "/admin/claims" +
            (edit.item ? "/" + edit.item.id : "?person_id=" + draft.id),
          method,
          data,
        );
        await open(draft.id, false);
      }
      setEdit(undefined);
      await refresh();
      message.success("已保存");
    });
  }
  if (user === undefined) return <Spin fullscreen />;
  if (user?.role === "editor") return <Studio editor />;
  if (user?.role !== "admin")
    return (
      <div
        style={{
          minHeight: "100vh",
          background: "#eaece6",
          padding: "12vh 5%",
        }}
      >
        <Card style={{ maxWidth: 400, margin: "auto" }}>
          <Typography.Title level={3}>人间来处 · 编研台</Typography.Title>
          {user && <Alert type="warning" title="当前账号没有管理权限" />}
          <Form
            layout="vertical"
            onFinish={(v) =>
              run(async () => {
                await api("/auth/login", "POST", v);
                await start();
              })
            }
          >
            <Field name="email" label="邮箱" kind="email" />
            <I name="password" label="密码" rules={required}>
              <Input.Password />
            </I>
            <Button type="primary" htmlType="submit" loading={busy} block>
              管理员登录
            </Button>
          </Form>
        </Card>
      </div>
    );
  const remove = (url: string) =>
    run(async () => {
      await api("/admin/" + url, "DELETE");
      if (url.startsWith("claims") && draft) await open(draft.id, false);
      await refresh();
    });
  const actions = (
    <Space wrap>
      <a href="/">用户端</a>
      <Button
        onClick={() =>
          run(async () => {
            await api("/auth/logout", "POST");
            location.reload();
          })
        }
      >
        退出
      </Button>
    </Space>
  );
  return (
    <div style={{ background: "#eff2ef", minHeight: "100vh" }}>
      <div
        style={{
          background: "#213c36",
          padding: "20px 5%",
          color: "white",
          display: "flex",
          justifyContent: "space-between",
          flexWrap: "wrap",
          gap: 16,
        }}
      >
        <b>人间来处　/　编研工作台</b>
        {actions}
      </div>
      <div
        style={{
          width: "92%",
          maxWidth: 1200,
          margin: "auto",
          paddingBottom: 48,
        }}
      >
        <Tabs
          activeKey={path}
          onChange={(k) => nav(k)}
          items={[
            ["/", "人物与证据"],
            ["/sources", "史料库"],
            ["/intake", "采集与导入"],
            ["/topics", "专题管理"],
            ["/studio", "分卷工作台"],
            ["/reviews", "审核日志"],
            ["/operations", "运营与模型"],
          ].map(([key, label]) => ({
            key,
            label: <Link to={key}>{label}</Link>,
          }))}
        />
        <Card loading={busy && !persons.length}>
          {path === "/studio" ? (
            <Studio />
          ) : path === "/intake" ? (
            <IntakePanel fields={<BookFields />} refresh={refresh} />
          ) : path === "/topics" ? (
            <Topics persons={persons} />
          ) : path === "/operations" ? (
            <Operations />
          ) : path === "/sources" ? (
            <>
              <Button type="primary" onClick={() => setEdit({ kind: "book" })}>
                录入史料
              </Button>
              <Table
                dataSource={books}
                rowKey="id"
                scroll={{ x: 620 }}
                columns={[
                  {
                    title: "文献版本",
                    render: (_, b) => (
                      <>
                        {b.title} · v{b.revision}
                      </>
                    ),
                  },
                  { title: "作者", dataIndex: "author" },
                  {
                    title: "许可",
                    render: (_, b) =>
                      b.withdrawn ? "已撤回" : b.allowed ? "已授权" : "未授权",
                  },
                  {
                    title: "操作",
                    render: (_, b) => (
                      <Space>
                        <Button
                          disabled={b.withdrawn}
                          onClick={() => setEdit({ kind: "book", item: b })}
                        >
                          修订为新版
                        </Button>
                        <Popconfirm
                          title="撤回该文献全部版本并下架关联人物？"
                          onConfirm={() => remove("sources/" + b.document_id)}
                        >
                          <Button danger disabled={b.withdrawn}>
                            撤回
                          </Button>
                        </Popconfirm>
                      </Space>
                    ),
                  },
                ]}
                expandable={{
                  expandedRowRender: (b) => (
                    <>
                      <p>{b.license}</p>
                      {b.passages.map((p) => (
                        <p key={p.id}>
                          {p.locator}　{p.content}
                        </p>
                      ))}
                    </>
                  ),
                }}
              />
            </>
          ) : path === "/reviews" ? (
            <Table
              rowKey="id"
              dataSource={logs}
              scroll={{ x: 700 }}
              columns={[
                { title: "操作", dataIndex: "action" },
                { title: "对象", dataIndex: "subject" },
                { title: "备注", dataIndex: "note" },
                {
                  title: "审核人 ID",
                  render: (_, r) => r.reviewer_id || "系统",
                },
                {
                  title: "时间",
                  render: (_, r) => new Date(r.created_at).toLocaleString(),
                },
              ]}
            />
          ) : (
            <>
              <Button type="primary" onClick={() => setEdit({ kind: "bio" })}>
                新增人物
              </Button>
              <Table
                rowKey="id"
                scroll={{ x: 590 }}
                dataSource={persons.filter(
                  (p, i) => persons.findIndex((v) => v.id === p.id) === i,
                )}
                columns={[
                  { title: "人物", dataIndex: "name" },
                  { title: "身份", dataIndex: "identity" },
                  {
                    title: "当前版本",
                    render: (_, p) => (
                      <Tag>
                        v{p.revision} ·{" "}
                        {p.state === "draft"
                          ? "草稿"
                          : p.state === "withdrawn"
                            ? "已撤回"
                            : "已发布"}
                      </Tag>
                    ),
                  },
                  {
                    title: "操作",
                    render: (_, p) => (
                      <Space>
                        <Button
                          onClick={() =>
                            run(async () => {
                              choose("facts");
                              await open(p.id);
                              await refresh();
                            })
                          }
                        >
                          编修档案
                        </Button>
                        <Versions pid={p.id} refresh={refresh} />
                        <Popconfirm
                          title="归档后此人物不可公开访问，确认？"
                          onConfirm={() => remove("persons/" + p.id)}
                        >
                          <Button danger>下架</Button>
                        </Popconfirm>
                      </Space>
                    ),
                  },
                ]}
              />
            </>
          )}
        </Card>
      </div>
      <Drawer
        title={draft?.name + " · 草稿 v" + draft?.revision}
        open={!!draft}
        size={760}
        onClose={() => setDraft(undefined)}
      >
        {draft && (
          <>
            <Space wrap>
              <Button onClick={() => setEdit({ kind: "bio", item: draft })}>
                编辑人物与阶段
              </Button>
              <Button onClick={() => setEdit({ kind: "claim" })}>
                新增主张
              </Button>
            </Space>
            <Tabs
              activeKey={tab}
              onChange={choose}
              items={[
                {
                  key: "facts",
                  label: "主张与证据",
                  children: claims.length ? (
                    claims.map((c) => (
                      <Card
                        key={c.id}
                        size="small"
                        style={{ marginBottom: 12 }}
                      >
                        <Tag>{statuses[c.status]}</Tag>
                        {c.body}
                        <p>已关联 {c.links?.length || 0} 条证据</p>
                        <Space>
                          <Button
                            onClick={() => setEdit({ kind: "claim", item: c })}
                          >
                            编辑证据与时间
                          </Button>
                          <Popconfirm
                            title="移除主张及其关联？"
                            onConfirm={() => remove("claims/" + c.id)}
                          >
                            <Button danger>删除</Button>
                          </Popconfirm>
                        </Space>
                      </Card>
                    ))
                  ) : (
                    <Empty description="请添加有据主张" />
                  ),
                },
                {
                  key: "portrait",
                  label: "人物肖像",
                  children: (
                    <PortraitEditor
                      key={draft.version_id}
                      p={draft}
                      saved={(p) =>
                        setDraft((old) =>
                          old?.version_id === p.version_id ? p : old,
                        )
                      }
                    />
                  ),
                },
                {
                  key: "review",
                  label: "预览与发布",
                  children: (
                    <>
                      <Typography.Title level={2}>
                        {draft.name}
                      </Typography.Title>
                      {draft.era} · {draft.identity}
                      <PreviewPortrait p={draft} />
                      <p>{draft.bio}</p>
                      <p>{draft.coverage}</p>
                      <p>未知项　{draft.unknowns.join("、")}</p>
                      {draft.stages.map((s) => (
                        <p key={s.id}>
                          {s.label}　{s.description}
                        </p>
                      ))}
                      {draft.claims.map((f) => (
                        <Card key={f.id} size="small">
                          <b>
                            {f.timeline}　{f.body}
                          </b>
                          {f.evidence.map((e) => (
                            <p key={e.id}>
                              《{e.title}》{e.locator}　{e.content}
                            </p>
                          ))}
                        </Card>
                      ))}
                      {draft.claims.length < claims.length && (
                        <Alert
                          type="warning"
                          title="有主张缺少可公开的证据，请返回补全"
                        />
                      )}
                      <Form
                        onFinish={(v) =>
                          run(async () => {
                            await api(
                              "/admin/persons/" + draft.id + "/publish",
                              "POST",
                              v,
                            );
                            setDraft(undefined);
                            await refresh();
                            message.success("已发布");
                          })
                        }
                      >
                        <I name="note" label="审核备注">
                          <Input maxLength={500} />
                        </I>
                        <Button type="primary" htmlType="submit" loading={busy}>
                          确认发布
                        </Button>
                      </Form>
                    </>
                  ),
                },
              ]}
            />
          </>
        )}
      </Drawer>
      <Drawer
        title={
          edit?.kind === "book"
            ? "史料与授权"
            : edit?.kind === "claim"
              ? "主张与证据"
              : "人物与阶段"
        }
        open={!!edit}
        size={670}
        onClose={() => setEdit(undefined)}
        destroyOnHidden
      >
        {edit && (
          <Form
            layout="vertical"
            initialValues={
              edit.item ||
              (edit.kind === "book"
                ? { passages: [{}], allowed: false }
                : edit.kind === "bio"
                  ? { stages: [{}] }
                  : {
                      category: "经历",
                      status: "verified",
                      precision: "unknown",
                    })
            }
            onFinish={submit}
          >
            {edit.kind === "book" ? (
              <BookFields />
            ) : edit.kind === "bio" ? (
              <BioFields />
            ) : (
              <ClaimFields books={books} />
            )}
            <br />
            <br />
            <Button type="primary" htmlType="submit" loading={busy}>
              {edit.kind === "book" ? "保存新版本" : "保存草稿"}
            </Button>
          </Form>
        )}
      </Drawer>
    </div>
  );
}
createRoot(document.getElementById("root")!).render(
  <ConfigProvider locale={zh} theme={{ token: { colorPrimary: "#275647" } }}>
    <App>
      <BrowserRouter basename="/admin">
        <Panel />
      </BrowserRouter>
    </App>
  </ConfigProvider>,
);
