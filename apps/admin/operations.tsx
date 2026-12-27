import { useEffect, useState } from "react";
import {
  Alert,
  App,
  Button,
  Divider,
  Form,
  Input,
  InputNumber,
  Popconfirm,
  Select,
  Space,
  Table,
  Switch,
  Tag,
} from "antd";
import { api, Models } from "@origins/api";

const root = "/admin/operations/";
export default function Operations() {
  const { message } = App.useApp();
  const [form] = Form.useForm<Models["Policy"]>();
  const [opts, setOpts] = useState<Models["Options"]>();
  const [days, period] = useState(7);
  const [usage, setUsage] = useState<Models["Usage"][]>([]);
  const [stats, setStats] = useState<Models["Dashboard"]>();
  const route = Form.useWatch("route", form);
  const [users, list] = useState<Models["UsersPage"]>();
  const [query, search] = useState({ page: 1, q: "" });
  const [revision, refresh] = useState(0);
  const [saving, setSaving] = useState(false);
  useEffect(() => {
    let live = true;
    api<Models["Options"]>(root + "model")
      .then((x) => {
        if (live) {
          setOpts(x);
          form.setFieldsValue(x.policy);
        }
      })
      .catch((e) => message.error(e.message));
    return () => {
      live = false;
    };
  }, [form, message]);
  useEffect(() => {
    let live = true;
    api<Models["Dashboard"]>(root + "dashboard?days=" + days)
      .then((x) => {
        if (live) setStats(x);
      })
      .catch((e) => message.error(e.message));
    api<Models["Usage"][]>(root + "usage?days=" + days)
      .then((x) => {
        if (live) setUsage(x);
      })
      .catch((e) => message.error(e.message));
    return () => {
      live = false;
    };
  }, [days, revision, message]);
  useEffect(() => {
    let live = true;
    api<Models["UsersPage"]>(
      root + "users?page=" + query.page + "&q=" + encodeURIComponent(query.q),
    )
      .then((x) => {
        if (live) list(x);
      })
      .catch((e) => message.error(e.message));
    return () => {
      live = false;
    };
  }, [query, revision, message]);
  async function save(data?: Models["Policy"]) {
    setSaving(true);
    try {
      const next = await api<Models["Options"]>(
        root + "model",
        data ? "PUT" : "DELETE",
        data,
      );
      setOpts(next);
      form.setFieldsValue(next.policy);
      message.success(data ? "已保存，新对话请求生效" : "已恢复部署默认值");
    } catch (e) {
      message.error((e as Error).message);
    } finally {
      setSaving(false);
    }
  }
  async function toggle(user: Models["UserRow"]) {
    try {
      await api(root + "users/" + user.id, "PUT", { disabled: !user.disabled });
      refresh((i) => i + 1);
      message.success("账号状态已更新");
    } catch (e) {
      message.error((e as Error).message);
    }
  }
  return (
    <>
      <h2>
        模型与预算　<Tag>{opts?.custom ? "后台配置" : "部署默认值"}</Tag>
      </h2>
      {opts && !opts.models.length && (
        <Alert type="warning" title="请先在服务端配置模型名和密钥" />
      )}
      {opts && (
        <Form
          layout="vertical"
          form={form}
          onFinish={save}
          disabled={saving || !opts.models.length}
        >
          <Space wrap align="start">
            <Form.Item name="route" label="首选服务">
              <Select
                style={{ minWidth: 130 }}
                options={[
                  { value: "primary", label: "主供应商" },
                  {
                    value: "secondary",
                    label: "备供应商",
                    disabled: !opts.secondary,
                  },
                ]}
                onChange={(v) =>
                  form.setFieldsValue({
                    model:
                      v === "secondary" ? opts.secondary : opts.limits.model,
                    input_price: null,
                    output_price: null,
                  })
                }
              />
            </Form.Item>
            <Form.Item name="failover" valuePropName="checked" label="故障切换">
              <Switch disabled={!opts.secondary || saving} />
            </Form.Item>
            <Form.Item
              label="模型名称"
              name="model"
              rules={[{ required: true }]}
            >
              <Select
                style={{ minWidth: 200 }}
                options={(route === "secondary"
                  ? [opts.secondary]
                  : opts.models
                ).map((value) => ({ value }))}
                onChange={() =>
                  form.setFieldsValue({ input_price: null, output_price: null })
                }
              />
            </Form.Item>
            <Form.Item
              label={"输出上限 · 至多 " + opts.limits.tokens}
              name="tokens"
              rules={[{ required: true }]}
            >
              <InputNumber min={64} max={opts.limits.tokens} precision={0} />
            </Form.Item>
            <Form.Item
              label={"超时秒数 · 至多 " + opts.limits.timeout}
              name="timeout"
              rules={[{ required: true }]}
            >
              <InputNumber min={1} max={opts.limits.timeout} />
            </Form.Item>
            <Form.Item label="输入单价" name="input_price">
              <InputNumber min={0} max={100000} placeholder="选填" />
            </Form.Item>
            <Form.Item label="输出单价" name="output_price">
              <InputNumber min={0} max={100000} placeholder="选填" />
            </Form.Item>
          </Space>
          <p>
            {opts.secondary
              ? "开启切换后，首条输出前遇限流、服务端或网络故障，可将请求交给另一供应商一次。"
              : "如需备用服务，请在部署环境设置 LLM_SECONDARY_MODEL、BASE_URL 和 API_KEY。"}
            单价按人民币元 / 百万 Token
            填写。留空时不估算费用。修改仅对新请求生效。
          </p>
          <Space>
            <Button type="primary" htmlType="submit" loading={saving}>
              保存模型配置
            </Button>
            <Button disabled={!opts.custom || saving} onClick={() => save()}>
              恢复部署默认值
            </Button>
          </Space>
        </Form>
      )}
      <Divider />
      <Space wrap>
        <h2>模型用量</h2>
        <Select
          value={days}
          onChange={period}
          options={[1, 7, 30, 90].map((value) => ({
            value,
            label: "近 " + value + " 天",
          }))}
        />
        <Button onClick={() => refresh((i) => i + 1)}>刷新统计</Button>
      </Space>
      <Table<Models["Usage"]>
        rowKey="model"
        dataSource={usage}
        scroll={{ x: 800 }}
        pagination={false}
        columns={[
          { title: "模型", dataIndex: "model" },
          { title: "已结束", dataIndex: "runs" },
          { title: "失败", dataIndex: "failures" },
          { title: "用量不全", dataIndex: "incomplete" },
          { title: "输入 Token", dataIndex: "inputs" },
          { title: "输出 Token", dataIndex: "outputs" },
          { title: "已计价", dataIndex: "priced" },
          {
            title: "预估费用",
            render: (_, r) =>
              r.estimate == null ? "—" : "¥" + r.estimate.toFixed(6),
          },
        ]}
      />
      <p>
        统计保留会话中已结束的请求，含重试。Token
        仅累计已上报部分。费用只统计用量完整且已有单价的请求，实际扣费以供应商账单为准。
      </p>
      <Divider />
      <Space wrap>
        <h2>对话活跃度 · UTC</h2>
      </Space>
      <p>按保留的请求统计，活跃用户按日去重。未发起请求的日期省略。</p>
      <Table<Models["Activity"]>
        dataSource={stats?.daily}
        rowKey="day"
        scroll={{ x: 850 }}
        columns={[
          { title: "日期", dataIndex: "day" },
          { title: "活跃用户", dataIndex: "users" },
          { title: "会话", dataIndex: "conversations" },
          { title: "请求", dataIndex: "requests" },
          { title: "完成", dataIndex: "completed" },
          { title: "失败或中断", dataIndex: "failed" },
          { title: "切换供应商", dataIndex: "fallback" },
          { title: "均耗时 ms", dataIndex: "elapsed_ms" },
        ]}
      />
      <h3>热门人物 · 按请求数</h3>
      <Table<Models["Popular"]>
        pagination={false}
        dataSource={stats?.people}
        rowKey="name"
        columns={[
          { title: "人物", dataIndex: "name" },
          { title: "对话人数", dataIndex: "users" },
          { title: "请求数", dataIndex: "requests" },
        ]}
      />
      <Divider />
      <Space wrap>
        <h2>账号管理</h2>
        <Input.Search
          allowClear
          placeholder="按邮箱搜索"
          onSearch={(q) => search({ page: 1, q })}
        />
      </Space>
      <Table<Models["UserRow"]>
        rowKey="id"
        scroll={{ x: 700 }}
        dataSource={users?.rows}
        pagination={{
          current: query.page,
          total: users?.total,
          pageSize: 20,
          showSizeChanger: false,
          onChange: (page) => search({ ...query, page }),
        }}
        columns={[
          { title: "邮箱", dataIndex: "email" },
          {
            title: "注册时间",
            render: (_, r) => new Date(r.created_at).toLocaleString("zh-CN"),
          },
          {
            title: "状态",
            render: (_, r) => (
              <Tag color={r.disabled ? "red" : "green"}>
                {r.role === "admin" ? "管理员" : r.disabled ? "已停用" : "正常"}
              </Tag>
            ),
          },
          {
            title: "操作",
            render: (_, r) =>
              r.role === "user" && (
                <Popconfirm
                  title={
                    r.disabled
                      ? "允许用户重新登录？"
                      : "停用账号并注销全部登录？"
                  }
                  onConfirm={() => toggle(r)}
                >
                  <Button danger={!r.disabled}>
                    {r.disabled ? "启用" : "停用"}
                  </Button>
                </Popconfirm>
              ),
          },
        ]}
      />
    </>
  );
}
