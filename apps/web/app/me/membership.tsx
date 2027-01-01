"use client";
import { useEffect, useState } from "react";
import { api, Models } from "@origins/api";
import { T, useEnglish } from "../language";
import { Button } from "../ui/button";

type Member = Models["Membership"];
export default function Membership() {
  const en = useEnglish();
  const [data, show] = useState<Member>(),
    [note, edit] = useState(""),
    [busy, wait] = useState(false),
    [error, fail] = useState(""),
    [returned, back] = useState(false);
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    let active = true;
    back(new URLSearchParams(location.search).has("checkout"));
    api<Member>("/membership")
      .then((x) => {
        if (active) {
          show(x);
          edit(x.notebook);
          setRevision(x.revision);
        }
      })
      .catch((e) => {
        if (active) fail(e.message);
      });
    return () => {
      active = false;
    };
  }, []);
  async function act(
    action:
      | "checkin"
      | "redeem"
      | "note"
      | "checkout"
      | "refresh"
      | "subscribe"
      | "portal",
    body = note,
  ) {
    wait(true);
    fail("");
    try {
      const path = "/membership/" + action;
      if (
        action === "checkout" ||
        action === "subscribe" ||
        action === "portal"
      ) {
        const url = await api<string>(path, "POST", {
          request_id: crypto.randomUUID(),
        });
        location.assign(url);
        return;
      }
      const next =
        action === "refresh"
          ? await api<Member>("/membership")
          : action === "note"
            ? await api<Member>(path, "PUT", { body, revision })
            : await api<Member>(
                path,
                "POST",
                action === "redeem"
                  ? { request_id: crypto.randomUUID() }
                  : undefined,
              );
      if (action === "note") {
        edit(next.notebook);
        setRevision(next.revision);
      }
      show(next);
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  if (!data) return <p role="alert">{error}</p>;
  return (
    <section
      style={{
        background: "linear-gradient(120deg,#143140,#101e29)",
        border: "1px solid #745e395e",
        borderRadius: 14,
        padding: "clamp(16px,3vw,32px)",
        marginBlock: 24,
      }}
    >
      <div className="kicker">
        {data.active ? (
          <T zh="研读会员" en="Reader membership" />
        ) : (
          <T zh="研读积分" en="Reader points" />
        )}
      </div>
      <h2>
        {data.points} <T zh="积分" en="points" />
      </h2>
      {returned && (
        <p>
          <T
            zh="已从结账页返回。到账以支付确认后的有效期为准。"
            en="Back from checkout. Refresh after payment confirmation."
          />
          <button
            className="inline"
            onClick={() => act("refresh")}
            disabled={busy}
          >
            <T zh="刷新状态" en="Refresh" />
          </button>
        </p>
      )}
      {data.active && data.expires && (
        <p>
          <T zh="有效期至" en="Valid until" />{" "}
          {new Date(data.expires).toLocaleString(en ? "en" : "zh-CN")}
        </p>
      )}
      <p className="note">
        <T
          zh={`每日签到可得 ${data.reward} 分，按 UTC 日期结算。${data.cost} 分兑换 ${data.days} 天会员，可编辑私人研读笔记，到期后仍可阅读和清空。`}
          en={`Earn ${data.reward} points per UTC day. Redeem ${data.cost} points for ${data.days} days of private notebook editing. Reading and clearing remain available.`}
        />
      </p>
      <div
        style={{ display: "flex", gap: 12, flexWrap: "wrap", marginBlock: 20 }}
      >
        <Button disabled={busy || data.checked} onClick={() => act("checkin")}>
          {data.checked ? (
            <T zh="今日已签到" en="Checked in" />
          ) : (
            <T zh="每日签到" en="Check in" />
          )}
        </Button>
        <Button
          variant="outline"
          disabled={busy || data.points < data.cost}
          onClick={() => act("redeem")}
        >
          <T zh="积分兑换会员" en="Redeem points" />
        </Button>
        {data.subscription && (
          <Button
            disabled={busy}
            variant="outline"
            onClick={() => act("subscribe")}
          >
            <T
              zh="自动续订 · 前往 Stripe 查看周期与价格"
              en="Recurring plan · View on Stripe"
            />
          </Button>
        )}
        {data.portal && (
          <Button
            disabled={busy}
            variant="outline"
            onClick={() => act("portal")}
          >
            <T zh="管理订阅与取消续订" en="Manage or cancel subscription" />
          </Button>
        )}
        {data.checkout && (
          <Button
            disabled={busy}
            variant="outline"
            onClick={() => act("checkout")}
          >
            <T
              zh="单次购买 30 天 · 前往 Stripe 查看价格"
              en="30-day pass · View price on Stripe"
            />
          </Button>
        )}
      </div>
      {data.subscription && (
        <p className="note">
          订阅权益截至账单周期末，重叠时间不重复累计。关闭续订请前往订阅管理。
        </p>
      )}
      {error && <p role="alert">{error}</p>}
      {(data.active || data.notebook) && (
        <div>
          <label>
            <T zh="研读笔记" en="Personal notebook" />
            <textarea
              value={note}
              rows={5}
              maxLength={10000}
              style={{ width: "100%", display: "block", marginBlock: 12 }}
              readOnly={!data.active}
              onChange={(e) => edit(e.target.value)}
            />
          </label>
          {data.active && (
            <Button
              disabled={busy || note === data.notebook}
              onClick={() => act("note")}
            >
              <T zh="保存笔记" en="Save notes" />
            </Button>
          )}
          {data.notebook && (
            <button
              style={{ marginInline: 18 }}
              disabled={busy}
              onClick={() => {
                if (confirm(en ? "Clear all notes?" : "确认清空全部研读笔记？"))
                  act("note", "");
              }}
            >
              <T zh="清空" en="Clear" />
            </button>
          )}
        </div>
      )}
      {!!data.recent.length && (
        <details style={{ marginTop: 14 }}>
          <summary style={{ cursor: "pointer" }}>
            <T zh="最近记录" en="Recent activity" />
          </summary>
          {data.recent.map((x) => (
            <p key={x.created_at} className="note">
              {new Date(x.created_at).toLocaleString(en ? "en" : "zh-CN")}　
              {x.kind === "checkin" ? (
                <T zh="签到" en="Check-in" />
              ) : x.kind === "subscription" ? (
                <T zh="订阅账单" en="Subscription" />
              ) : x.kind === "checkout" ? (
                <T zh="购买会员" en="Pass purchase" />
              ) : (
                <T zh="积分兑换" en="Redemption" />
              )}
              　{x.points > 0 ? "+" : ""}
              {x.points}
              {!!x.refunded && (
                <T zh=" · 有退款记录" en=" · Refunded in part or full" />
              )}
            </p>
          ))}
        </details>
      )}
    </section>
  );
}
