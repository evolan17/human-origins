import { api, Card, Profile } from "@origins/api";
import { ArrowRight, BookOpenText } from "lucide-react";
import Link from "next/link";
import { Gloss, T } from "../language";
import { Portrait, PortraitCredit, Evidence } from "../shared";
import Stages from "../stages";
import "./ming.css";

export const metadata = {
  title: "明史卷",
  description: "翻读明代人物列传，沿生平年表核对史料，选择人生阶段与人物对话。",
};

export default async function Ming({
  searchParams,
}: {
  searchParams: Promise<{ person?: string }>;
}) {
  const { person } = await searchParams;
  const cards = await api<Card[]>(
    "/persons?" + new URLSearchParams({ era: "明" }),
  );
  const active = cards.find((c) => c.slug === person) ?? cards[0];
  const profile =
    active &&
    (await api<Profile>("/persons/" + encodeURIComponent(active.slug)));
  const records = profile?.claims.filter(
    (c) => c.timeline && c.evidence.length,
  );
  return (
    <main className="ming">
      <div className="wrap">
        <section className="mingTitle">
          <div>
            <div className="kicker">
              <BookOpenText aria-hidden size={17} />{" "}
              <T zh="朝代专卷　/　明" en="DYNASTIC COLLECTION   /   MING" />
            </div>
            <h1>
              <T zh="明史卷" en="Ming Lives" />
              <span aria-hidden>列传</span>
            </h1>
          </div>
          <p>
            <T
              zh="从海路到边关，从朝堂到观象台。选一位人物，翻看他的生平，再挑一个时刻与他交谈。"
              en="Meet the people of the Ming. Explore a biography, check its sources, and speak with a figure at a moment in their life."
            />
          </p>
        </section>
        <div className="volumeLinks">
          <Link href="/ming/lineage">明朝十六帝　↗</Link>
          <Link href="/volumes/ming">明代大事年表与专题　↗</Link>
          <Link href="/volumes">历代分卷　↗</Link>
        </div>
        <div className="mingShelf">
          {cards.map((p, i) => (
            <Link
              key={p.id}
              href={"/ming?person=" + encodeURIComponent(p.slug) + "#record"}
              aria-current={active.id === p.id ? "true" : undefined}
              prefetch={false}
              aria-label={p.name + " · " + p.identity}
            >
              <Portrait p={p} />
              <span className="mingIndex" aria-hidden>
                {String(i + 1).padStart(2, "0")}
              </span>
              <div className="mingCaption">
                <strong>{p.name}</strong>
                <span>{p.identity}</span>
              </div>
            </Link>
          ))}
        </div>
        {profile ? (
          <section className="mingRecord" id="record">
            <article>
              <div className="kicker">
                {profile.era}　/　{profile.identity}
              </div>
              <h2>{profile.name}</h2>
              <p>{profile.bio}</p>
              <div className="note">
                <PortraitCredit p={profile} />
              </div>
              <Stages key={profile.version_id} p={profile} />
              <Link className="inline" href={"/people/" + profile.slug}>
                <T zh="查看完整档案" en="Open full profile" />{" "}
                <ArrowRight size={16} />
              </Link>
            </article>
            <div className="mingEvents">
              <h3>
                <span className="ornament" aria-hidden />
                <T zh="生平与史证" en="Life and sources" />
              </h3>
              <p className="note">{profile.coverage}</p>
              {records?.map((r) => (
                <article key={r.id} className="moment">
                  <strong>{r.timeline}</strong>
                  <p>
                    {r.status !== "verified" && "【待考】"}
                    {r.body}
                  </p>
                  <Gloss text={r.english} />
                  {r.evidence.map((e) => (
                    <details key={e.id}>
                      <summary>
                        <T zh="对读原文" en="Read source" />　{e.title}
                      </summary>
                      <blockquote>{e.content}</blockquote>
                      <Evidence proof={e} />
                    </details>
                  ))}
                </article>
              ))}
            </div>
          </section>
        ) : (
          <p>
            <T
              zh="暂无已发布的明代人物。"
              en="There are no published Ming profiles yet."
            />
          </p>
        )}
      </div>
    </main>
  );
}
