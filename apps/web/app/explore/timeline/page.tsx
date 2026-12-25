import { api, Card, Models } from "@origins/api";
import { T, Gloss } from "../../language";
import Link from "next/link";
import { Evidence } from "../../shared";
export const metadata = { title: "全球时间轴" };
export default async function Timeline({
  searchParams,
}: {
  searchParams: Promise<Record<string, string>>;
}) {
  const { start = "", end = "", first = "", second = "" } = await searchParams;
  const params = new URLSearchParams();
  const year = (n: string) => /^-?\d{1,5}$/.test(n);
  if (year(start)) params.set("start", start);
  if (year(end)) params.set("end", end);
  const selected = [...new Set([first, second].filter(Boolean))];
  selected.forEach((v) => params.append("person", v));
  const [people, rows] = await Promise.all([
    api<Card[]>("/persons"),
    api<Models["Finding"][]>("/library/timeline?" + params),
  ]);
  const groups = [...new Set(rows.map((r) => r.claim.event_start))];
  return (
    <>
      <div className="kicker">
        <T zh="馆藏纪年　/　人物对读" en="Chronology · Compare lives" />
      </div>
      <h1>
        <T zh="全球时间轴" en="Global timeline" />
      </h1>
      <p className="lead">
        <T
          zh="并读不同地区的馆藏事件。采用主张标注的纪年，部分为作品成文年。未定年事件单列，筛选年份时隐藏。"
          en="Compare events across regions. Some dates refer to the writing of a work. Filtering by year hides undated events."
        />
      </p>
      <form
        className="choices"
        style={{ marginBlock: 24 }}
        key={params.toString()}
      >
        <input
          name="start"
          type="number"
          min="-99999"
          max="99999"
          aria-label="起始年"
          placeholder="起始年"
          defaultValue={start}
        />
        <input
          name="end"
          type="number"
          min="-99999"
          max="99999"
          aria-label="截止年"
          placeholder="截止年"
          defaultValue={end}
        />
        {["first", "second"].map((name, i) => (
          <select
            name={name}
            key={name}
            aria-label={i ? "对照人物" : "选择人物"}
            defaultValue={i ? second : first}
          >
            <option value="">
              {i ? (
                <T zh="对照人物" en="Compare with" />
              ) : (
                <T zh="全部人物" en="All people" />
              )}
            </option>
            {people.map((p) => (
              <option key={p.id} value={p.slug}>
                {p.name}
              </option>
            ))}
          </select>
        ))}
        <button className="btn solid">
          <T zh="查看" en="Apply" />
        </button>
        <Link href="/explore/timeline">
          <T zh="重置" en="Reset" />
        </Link>
      </form>
      {!groups.length && (
        <p>
          {Number(start) > Number(end) && end
            ? "起始年应早于或等于截止年。"
            : "此范围没有已核实的馆藏事件。"}
        </p>
      )}
      {groups.map((y) => (
        <section className="moment" key={String(y)}>
          <h3>{y == null ? "年份未定" : y + " 年"}</h3>
          <div className="folioGrid">
            {rows
              .filter((r) => r.claim.event_start === y)
              .map(({ person: p, claim: c }) => (
                <article className="folio" key={c.id}>
                  <small>
                    {p.era}　·　{c.timeline}
                  </small>
                  <h3>
                    <Link href={"/people/" + p.slug}>{p.name} ↗</Link>
                  </h3>
                  <p>{c.body}</p>
                  <Gloss text={c.english} />
                  {c.evidence.map((e) => (
                    <Evidence key={e.id} proof={e} />
                  ))}
                </article>
              ))}
          </div>
        </section>
      ))}
    </>
  );
}
