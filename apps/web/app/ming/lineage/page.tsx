import Link from "next/link";
import { api, Models } from "@origins/api";
import "../ming.css";
export const metadata = { title: "明朝十六帝 · 宫廷世系" };
export default async function Lineage() {
  const rows = await api<Models["Reign"][]>("/library/reigns");
  return (
    <main className="ming">
      <div className="wrap">
        <Link className="crumb" href="/ming">
          ←　明史卷
        </Link>
        <section className="mingTitle">
          <div>
            <div className="kicker">洪武至崇祯　/　1368 — 1644</div>
            <h1>明朝十六帝</h1>
          </div>
          <p>
            循年号读帝位更迭。朱祁镇先后使用正统、天顺两个年号，合计十六位皇帝、十七段纪年。
          </p>
        </section>
        <p className="note">
          纪年沿用
          <a
            className="inline"
            target="_blank"
            rel="noreferrer"
            href="https://www.dpm.org.cn/court/lineages.html"
          >
            故宫博物院《宫廷世系》
          </a>
          的年号口径，登极和改元可能跨年。选中帝王可查本传。
        </p>
        <ol className="reigns">
          {rows.map((r, i) => (
            <li key={r.era} id={r.era}>
              <a rel="noreferrer" href={r.url} target="_blank">
                <small>
                  {String(i + 1).padStart(2, "0")}　{r.start} — {r.end}
                </small>
                <h3>
                  {r.era}　{r.name}
                </h3>
                <p>{r.line} ↗</p>
              </a>
            </li>
          ))}
        </ol>
      </div>
    </main>
  );
}
