import { useEffect, useState } from "react";
import {
  App,
  Button,
  Card,
  Drawer,
  Form,
  Input,
  Popconfirm,
  Select,
  Space,
  Table,
  Tag,
} from "antd";
import { api, Models, Card as Person } from "@origins/api";

type Row = Models["TopicRow"];
type Draft = Models["TopicDraft"];
const root = "/admin/topics";
const required = [{ required: true, message: "请填写此项" }];
export default function Topics({ persons }: { persons: Person[] }) {
  const [rows, setRows] = useState<Row[]>([]);
  const [claims, setClaims] = useState<Models["Choice"][]>([]);
  const [editing, edit] = useState<number>();
  const [preview, show] = useState<Models["Topic"]>();
  const [busy, wait] = useState(false);
  const [form] = Form.useForm<Draft>();
  const { message } = App.useApp();
  useEffect(() => {
    let live = true;
    Promise.all([api<Row[]>(root), api<Models["Choice"][]>(root + "/claims")])
      .then(([list, options]) => {
        if (live) {
          setRows(list);
          setClaims(options);
        }
      })
      .catch((e) => message.error(e.message));
    return () => {
      live = false;
    };
  }, [message]);
  function open(data?: Draft) {
    edit(data?.revision || 0);
    show(undefined);
    form.resetFields();
    form.setFieldsValue(data || { links: [{}] });
  }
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
  function update(saved: Row) {
    setRows((prev) => [
      saved,
      ...prev.filter((r) => r.draft.slug !== saved.draft.slug),
    ]);
  }
  function submit(save: boolean) {
    return run(async () => {
      const data = await form.validateFields();
      if (!save)
        return show(
          await api<Models["Topic"]>(root + "/preview", "POST", data),
        );
      update(await api<Row>(root, "PUT", { ...data, revision: editing }));
      edit(undefined);
      message.success("已保存专题草稿");
    });
  }
  function publish(r: Row, visible: boolean) {
    return run(async () => {
      update(
        await api<Row>(
          root +
            "/" +
            r.draft.slug +
            "/publication?revision=" +
            r.draft.revision +
            "&visible=" +
            visible,
          "PUT",
        ),
      );
      message.success(visible ? "已发布专题" : "已撤回专题");
    });
  }
  return (
    <>
      <Button type="primary" onClick={() => open()}>
        新增专题
      </Button>
      <p>
        专题引用已发布的证据。人物换版或史料失效时，相关专题会隐藏，请重新选择主张。内置印刷专题沿用原有工序。
      </p>
      <Table<Row>
        dataSource={rows}
        rowKey={(r) => r.draft.slug}
        scroll={{ x: 710 }}
        columns={[
          {
            title: "专题",
            render: (_, r) => (
              <>
                <b>{r.draft.title}</b>　
                {r.visible && (
                  <a
                    href={"/origins/" + r.draft.slug}
                    target="_blank"
                    rel="noreferrer"
                  >
                    查看线上版
                  </a>
                )}
              </>
            ),
          },
          { title: "草稿关系", render: (_, r) => r.draft.links.length },
          {
            title: "状态",
            render: (_, r) => (
              <>
                {r.published && (
                  <Tag color={r.visible ? "green" : "red"}>
                    {r.visible ? "已发布" : "证据失效"}
                  </Tag>
                )}
                {r.pending && <Tag>待发布</Tag>}
              </>
            ),
          },
          {
            title: "操作",
            render: (_, r) => (
              <Space>
                <Button onClick={() => open(r.draft)}>编排</Button>
                {r.pending && (
                  <Popconfirm
                    title="发布已保存的专题？"
                    onConfirm={() => publish(r, true)}
                  >
                    <Button disabled={busy}>发布</Button>
                  </Popconfirm>
                )}
                {r.published && (
                  <Popconfirm
                    title="从用户端撤回专题？"
                    onConfirm={() => publish(r, false)}
                  >
                    <Button disabled={busy} danger>
                      撤回
                    </Button>
                  </Popconfirm>
                )}
              </Space>
            ),
          },
        ]}
      />
      <Drawer
        title="编排专题"
        forceRender
        open={editing !== undefined}
        onClose={() => edit(undefined)}
        size="large"
        extra={
          <Space>
            <Button onClick={() => submit(false)} disabled={busy}>
              预览关系
            </Button>
            <Button type="primary" onClick={() => submit(true)} loading={busy}>
              保存专题草稿
            </Button>
          </Space>
        }
      >
        <Form
          form={form}
          layout="vertical"
          onValuesChange={() => show(undefined)}
          disabled={busy}
        >
          <Form.Item
            name="slug"
            label="专题标识"
            rules={[
              ...required,
              {
                pattern: /^[a-z][a-z0-9-]{1,55}$/,
                message: "使用小写字母开头的 2 至 56 个字母、数字或短横线",
              },
            ]}
          >
            <Input disabled={!!editing} />
          </Form.Item>
          <Form.Item name="title" label="专题名称" rules={required}>
            <Input maxLength={32} />
          </Form.Item>
          <Form.Item name="question" label="现代观察" rules={required}>
            <Input.TextArea maxLength={180} />
          </Form.Item>
          <Form.List name="links">
            {(fields, { add, remove }) => (
              <Space orientation="vertical" style={{ width: "100%" }}>
                {fields.map(({ key, name }) => (
                  <Card
                    key={key}
                    size="small"
                    title={"关系 " + (name + 1)}
                    extra={
                      fields.length > 1 && (
                        <Button onClick={() => remove(name)}>移除</Button>
                      )
                    }
                  >
                    <Form.Item
                      name={[name, "claim_id"]}
                      label="已核实主张"
                      rules={required}
                    >
                      <Select
                        showSearch={{ optionFilterProp: "label" }}
                        options={claims.map((c) => ({
                          value: c.id,
                          label: c.name + " · " + c.body,
                        }))}
                      />
                    </Form.Item>
                    <Form.Item
                      name={[name, "label"]}
                      label="节点文字"
                      rules={required}
                    >
                      <Input
                        maxLength={32}
                        placeholder="从上方主张正文中摘取连续文字"
                      />
                    </Form.Item>
                    <Form.Item
                      name={[name, "person_id"]}
                      label="关联同名人物（可选）"
                    >
                      <Select
                        allowClear
                        options={persons
                          .filter((p) => p.state === "published")
                          .map((p) => ({ value: p.id, label: p.name }))}
                      />
                    </Form.Item>
                  </Card>
                ))}
                <Button disabled={fields.length >= 30} onClick={() => add()}>
                  添加关系
                </Button>
              </Space>
            )}
          </Form.List>
        </Form>
        {preview && (
          <section>
            <h3>关系预览 · {preview.title}</h3>
            <p>{preview.question}</p>
            {preview.edges.map((edge) => (
              <Card
                key={edge.claim.id + edge.target}
                size="small"
                title={
                  preview.nodes.find((n) => n.id === edge.source)?.label +
                  " → " +
                  preview.nodes.find((n) => n.id === edge.target)?.label
                }
              >
                <p>{edge.claim.body}</p>
                {edge.claim.evidence.map((e) => (
                  <p key={e.id}>
                    《{e.title}》{e.locator}　{e.content}
                  </p>
                ))}
              </Card>
            ))}
          </section>
        )}
      </Drawer>
    </>
  );
}
