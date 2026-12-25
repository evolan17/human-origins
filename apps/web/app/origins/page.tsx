import { T } from "../language";
import Link from "next/link";
import { ArrowUpRight } from "lucide-react";
import Graph from "./printing/graph";
import { api, Models } from "@origins/api";
export const metadata = { title: "万物溯源" };
export default async function Page({
  searchParams,
}: {
  searchParams: Promise<{ q?: string }>;
}) {
  const q = ((await searchParams).q || "").trim().slice(0, 80);
  const graph = q
    ? await api<Models["Topic"]>("/library/trace?q=" + encodeURIComponent(q))
    : null;
  const topics = await api<Models["Summary"][]>("/origins");
  return (
    <main className="wrap page">
      <div className="kicker">
        <T zh="馆藏专题" en="Curated topics" />
      </div>
      <h1>
        <T zh="万物溯源" en="Origins" />
      </h1>
      <p className="lead">沿人物、作品与器物之间的联系，回到记述它们的原文。</p>
      <form className="search" style={{ margin: "22px 0" }}>
        <input
          type="search"
          name="q"
          key={q}
          defaultValue={q}
          aria-label="溯源主题"
          placeholder="检索馆藏主题，如风雨、印刷"
          maxLength={80}
          required
        />
        <button>
          <T zh="溯源" en="Trace" />
        </button>
      </form>
      {graph &&
        (graph.nodes.length ? (
          <section>
            <h2>{graph.title}</h2>
            <Graph key={q} data={graph} />
          </section>
        ) : (
          <p>馆藏中还没有可核对的相关记录。</p>
        ))}
      <h2>
        <T zh="编研专题" en="Curated topics" />
      </h2>
      <div className="topicShelf">
        {topics.map((topic, i) => (
          <Link key={topic.slug} href={"/origins/" + topic.slug}>
            <div className="row">
              <small>专题 {String(i + 1).padStart(2, "0")}</small>
              <ArrowUpRight />
            </div>
            <h2>{topic.title}</h2>
            <p>{topic.question}</p>
            <small>{topic.relations} 条有据关系　→</small>
          </Link>
        ))}
      </div>
      {!topics.length && <p>暂无可查阅的专题。</p>}
    </main>
  );
}
