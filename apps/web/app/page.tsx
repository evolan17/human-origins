import { T } from "./language";
import Link from "next/link";
import { ArrowRight, ArrowUpRight, Sun } from "lucide-react";
import { rooms } from "./rooms";
import { api, Card, Models, Profile } from "@origins/api";
import { People } from "./shared";
import { ArtViewer, Gallery, SearchBar } from "./museum";
import { artOrder } from "./portraits";
import "./home.css";

export const dynamic = "force-dynamic";

export default async function Home() {
  const [people, topic] = await Promise.all([
    api<Card[]>("/persons"),
    api<Models["Topic"]>("/origins/printing"),
  ]);
  const pick =
    people[Math.floor((Date.now() + 28800000) / 86400000) % people.length];
  const daily = pick && (await api<Profile>("/persons/" + pick.slug));
  const proof = daily?.claims.find((c) => c.status === "verified")?.evidence[0];
  const limited = people.find((p) => p.limited);
  const collection = [...people].sort(
    (a, b) => artOrder(a.slug) - artOrder(b.slug),
  );
  return (
    <main className="home">
      <section className="hero">
        <div className="stardust" aria-hidden="true">
          {Array.from({ length: 22 }, (_, i) => (
            <i
              key={i}
              style={{
                left: ((i * 37 + 3) % 99) + "%",
                top: ((i * 17 + 3) % 90) + "%",
                animationDelay: -(i * 1.7) + "s",
                animationDuration: 7 + (i % 5) + "s",
              }}
            />
          ))}
        </div>
        <div className="wrap">
          <div className="heroCopy">
            <div className="eyebrow">
              <span aria-hidden="true" />
              <T
                zh="历史人物数字博物馆"
                en="Digital museum of historical figures"
              />
            </div>
            <h1>
              <T zh="与古人对话" en="Meet the past" />
              <span className="seal" aria-hidden>
                千年
              </span>
            </h1>
            <p>
              <T
                zh="循着史料，走进他们的时代与人生。"
                en="Trace a life through its stories and sources."
              />
            </p>
            <SearchBar />
            {collection.length > 0 && (
              <div className="hot">
                <span>
                  <T zh="探索人物" en="Discover" />
                </span>
                {collection.slice(0, 4).map((p) => (
                  <Link href={"/people/" + p.slug} key={p.id}>
                    {p.name}
                  </Link>
                ))}
              </div>
            )}
          </div>
          <ArtViewer />
        </div>
      </section>
      <div className="wrap flow">
        {collection.length > 0 && (
          <Gallery>
            <People people={collection} />
          </Gallery>
        )}
        <div className="row galleryHead">
          <h2>
            <span className="ornament" aria-hidden />
            <T zh="馆藏探索" en="Explore" />
          </h2>
          <Link className="inline" href="/explore">
            <T zh="证据检索" en="Search sources" />
            <ArrowRight size={17} />
          </Link>
        </div>
        <div className="paths">
          {rooms
            .filter((room) => room.url !== "/explore")
            .map(({ url, zh, en, Icon }) => (
              <Link key={url} href={url}>
                <Icon size={26} />
                <T zh={zh} en={en} />
                <ArrowUpRight size={15} />
              </Link>
            ))}
        </div>
        <div className="featureGrid">
          {proof && (
            <a
              className="discovery"
              href={"/sources/" + proof.edition_id + "#p-" + proof.id}
            >
              <div className="row">
                <small>
                  <Sun size={18} />
                  <T zh="每日发现" en="Daily discovery" />
                </small>
                <ArrowUpRight size={20} />
              </div>
              <blockquote>「{proof.content}」</blockquote>
              <p>
                {proof.author}　《{proof.title}》
              </p>
            </a>
          )}
          {topic.nodes.length > 0 && (
            <Link className="topicLink" href="/origins/printing">
              <small>
                <T zh="万物溯源　/　专题" en="Origins · Exhibition" />
              </small>
              <h2>{topic.title}</h2>
              <span className="inline">
                <T zh="沿着史料看工序" en="Explore the process" />
                <ArrowRight size={17} />
              </span>
            </Link>
          )}
        </div>
        {limited && (
          <Link className="sparse row" href={"/people/" + limited.slug}>
            <span>
              <T zh="史料留白" en="Limited record" />
              　·　{limited.name}　
              <em>
                <T zh="目前可查资料有限" en="Few surviving sources" />
              </em>
            </span>
            <ArrowRight size={17} />
          </Link>
        )}
      </div>
    </main>
  );
}
