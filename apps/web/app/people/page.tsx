import Link from "next/link";
import { Card, api } from "@origins/api";
import { People, SearchBar } from "../shared";
export const metadata = {
  title: "人物馆",
  description: "用姓名、时期或身份查找人物档案。",
};
export default async function Page({
  searchParams,
}: {
  searchParams: Promise<Record<string, string>>;
}) {
  const { q = "", era = "", identity = "" } = await searchParams;
  const [all, list] = await Promise.all([
    api<Card[]>("/persons"),
    api<Card[]>("/persons?" + new URLSearchParams({ q, era, identity })),
  ]);
  return (
    <main className="wrap page">
      <div className="row pagehead">
        <div>
          <div className="kicker">馆藏目录</div>
          <h1>人物馆</h1>
        </div>
        <SearchBar value={q} />
      </div>
      <div className="filters">
        {(["era", "identity"] as const).map((key) => (
          <div className="flex flex-wrap items-center gap-2" key={key}>
            <strong>{key === "era" ? "时期" : "身份"}</strong>
            {["", ...new Set(all.map((p) => p[key]))].map((v) => (
              <Link
                key={v}
                className={{ era, identity }[key] === v ? "active" : ""}
                href={
                  "/people?" +
                  new URLSearchParams({ q, era, identity, [key]: v })
                }
              >
                {v || "全部"}
              </Link>
            ))}
          </div>
        ))}
      </div>
      <p className="count">共 {list.length} 份档案</p>
      {list.length ? (
        <People people={list} />
      ) : (
        <div className="empty">
          未找到符合条件的人物。<Link href="/people">清除筛选</Link>
        </div>
      )}
    </main>
  );
}
