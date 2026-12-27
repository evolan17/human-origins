"use client";
import { useParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Dictate, Gloss, T, ReadAloud } from "../../../language";
import { Translate } from "../../../translate";
import Link from "next/link";
import { api, Models, ApiError } from "@origins/api";
import {
  RealtimeClient,
  Status,
} from "../../../../../../packages/realtime/client";
import { enter } from "../../../shell";
import { Evidence } from "../../../shared";

type Room = Models["Discussion"];
function Blocks({ blocks, slug }: { blocks: Models["Block"][]; slug: string }) {
  return (
    <>
      {blocks.map((b, k) => (
        <div key={k}>
          <small>
            {
              {
                simulation: "人物模拟",
                reflection: "人物回应 · 模拟",
                quote: "原文",
                fact: "观察员",
                unknown: "未知或争议",
                user: "提问",
              }[b.kind]
            }
          </small>
          <p>{b.text}</p>
          <Gloss text={b.citations[0]?.english} />
          <ReadAloud text={b.text} slug={slug} />
          <Translate text={b.text} />
          {b.citations.map((p) => (
            <Evidence key={p.id} proof={p} />
          ))}
        </div>
      ))}
    </>
  );
}
export default function Meeting() {
  const { id } = useParams<{ id: string }>();
  const [room, setRoom] = useState<Room>(),
    [draft, set] = useState(""),
    [error, fail] = useState("");
  const [status, connect] = useState<Status>("连接中");
  const [stream, show] = useState<Models["Block"][]>([]),
    [busy, wait] = useState(false),
    [canStop, stop] = useState(false);
  const socket = useRef<RealtimeClient | null>(null),
    auto = useRef(false);
  const [reload, refresh] = useState(0);
  useEffect(() => {
    let live = true;
    let client: RealtimeClient;
    async function load() {
      try {
        const current = await api<Room>("/rooms/" + id);
        if (!live) return;
        const idx = current.completed % current.seats.length;
        const seat = current.seats[idx],
          active = seat.active;
        const following =
          auto.current &&
          idx > 0 &&
          !active &&
          current.seats.every((s) => s.available);
        if (!following) auto.current = false;
        setRoom(current);
        show(active?.result || []);
        wait(!!active || following);
        stop(!!active);
        client = new RealtimeClient(
          seat.id,
          (s) => {
            if (!live) return;
            connect(s);
            if (s === "登录已过期" || s === "连接数超限") {
              wait(false);
              auto.current = false;
              fail(s);
            }
          },
          (e) => {
            if (!live) return;
            if (e.type === "message.accepted") stop(true);
            if (e.type === "message.block")
              show((prev) => [...prev, e.payload.block as Models["Block"]]);
            if (
              [
                "agent.completed",
                "agent.cancelled",
                "agent.failed",
                "snapshot.required",
                "error",
              ].includes(e.type)
            ) {
              if (e.type !== "agent.completed") auto.current = false;
              if (e.type === "error") fail(String(e.payload.detail));
              client.close();
              refresh((n) => n + 1);
            }
          },
        );
        socket.current = client;
        if (active) client.resume(active.id, active.sequence);
        else if (following) client.ask(current.question, current.completed);
        client.connect();
      } catch (e) {
        if (live) {
          if (e instanceof ApiError && e.status === 401)
            return enter(location.pathname);
          fail((e as Error).message);
          wait(false);
          auto.current = false;
        }
      }
    }
    void load();
    return () => {
      live = false;
      client?.close();
      socket.current = null;
    };
  }, [id, reload]);
  if (!room) return <p role="status">{error || "正在读取圆桌…"}</p>;
  const next = room.seats[room.completed % room.seats.length];
  const q = room.question || draft.trim();
  const ready = room.seats.every((s) => s.available);
  return (
    <>
      <Link href="/explore/roundtable">
        <T zh="← 我的圆桌" en="← My roundtables" />
      </Link>
      <h1>
        <T zh="跨时空圆桌" en="Roundtable" />
      </h1>
      <p>
        <T zh="AI 模拟" en="AI simulation" />
        　·　{status}　·　
        <T
          zh="每位参与者仅引用本人的阶段资料。"
          en="Each speaker draws on evidence for their own life stage."
        />
      </p>
      <div className="folioGrid">
        {room.seats.map((s) => (
          <Link className="folio" key={s.id} href={"/people/" + s.person.slug}>
            <h3>{s.person.name}</h3>
            <small>{s.stage.label}</small>
          </Link>
        ))}
      </div>
      {room.turns.map((t, i) => (
        <article className="folio" style={{ marginBlock: 14 }} key={i}>
          {t.seat === 0 && <h3>{t.question}</h3>}
          <strong>{room.seats[t.seat].person.name}</strong>
          {t.response ? (
            <Blocks
              blocks={t.response.content}
              slug={room.seats[t.seat].person.slug}
            />
          ) : t.failure ? (
            <p>{t.failure}</p>
          ) : (
            <p>等待发言…</p>
          )}
        </article>
      ))}
      {busy && (
        <article className="folio" aria-live="polite">
          <h3>{next.person.name} · 正在发言</h3>
          <Blocks blocks={stream} slug={next.person.slug} />
        </article>
      )}
      {error && (
        <p role="alert">
          {error}　
          <button
            onClick={() => {
              fail("");
              refresh((n) => n + 1);
            }}
          >
            重新连接
          </button>
        </p>
      )}
      {!ready ? (
        <p>参与档案已撤回，本场暂停。</p>
      ) : (
        <form
          className="folio"
          onSubmit={(e) => {
            e.preventDefault();
            if (!q || busy || status !== "已连接") return;
            if (socket.current?.ask(q, room.completed)) {
              auto.current = true;
              wait(true);
              stop(false);
              fail("");
              set("");
            }
          }}
        >
          <label>
            <T zh="本轮议题　·　下一席" en="Topic · Next speaker" />{" "}
            {next.person.name}
          </label>
          {room.question ? (
            <p>{room.question}</p>
          ) : (
            <textarea
              aria-label="圆桌议题"
              disabled={busy}
              value={draft}
              maxLength={1200}
              rows={2}
              placeholder="例如，风雨在你们的作品中意味着什么？"
              onChange={(e) => set(e.target.value)}
            />
          )}
          {!busy && !room.question && <Dictate value={draft} change={set} />}
          {busy ? (
            <button
              className="btn solid"
              type="button"
              disabled={!canStop}
              onClick={() => {
                auto.current = false;
                socket.current?.cancel();
              }}
            >
              <T zh="停止本轮" en="Stop round" />
            </button>
          ) : (
            <button className="btn solid" disabled={!q || status !== "已连接"}>
              {room.question ? (
                <T zh="继续本轮" en="Continue round" />
              ) : (
                <T zh="依次发言" en="Start round" />
              )}
            </button>
          )}
        </form>
      )}
    </>
  );
}
