import { api, Card, Models } from "@origins/api";
import Link from "next/link";
import "../ming/ming.css";
export const metadata = { title: "历代分卷" };
export default async function Page() {
  const [v, all] = await Promise.all([
    api<Models["Volume"][]>("/library/volumes"),
    api<Card[]>("/persons"),
  ]);
  const books = [
    ...v,
    ...Array.from(new Set(all.map((p) => p.era)))
      .filter((era) => !v.some((b) => b.era === era))
      .map((era) => ({
        slug: "period-" + encodeURIComponent(era),
        era,
        title: era + "卷",
        events: [],
      })),
  ];
  return (
    <main className="ming">
      <div className="wrap">
        <div className="kicker">馆藏索引　/　按时期阅读</div>
        <h1>历代分卷</h1>
        <div className="reigns">
          {books.map((b) => (
            <Link key={b.slug} href={"/volumes/" + b.slug}>
              <small>
                {all.filter((p) => p.era === b.era).length} 份档案　
                {b.events.length ? b.events.length + " 条大事" : ""}
              </small>
              <h3>{b.title}</h3>
              <p>
                {all
                  .filter((p) => p.era === b.era)
                  .slice(0, 6)
                  .map((p) => p.name)
                  .join(" · ")}
              </p>
            </Link>
          ))}
        </div>
      </div>
    </main>
  );
}
