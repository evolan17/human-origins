import { api, Models } from "@origins/api";
import { T, Gloss } from "../language";
import Link from "next/link";
import { Evidence } from "../shared";
export const metadata = { title: "馆藏探索" };
export default async function Explore({
  searchParams,
}: {
  searchParams: Promise<{ q?: string }>;
}) {
  const q = ((await searchParams).q || "").trim().slice(0, 80);
  const hits = q
    ? await api<Models["Finding"][]>(
        "/library/search?q=" + encodeURIComponent(q),
      )
    : [];
  return (
    <>
      <div className="kicker">
        <T zh="馆藏探索　/　原文与主张" en="Explore · Evidence" />
      </div>
      <h1>
        <T zh="从一个问题出发" en="Start with a question" />
      </h1>
      <p className="lead">
        <T
          zh="输入作品、词句或问题，按原文、概念和语义相似度查找记载。点开出处可核对原文。"
          en="Find passages by text, concept or semantic similarity. Follow each source to verify the evidence."
        />
      </p>
      <form className="search">
        <input
          aria-label="检索证据"
          type="search"
          placeholder="输入关键词或问题"
          name="q"
          maxLength={80}
          required
          defaultValue={q}
          key={q}
        />
        <button>
          <T zh="查找" en="Find" />
        </button>
      </form>
      <div className="choices">
        {["风雨", "谁关心贫苦百姓", "政见分歧", "evolution"].map((s) => (
          <Link key={s} href={"/explore?q=" + encodeURIComponent(s)}>
            {s}
          </Link>
        ))}
      </div>
      {q && (
        <p className="count">
          {hits.length ? (
            <T
              zh={"找到 " + hits.length + " 条相关主张"}
              en={hits.length + " matching claims"}
            />
          ) : (
            <T
              zh="暂无相符的公开证据，试试其他词语。"
              en="No published evidence found. Try different terms."
            />
          )}
        </p>
      )}
      <div className="folioGrid">
        {hits.map(({ claim, person }) => (
          <article className="folio" key={claim.id}>
            <small>
              {person.era}　/　
              <Link href={"/people/" + person.slug}>{person.name} ↗</Link>
            </small>
            <h3>{claim.body}</h3>
            <Gloss text={claim.english} />
            <blockquote>{claim.evidence[0].content}</blockquote>
            {claim.evidence.map((e) => (
              <Evidence key={e.id} proof={e} />
            ))}
          </article>
        ))}
      </div>
    </>
  );
}
