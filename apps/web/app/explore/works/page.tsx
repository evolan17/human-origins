import { T } from "../../language";
import Link from "next/link";
import { api, Models, Card } from "@origins/api";
export const metadata = { title: "作品馆" };
export default async function Page({
  searchParams,
}: {
  searchParams: Promise<{ q?: string; era?: string }>;
}) {
  const { q = "", era = "" } = await searchParams;
  const [works, people] = await Promise.all([
    api<Models["Source"][]>(
      "/library/works?" + new URLSearchParams({ q: q.slice(0, 80), era }),
    ),
    api<Card[]>("/persons"),
  ]);
  return (
    <>
      <div className="kicker">
        <T zh="馆藏目录　/　作品与文献" en="Collection · Sources" />
      </div>
      <h1>
        <T zh="作品馆" en="Works" />
      </h1>
      <form className="search">
        <input
          name="q"
          type="search"
          aria-label="搜索作品"
          placeholder="作品、作者、人物或原文"
          maxLength={80}
          defaultValue={q}
          key={q}
        />
        <input type="hidden" name="era" value={era} />
        <button>
          <T zh="检索" en="Search" />
        </button>
      </form>
      <div className="choices">
        {["", ...new Set(people.map((p) => p.era))].map((v) => (
          <Link
            key={v}
            aria-current={era === v}
            href={"/explore/works?" + new URLSearchParams({ q, era: v })}
          >
            {v || <T zh="全部时期" en="All periods" />}
          </Link>
        ))}
      </div>
      <p>
        {works.length}{" "}
        <T
          zh="部作品与文献 · 按成文年排列，未定年置后"
          en="works · Chronological, undated works last"
        />
      </p>
      <div className="folioGrid">
        {works.map((w) => (
          <article key={w.id} className="folio">
            <small>
              {w.author}　·　{w.original_date}
            </small>
            <h3>
              <Link href={"/sources/" + w.id}>《{w.title}》</Link>
            </h3>
            <blockquote>
              {w.passages.find((p) => p.content.includes(q))?.content ||
                w.passages[0].content}
            </blockquote>
            <p>
              <T zh="关联档案　" en="People · " />
              {w.people.map((p) => (
                <Link key={p.id} href={"/people/" + p.slug}>
                  {p.name} ↗　
                </Link>
              ))}
            </p>
            <Link className="proof" href={"/sources/" + w.id}>
              <T
                zh={"核对 " + w.passages.length + " 处原文及版本 →"}
                en={"View " + w.passages.length + " excerpts and edition →"}
              />
            </Link>
          </article>
        ))}
      </div>
    </>
  );
}
