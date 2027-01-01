import { api, Models } from "@origins/api";
import Link from "next/link";
import Journey from "../../explore/atlas/journey";
import Atlas from "../../explore/atlas/viewer";
import "../ming.css";
export default async function Page() {
  const [points, routes] = await Promise.all([
    api<Models["Place"][]>("/library/places"),
    api<Models["Journey"][]>("/library/journeys"),
  ]);
  const selected = points.filter((p) => p.record.person.era === "明");
  return (
    <main className="ming">
      <div className="wrap">
        <Link href="/ming" className="crumb">
          ← 明史卷
        </Link>
        <div className="mingTitle">
          <h1>疆域与航路</h1>
          <p>
            从太仓到古里，按史料所列地点重读初航。连线只表示顺序，各站没有推定到港日期。
          </p>
        </div>
        <a
          className="proof"
          href="https://commons.wikimedia.org/wiki/File:Ming_Empire_cca_1580_(zh-hant).svg"
          target="_blank"
          rel="noreferrer"
        >
          对照图 · 约 1580 年明朝实际控制范围（不含羁縻地区） · Wikimedia
          Commons ↗
        </a>
        {routes
          .filter((r) => r.slug === "zheng-he")
          .map((r) => (
            <Journey key={r.title} route={r} />
          ))}
        <h2>列传地名</h2>
        <p className="note">
          底图为现代陆地轮廓。通过上方对照图查阅特定时期的疆域。
        </p>
        {selected.length > 0 && <Atlas places={selected} />}
      </div>
    </main>
  );
}
