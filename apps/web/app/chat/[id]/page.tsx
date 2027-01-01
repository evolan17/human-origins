"use client";
import { useState, useEffect, useRef, useCallback, FormEvent } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { create } from "zustand";
import {
  BookOpen,
  PanelLeft,
  Send,
  Square,
  X,
  RotateCcw,
  ArrowUpRight,
} from "lucide-react";
import { api, ApiError, Models, Profile } from "@origins/api";
import {
  RealtimeClient,
  Status,
  Frame,
} from "../../../../../packages/realtime/client";
import { enter } from "../../shell";
import { Portrait, PortraitCredit } from "../../shared";
import Stages from "../../stages";
import { Button } from "../../ui/button";
import "./chat.css";
import { Export, Memory } from "../../personal";
import { Translate } from "../../translate";
import { VoiceOptions } from "../../guide";
import { Dictate, ReadAloud, T, Gloss, useEnglish } from "../../language";

type Chat = Models["Chat"];
type Block = Models["Block"];
type Ref = Models["Ref"];
type Letter = Models["Letter"];
type Drawer = "left" | "right" | "";
const useDrawer = create<{ side: Drawer; open: (side: Drawer) => void }>(
  (set) => ({ side: "", open: (side) => set({ side }) }),
);
const labels = {
  user: "我",
  fact: "史料记载",
  quote: "原文摘录",
  unknown: "未知 / 争议",
  simulation: "人物模拟 · AI",
  reflection: "人物回应 · 模拟",
};
function Bubble({
  b,
  show,
  slug,
}: {
  slug: string;
  b: Block;
  show: (r: Ref) => void;
}) {
  const english = useEnglish();
  const summary = b.citations[0]?.english;
  return (
    <div className={"bubble " + b.kind}>
      <small>
        {english
          ? {
              user: "You",
              simulation: "AI simulation",
              reflection: "In character · simulation",
              quote: "Original text",
              fact: "Evidence",
              unknown: "Unknown / disputed",
            }[b.kind]
          : labels[b.kind]}
      </small>
      <p>{b.text}</p>
      {b.kind !== "user" && (
        <>
          <Gloss text={summary ? "Evidence note · " + summary : null} />
          <ReadAloud
            text={b.text}
            slug={slug}
            translation={b.kind === "fact" ? summary : null}
          />
        </>
      )}
      <Translate text={b.text} />
      {b.citations.map((r, i) => (
        <button key={r.id} onClick={() => show(r)}>
          <BookOpen size={14} />[{i + 1}]{" "}
          {r.disputed ? (r.relation === "refutes" ? "反驳 · " : "支持 · ") : ""}
          {r.locator}
        </button>
      ))}
    </div>
  );
}
function Content({ id }: { id: string }) {
  const en = useEnglish();
  const [chat, setChat] = useState<Chat>(),
    [profile, setProfile] = useState<Profile>();
  const [letters, setLetters] = useState<Letter[]>([]),
    [blocks, stream] = useState<Block[]>([]);
  const [progress, stage] = useState(""),
    [status, connect] = useState<Status>("连接中"),
    [error, fail] = useState("");
  const [active, track] = useState(""),
    [draft, set] = useState(""),
    [pending, queue] = useState(""),
    [selected, select] = useState<Ref>();
  const { side, open } = useDrawer(),
    client = useRef<RealtimeClient | null>(null);
  const log = useRef<HTMLDivElement>(null),
    aside = useRef<HTMLElement>(null);
  const path = "/conversations/" + id;
  const failed = useCallback((e: unknown) => {
    if (e instanceof ApiError && e.status === 401)
      return enter(location.pathname);
    fail((e as Error).message);
  }, []);
  useEffect(() => {
    let mounted = true,
      epoch = 0;
    open("");
    const refresh = async () => {
      const n = ++epoch;
      try {
        const data = await api<Chat>(path);
        const list = await api<Letter[]>(path + "/messages");
        if (!mounted || epoch !== n) return;
        setChat(data);
        setLetters(list);
        queue("");
        select(undefined);
        const r = data.active;
        if (r) {
          track(r.id);
          stream(r.result);
          stage(r.cancel_requested ? "正在取消" : "正在恢复");
          socket.resume(r.id, r.sequence);
        } else {
          track("");
          stage("");
          stream([]);
          socket.settled();
        }
        if (data.available)
          api<Profile>("/persons/" + data.person.slug)
            .then((p) => {
              if (mounted) setProfile(p);
            })
            .catch(failed);
      } catch (e) {
        failed(e);
      }
    };
    function receive(e: Frame) {
      const p = e.payload;
      if (e.type === "message.accepted" && e.run_id) {
        track(e.run_id);
        stage("等待处理");
      } else if (e.type === "agent.progress") stage(String(p.stage));
      else if (e.type === "message.block")
        stream((bs) => [...bs, p.block as Block]);
      else if (e.type === "error") {
        fail(String(p.detail));
        void refresh();
      } else if (
        ["agent.completed", "agent.failed", "agent.cancelled"].includes(e.type)
      )
        void refresh();
      else if (e.type === "snapshot.required" && e.run_id) {
        api<Models["Snapshot"]>("/runs/" + e.run_id)
          .then((r) => {
            if (!mounted) return;
            if (["running", "queued"].includes(r.state)) {
              track(r.id);
              stream(r.result);
              socket.resume(r.id, r.sequence);
            } else void refresh();
          })
          .catch(failed);
      }
    }
    const socket = new RealtimeClient(id, connect, receive);
    client.current = socket;
    refresh().then(() => {
      if (mounted) socket.connect();
    });
    return () => {
      mounted = false;
      socket.close();
    };
  }, [id, path, failed, open]);
  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [letters, blocks, pending, progress]);
  const busy = !!active || !!pending;
  function ask(text: string) {
    if (busy || !text.trim() || !chat?.available || status !== "已连接") return;
    if (client.current?.ask(text.trim())) {
      set("");
      queue(text.trim());
      stage("正在发送");
      fail("");
      select(undefined);
    }
  }
  const submit = (e: FormEvent) => {
    e.preventDefault();
    ask(draft);
  };
  const show = (r: Ref) => {
    select(r);
    open("right");
    if (aside.current) aside.current.scrollTop = 0;
  };
  if (!chat)
    return (
      <main className="empty">
        {error || "正在读取会话…"}　<Link href="/me">我的馆藏</Link>
      </main>
    );
  const p = chat.person;
  const latest = [...letters.flatMap((l) => l.content), ...blocks]
    .flatMap((b) => b.citations)
    .at(-1);
  const r = selected || latest;
  return (
    <main className={"room show-" + side}>
      {side && (
        <button
          className="shade"
          aria-label="关闭抽屉"
          onClick={() => open("")}
        />
      )}
      <aside className="left">
        <button
          className="dismiss"
          onClick={() => open("")}
          aria-label="关闭档案"
        >
          <X />
        </button>
        <Portrait p={p} />
        <PortraitCredit p={p} />
        <h2>{p.name}</h2>
        <small>
          {p.era}　{p.identity}
        </small>
        <p>{p.bio}</p>
        <VoiceOptions slug={p.slug} />
        {letters.length > 0 && <Export id={chat.id} />}
        <Memory key={chat.id} id={chat.id} stage={chat.stage.id} />
        {profile && <Stages p={profile} compact current={chat.stage.id} />}
        <Link className="inline" href="/me">
          <T zh="历史对话" en="History" /> <ArrowUpRight size={16} />
        </Link>
      </aside>
      <section className="center">
        <div className="topline row">
          <button
            className="panel"
            aria-label="人物档案"
            onClick={() => open("left")}
          >
            <PanelLeft />
          </button>
          <div>
            <strong>
              {p.name} · {chat.stage.label}
            </strong>
            <small>
              {en ? "AI simulation" : "AI 人物模拟"}　·　
              {en && status === "已连接" ? "Connected" : status}　·　
              {en ? "Profile" : "档案"} v{p.revision}
            </small>
          </div>
          <button
            className="panel"
            aria-label="史料观察员"
            onClick={() => open("right")}
          >
            <BookOpen />
          </button>
        </div>
        <div className="transcript" ref={log} aria-live="polite">
          {letters.length === 0 && !pending && (
            <div className="intro">
              <div className="kicker">
                <T zh="相遇于此" en="Across time" />
              </div>
              <h2>{en ? "Talk to " + p.name : "与" + p.name + "对话"}</h2>
              <p>{chat.stage.description}</p>
              <p>
                <T
                  zh="台词由 AI 模拟。观察员提供有据记载，点按引文可核对原文。"
                  en="Dialogue is simulated. Select a citation to check the original source."
                />
              </p>
            </div>
          )}
          {letters.map((l) => (
            <div key={l.id}>
              {l.content.map((b, i) => (
                <Bubble key={i} b={b} show={show} slug={p.slug} />
              ))}
              {l.role === "user" && l.failure && (
                <div className="warning">
                  {l.failure}
                  <button
                    disabled={busy || status !== "已连接"}
                    onClick={() => ask(l.content[0].text)}
                  >
                    <RotateCcw size={14} />
                    <T zh="重试" en="Retry" />
                  </button>
                </div>
              )}
            </div>
          ))}
          {pending && (
            <div className="bubble user">
              <small>我</small>
              <p>{pending}</p>
            </div>
          )}
          {blocks.map((b, i) => (
            <Bubble key={i} b={b} show={show} slug={p.slug} />
          ))}
          {progress && <p className="note">{progress}…</p>}
          {error && <p role="alert">{error}</p>}
          {status === "登录已过期" && (
            <button onClick={() => enter(location.pathname)}>重新登录</button>
          )}
        </div>
        <form onSubmit={submit} className="composer">
          <textarea
            disabled={!chat.available}
            aria-label="输入问题"
            maxLength={1200}
            rows={2}
            placeholder={
              chat.available
                ? en
                  ? "Ask a question…"
                  : "想问些什么？"
                : en
                  ? "Profile withdrawn"
                  : "该档案已撤回"
            }
            value={draft}
            onChange={(e) => set(e.target.value)}
            onKeyDown={(e) => {
              if (
                e.key === "Enter" &&
                !e.shiftKey &&
                !e.nativeEvent.isComposing
              ) {
                e.preventDefault();
                ask(draft);
              }
            }}
          />
          <div className="row">
            {!busy && chat.available ? (
              <Dictate value={draft} change={set} />
            ) : (
              <small>
                <T zh="AI 模拟" en="AI simulation" />
              </small>
            )}
            {busy ? (
              <Button
                type="button"
                disabled={!active || progress === "正在取消"}
                onClick={() => {
                  client.current?.cancel();
                  stage("正在取消");
                }}
              >
                <Square size={15} />
                <T zh="停止" en="Stop" />
              </Button>
            ) : (
              <Button
                type="submit"
                disabled={status !== "已连接" || !draft.trim()}
              >
                <Send size={16} />
                <T zh="发送" en="Send" />
              </Button>
            )}
          </div>
        </form>
      </section>
      <aside className="right" ref={aside}>
        <button
          className="dismiss"
          onClick={() => open("")}
          aria-label="关闭史料"
        >
          <X />
        </button>
        <h3>
          <T zh="历史观察员" en="Historian" />
        </h3>
        <p className="note">
          <T
            zh="以现代视角查验出处"
            en="Review the evidence from a modern perspective"
          />
        </p>
        {r ? (
          <div className="citation">
            <small>
              {r.disputed
                ? r.relation === "refutes"
                  ? "争议主张 · 反驳材料"
                  : "争议主张 · 支持材料"
                : "史料记载"}
            </small>
            <p>{r.body}</p>
            <small>原文摘录 · {r.locator}</small>
            <blockquote>{r.content}</blockquote>
            <p>
              {r.author}《{r.title}》
            </p>
            {profile?.claims.some((c) =>
              c.evidence.some((e) => e.id === r.id),
            ) ? (
              <a
                href={"/sources/" + r.edition_id + "#p-" + r.id}
                target="_blank"
                rel="noreferrer"
              >
                <T zh="查阅原文" en="Read original" /> ↗
              </a>
            ) : (
              <small>
                <T zh="会话存档引用" en="Archived citation" />
              </small>
            )}
          </div>
        ) : (
          <p>
            <T
              zh="尚未引用史料。点击对话中的出处，可在这里核对主张和对应的文字。"
              en="Select a citation in the conversation to view the claim and its source."
            />
          </p>
        )}
        {profile && profile.version_id === p.version_id && (
          <div className="shelf">
            <h4>
              <T zh="关联史料" en="Sources" />
            </h4>
            {profile.claims.flatMap((c) =>
              c.evidence.map((e) => (
                <button
                  key={c.id + e.id}
                  onClick={() =>
                    show({
                      ...e,
                      claim_id: c.id,
                      body: c.body,
                      disputed: c.status === "disputed",
                    })
                  }
                >
                  <BookOpen size={15} />
                  {e.locator}
                </button>
              )),
            )}
          </div>
        )}
      </aside>
    </main>
  );
}
export default function Page() {
  const { id } = useParams<{ id: string }>();
  return <Content id={id} key={id} />;
}
