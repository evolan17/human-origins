"use client";
import { useEffect, useState } from "react";
import { api } from "@origins/api";

type Methods = { sms: boolean; wechat: boolean; linked: string[] };
const root = "/auth/links";
export default function Linked({ manage = false }: { manage?: boolean }) {
  const [data, set] = useState<Methods>(),
    [phone, number] = useState(""),
    [code, input] = useState(""),
    [challenge, store] = useState(""),
    [pw, change] = useState(""),
    [msg, say] = useState(""),
    [busy, wait] = useState(false);
  async function read() {
    set(await api<Methods>(root));
  }
  useEffect(() => {
    void read().catch(() => {});
  }, []);
  if (!data || (!data.sms && !data.wechat && !data.linked.length)) return null;
  async function act(path: string, remove = false) {
    if (manage && !pw) {
      say("请先填写当前邮箱账号的密码");
      return;
    }
    wait(true);
    say("");
    try {
      const body = manage ? { password: pw } : {};
      if (remove) await api(root + path, "DELETE", body);
      else if (path === "/wechat") {
        const url = await api<string>(root + path, "POST", body);
        location.assign(url);
        return;
      } else if (path === "/sms") {
        store(await api<string>(root + path, "POST", { ...body, phone }));
        say(manage ? "请查收短信" : "若已绑定，请查收短信");
        return;
      } else await api(root + path, "POST", { code, challenge });
      if (!manage) {
        location.replace("/me");
        return;
      }
      await read();
      change("");
      number("");
      input("");
      store("");
      say(remove ? "已解除绑定" : "已绑定");
    } catch (e) {
      say((e as Error).message);
    } finally {
      wait(false);
    }
  }
  const sms = manage && data.linked.includes("sms"),
    wx = manage && data.linked.includes("wechat");
  return (
    <details className="entry">
      <summary>{manage ? "管理其他登录方式" : "使用已绑定的账号登录"}</summary>
      {manage ? (
        <label>
          绑定或解绑时验证密码
          <input
            type="password"
            autoComplete="current-password"
            value={pw}
            onChange={(e) => change(e.target.value)}
          />
        </label>
      ) : (
        <p>首次使用请通过邮箱登录，在我的馆藏中绑定。</p>
      )}
      {sms ? (
        <button
          className="inline"
          disabled={busy}
          onClick={() => act("/sms", true)}
        >
          解绑手机
        </button>
      ) : (
        data.sms && (
          <div>
            <label>
              手机号（含国际区号）
              <input
                type="tel"
                autoComplete="tel"
                value={phone}
                placeholder="+86…"
                onChange={(e) => {
                  number(e.target.value);
                  store("");
                  input("");
                }}
              />
            </label>
            <button
              disabled={busy || !phone}
              className="inline"
              onClick={() => act("/sms")}
            >
              发送短信验证码
            </button>
            {challenge && (
              <div>
                <input
                  aria-label="短信验证码"
                  autoComplete="one-time-code"
                  inputMode="numeric"
                  value={code}
                  onChange={(e) => input(e.target.value)}
                />
                <button
                  disabled={!code || busy}
                  className="inline"
                  onClick={() => act("/confirm")}
                >
                  {manage ? "绑定手机" : "短信登录"}
                </button>
              </div>
            )}
          </div>
        )
      )}
      {(wx || data.wechat) && (
        <p>
          <button
            className="inline"
            disabled={busy}
            onClick={() => act("/wechat", wx)}
          >
            {wx ? "解绑微信" : manage ? "微信扫码绑定" : "微信扫码登录"}
          </button>
        </p>
      )}
      <p role="status">{msg}</p>
    </details>
  );
}
