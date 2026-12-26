"use client";
import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { Portrait } from "../../shared";
import { T } from "../../language";
import Link from "next/link";
import { useMe, enter } from "../../shell";
import { api, Card, Models } from "@origins/api";

export default function Tables() {
  const { data: user, isLoading } = useMe();
  const router = useRouter();
  const [profiles, people] = useState<Models["Profile"][]>([]);
  const [rooms, list] = useState<Models["Room"][]>([]);
  const [stages, choose] = useState<Record<string, string>>({});
  const [busy, wait] = useState(false),
    [error, fail] = useState("");
  useEffect(() => {
    let live = true;
    api<Card[]>("/persons")
      .then((rows) =>
        Promise.all(
          rows.map((p) => api<Models["Profile"]>("/persons/" + p.slug)),
        ),
      )
      .then((rows) => {
        if (live) people(rows);
      })
      .catch((e) => fail(e.message));
    if (user)
      api<Models["Room"][]>("/rooms")
        .then((rows) => {
          if (live) list(rows);
        })
        .catch((e) => fail(e.message));
    return () => {
      live = false;
    };
  }, [user]);
  async function create() {
    if (!user) return enter("/explore/roundtable");
    wait(true);
    try {
      const room = await api<Models["Discussion"]>("/rooms", "POST", {
        stages: Object.values(stages),
      });
      router.push("/explore/roundtable/" + room.id);
    } catch (e) {
      fail((e as Error).message);
      wait(false);
    }
  }
  async function erase(id: string) {
    if (!confirm("删除整场圆桌及全部发言？")) return;
    try {
      await api("/rooms/" + id, "DELETE");
      list((rows) => rows.filter((r) => r.id !== id));
    } catch (e) {
      fail((e as Error).message);
    }
  }
  const ids = Object.keys(stages);
  return (
    <>
      <div className="kicker">跨时空圆桌　/　AI 模拟</div>
      <h1>
        <T zh="邀请人物入席" en="Choose your speakers" />
      </h1>
      <p>
        <T
          zh="按选择顺序邀请 2 至 4 人，分别设定人生阶段。每轮按席位依次调用模型，按实际用量计费。发言为模拟，不代表人物真实见面。"
          en="Choose 2–4 speakers and a life stage for each. Each speaker uses a separate model call. This is an AI simulation."
        />
      </p>
      {error && <p role="alert">{error}</p>}
      {user && rooms.length > 0 && (
        <section className="entry">
          <h3>
            <T zh="我的圆桌" en="My roundtables" />
          </h3>
          {rooms.map((r) => (
            <div className="row entry" key={r.id}>
              <Link href={"/explore/roundtable/" + r.id}>
                {r.names.join(" · ")}　
                {new Date(r.created_at).toLocaleDateString()} ↗
              </Link>
              <button onClick={() => erase(r.id)}>
                <T zh="删除" en="Delete" />
              </button>
            </div>
          ))}
        </section>
      )}
      <div className="folioGrid">
        {profiles.map((p) => (
          <article key={p.id} className="folio">
            <label className="seat">
              <span aria-hidden="true">
                <Portrait p={p} />
              </span>
              <input
                type="checkbox"
                checked={!!stages[p.id]}
                disabled={busy || (!stages[p.id] && ids.length >= 4)}
                onChange={(e) => {
                  const next = { ...stages };
                  if (e.target.checked) next[p.id] = p.stages.at(-1)!.id;
                  else delete next[p.id];
                  choose(next);
                }}
              />
              　{p.name}　
              <small>
                {stages[p.id] ? "第 " + (ids.indexOf(p.id) + 1) + " 席" : p.era}
              </small>
            </label>
            {stages[p.id] ? (
              <select
                aria-label={p.name + "阶段"}
                value={stages[p.id]}
                onChange={(e) => choose({ ...stages, [p.id]: e.target.value })}
              >
                {p.stages.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.label}
                  </option>
                ))}
              </select>
            ) : (
              <p>{p.coverage}</p>
            )}
          </article>
        ))}
      </div>
      <button
        className="btn solid"
        disabled={busy || isLoading || (!!user && ids.length < 2)}
        onClick={create}
      >
        {user ? (
          <T
            zh={"创建圆桌 · " + ids.length + " 人"}
            en={"Create roundtable · " + ids.length + " speakers"}
          />
        ) : (
          <T zh="登录后创建" en="Sign in to start" />
        )}
      </button>
    </>
  );
}
