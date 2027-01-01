"use client";
import { api } from "@origins/api";
import { FormEvent, useEffect, useState } from "react";
import { useMe } from "./shell";
import { Button } from "./ui/button";
import Link from "next/link";
import Linked from "./linked";

type Progress = {
  slug: string;
  name: string;
  state: string;
  time: string;
  changed: boolean;
};
type MyData = {
  verified: boolean;
  mail: boolean;
  history: Progress[];
  memories: Record<string, { label: string; note: string }>;
  recommendations: { slug: string; name: string; reason: string }[];
};
export function SaveReading({ slug }: { slug: string }) {
  const { data: me } = useMe(),
    [msg, say] = useState("");
  const uid = me?.id;
  useEffect(() => {
    if (uid)
      void api("/account/reading", "PUT", { slug, state: "reading" }).catch(
        () => say("未能保存足迹"),
      );
  }, [slug, uid]);
  if (!uid) return null;
  return (
    <div>
      <button
        className="inline"
        onClick={async () => {
          try {
            await api("/account/reading", "PUT", { slug, state: "finished" });
            say("已记录读完");
          } catch (e) {
            say((e as Error).message);
          }
        }}
      >
        标记读完 ✓
      </button>
      <span role="status">{msg}</span>
    </div>
  );
}

export function Export({ id }: { id: string }) {
  const [msg, say] = useState("");
  async function deliver(share: boolean) {
    try {
      const text = await api<string>("/conversations/" + id + "/export");
      if (share) {
        if (
          !confirm("分享内容包含你的提问与回复。确认向所选应用分享本次对话？")
        )
          return;
        if (navigator.share) await navigator.share({ title: "人间来处", text });
        else {
          await navigator.clipboard.writeText(text);
          say("已复制对话，可自行粘贴分享");
        }
      } else {
        const a = document.createElement("a");
        a.href = URL.createObjectURL(
          new Blob([text], { type: "text/plain;charset=utf-8" }),
        );
        a.download = "人间来处-对话.txt";
        a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 1000);
      }
    } catch (e) {
      say((e as Error).message);
    }
  }
  return (
    <div>
      <button className="inline" onClick={() => deliver(false)}>
        导出对话
      </button>
      　
      <button className="inline" onClick={() => deliver(true)}>
        分享
      </button>
      <p role="status">{msg}</p>
    </div>
  );
}
export function Recovery() {
  const [mail, set] = useState(false),
    [msg, say] = useState(""),
    [email, edit] = useState("");
  useEffect(() => {
    void api<{ mail: boolean }>("/auth/methods")
      .then((r) => set(r.mail))
      .catch(() => {});
  }, []);
  if (!mail) return null;
  async function send(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.currentTarget));
    try {
      await api("/auth/reset", "POST", data);
      say("新密码已保存，请重新登录");
    } catch (e) {
      say((e as Error).message);
    }
  }
  return (
    <details className="sheet">
      <summary>忘记密码</summary>
      <form onSubmit={send}>
        <label>
          注册邮箱
          <input
            value={email}
            onChange={(e) => edit(e.target.value)}
            type="email"
            required
          />
        </label>
        <button
          type="button"
          className="inline"
          onClick={async () => {
            try {
              await api("/auth/recover", "POST", { email });
              say("若该邮箱已注册，请查收十分钟内有效的验证码");
            } catch (e) {
              say((e as Error).message);
            }
          }}
        >
          发送找回邮件
        </button>
        <label>
          验证码
          <input name="code" required />
        </label>
        <label>
          新密码
          <input type="password" minLength={10} name="password" required />
        </label>
        <Button>重置密码</Button>
        <p role="status">{msg}</p>
      </form>
    </details>
  );
}
export function Memory({ id, stage }: { id: string; stage: string }) {
  const [note, edit] = useState(""),
    [msg, say] = useState(""),
    [loaded, ready] = useState(false);
  useEffect(() => {
    let alive = true;
    void api<MyData>("/account")
      .then((x) => {
        if (alive) {
          edit(x.memories[stage]?.note ?? "");
          ready(true);
        }
      })
      .catch((e) => say(e.message));
    return () => {
      alive = false;
    };
  }, [stage]);
  async function update(clear: boolean) {
    try {
      if (clear) {
        await api("/account/memory/" + stage, "DELETE");
        edit("");
      } else await api("/account/memory", "PUT", { cid: id, note });
      say(clear ? "已忘记" : "已保存，下轮对话起生效");
    } catch (e) {
      say((e as Error).message);
    }
  }
  return (
    <details className="entry">
      <summary>跨会话偏好</summary>
      <p>
        保存后，同一版本和阶段的普通单人问答会把偏好发给模型。请勿填写隐私信息。
      </p>
      <textarea
        aria-label="对话偏好"
        placeholder="例如，多聊作品，少用典故"
        style={{ width: "100%" }}
        disabled={!loaded}
        maxLength={300}
        value={note}
        onChange={(e) => edit(e.target.value)}
      />
      <button
        disabled={!loaded || !note.trim()}
        className="inline"
        onClick={() => update(false)}
      >
        保存偏好
      </button>
      　
      <button disabled={!loaded} onClick={() => update(true)}>
        忘记
      </button>
      <p role="status">{msg}</p>
    </details>
  );
}
export function Center() {
  const [data, set] = useState<MyData>(),
    [msg, say] = useState(""),
    [pw, change] = useState(""),
    [next, choose] = useState(""),
    [code, fill] = useState("");
  const { data: me } = useMe();
  async function read() {
    set(await api<MyData>("/account"));
  }
  useEffect(() => {
    void read().catch((e) => say(e.message));
  }, []);
  async function run(
    path: string,
    method: string,
    body?: unknown,
    success = "已保存",
  ) {
    try {
      await api(path, method, body);
      if (path === "/account/password" || path === "/account") {
        location.replace("/auth");
        return;
      }
      await read();
      say(success);
    } catch (e) {
      say((e as Error).message);
    }
  }
  if (!data) return <p>{msg}</p>;
  return (
    <section style={{ marginBlock: 32 }}>
      <h2>个人研读</h2>
      {data.recommendations.length > 0 && (
        <div className="entry">
          <h3>循迹再读</h3>
          <p>根据已读、收藏和对话人物推荐</p>
          {data.recommendations.map((x) => (
            <p key={x.slug}>
              <Link className="inline" href={"/people/" + x.slug}>
                {x.name} →
              </Link>
              　{x.reason}
            </p>
          ))}
        </div>
      )}
      <details className="entry">
        <summary>对话偏好　{Object.keys(data.memories).length} 条</summary>
        <p>仅在你主动保存后，才会在相同档案版本、相同阶段的单人对话中使用。</p>
        {Object.entries(data.memories).map(([key, m]) => (
          <div key={key} className="entry">
            <h3>{m.label}</h3>
            <p style={{ overflowWrap: "anywhere" }}>{m.note}</p>
            <button
              className="inline"
              onClick={() =>
                run("/account/memory/" + key, "DELETE", undefined, "已忘记")
              }
            >
              忘记偏好
            </button>
          </div>
        ))}
      </details>
      <details className="entry">
        <summary>
          阅读足迹　{data.history.length} 份　·　已读完{" "}
          {
            data.history.filter((x) => x.state === "finished" && !x.changed)
              .length
          }{" "}
          份
        </summary>
        {!data.history.length && <p>登录后打开人物档案，即可记录阅读进度。</p>}
        {data.history.map((x) => (
          <div key={x.slug} className="entry">
            <Link className="inline" href={"/people/" + x.slug}>
              {x.name}　
              {x.changed
                ? "有新版本"
                : x.state === "finished"
                  ? "已读完"
                  : "继续阅读"}{" "}
              →
            </Link>
            　{new Date(x.time).toLocaleDateString()}　
            <button
              onClick={() =>
                run("/account/reading", "PUT", {
                  slug: x.slug,
                  state: "remove",
                })
              }
            >
              移除
            </button>
          </div>
        ))}
      </details>
      <details className="entry">
        <summary>
          账号设置　·　{data.verified ? "邮箱已验证" : "邮箱未验证"}
        </summary>
        {me?.role === "user" && <Linked manage />}
        {data.mail && !data.verified && (
          <div>
            <button
              className="inline"
              onClick={() =>
                run("/account/request", "POST", {}, "已发送验证邮件")
              }
            >
              发送验证码
            </button>
            　
            <input
              placeholder="邮箱验证码"
              value={code}
              onChange={(e) => fill(e.target.value)}
            />
            <button onClick={() => run("/account/confirm", "POST", { code })}>
              验证邮箱
            </button>
          </div>
        )}
        <label>
          当前密码{" "}
          <input
            type="password"
            autoComplete="current-password"
            value={pw}
            onChange={(e) => change(e.target.value)}
          />
        </label>
        <label>
          {" "}
          新密码{" "}
          <input
            type="password"
            autoComplete="new-password"
            value={next}
            onChange={(e) => choose(e.target.value)}
            placeholder="10 至 128 位"
          />
        </label>
        <div className="volumeLinks">
          <button
            className="inline"
            disabled={next.length < 10 || !pw}
            onClick={() =>
              run("/account/password", "PUT", {
                password: pw,
                new_password: next,
              })
            }
          >
            修改并重新登录
          </button>
          　
          {me?.role === "user" && (
            <button
              style={{ color: "#ffae91" }}
              disabled={!pw}
              onClick={() => {
                if (
                  confirm(
                    "确认永久注销？对话、笔记、收藏、阅读记录与偏好将删除，会员无法再用，保留去标识化账务记录。",
                  )
                )
                  void run("/account", "DELETE", { password: pw });
              }}
            >
              注销账号
            </button>
          )}
        </div>
      </details>
      <p role="status">{msg}</p>
    </section>
  );
}
