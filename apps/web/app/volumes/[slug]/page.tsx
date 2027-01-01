import { api, Card, Models } from "@origins/api";
import { notFound } from "next/navigation";
import Link from "next/link";
import { People } from "../../shared";
import "../../ming/ming.css";
export default async function Page({
  params,
  searchParams,
}: {
  params: Promise<{ slug: string }>;
  searchParams: Promise<{ theme?: string; q?: string }>;
}) {
  const { slug } = await params,
    { theme = "", q = "" } = await searchParams;
  const books = await api<Models["Volume"][]>("/library/volumes");
  const book = books.find((b) => b.slug === slug),
    era = book?.era || (slug.startsWith("period-") ? slug.slice(7) : "");
  if (!era) notFound();
  const people = await api<Card[]>("/persons?" + new URLSearchParams({ era }));
  if (!book && !people.length) notFound();
  const list = (book?.events || []).filter(
    (e) =>
      (!theme || e.theme === theme) &&
      [e.title, e.body, e.year, e.source].join("").includes(q),
  );
  return (
    <main className="ming">
      <div className="wrap">
        <Link className="crumb" href="/volumes">
          ←　历代分卷
        </Link>
        <section className="mingTitle">
          <h1>{book?.title || era + "卷"}</h1>
          <p>{book?.intro || "从人物档案出发，对读这一时期的史料与作品。"}</p>
        </section>
        {slug === "ming" && (
          <div className="volumeLinks">
            <Link href="/ming">人物列传</Link>
            <Link href="/ming/lineage">帝王世系</Link>
            <Link href="/ming/atlas">疆域与航路</Link>
            <a
              href="https://www.clcn.net.cn/resources/default/detail?id=20"
              target="_blank"
              rel="noreferrer"
            >
              明清实录 · 馆藏指引 ↗
            </a>
          </div>
        )}
        {people.length > 0 && <People people={people} />}
        {book?.events.length ? (
          <section style={{ marginTop: 38 }}>
            <h2>大事年表</h2>
            <form className="volumeLinks" style={{ alignItems: "center" }}>
              <select
                aria-label="专题"
                name="theme"
                defaultValue={theme}
                className="entry"
              >
                <option value="">全部专题</option>
                {Array.from(new Set(book.events.map((x) => x.theme))).map(
                  (t) => (
                    <option key={t}>{t}</option>
                  ),
                )}
              </select>
              <input
                name="q"
                defaultValue={q}
                aria-label="查找事件"
                placeholder="年份、人物或事件"
              />
              <button className="inline">筛选年表 →</button>
            </form>
            {!list.length && <p>本卷没有匹配的条目。</p>}
            {list.map((e, i) => (
              <article key={i} className="moment">
                <strong>
                  {e.year} 年　·　{e.theme}
                </strong>
                <h3>{e.title}</h3>
                <p>{e.body}</p>
                <div className="volumeLinks">
                  <a href={e.url} target="_blank" rel="noreferrer">
                    {e.source} ↗
                  </a>
                  {e.slug && (
                    <Link href={"/people/" + e.slug}>人物与史料 →</Link>
                  )}
                </div>
              </article>
            ))}
          </section>
        ) : (
          <Link className="inline" href="/explore/timeline">
            在全球时间轴对读 →
          </Link>
        )}
      </div>
    </main>
  );
}
