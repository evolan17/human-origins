import { T } from "./language";
import Link from "next/link";
import { ArrowRight, Sun } from "lucide-react";
import { api, Card, Models, Profile } from "@origins/api";
import { SearchBar, People, Heading } from "./shared";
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
  return (
    <main>
      <div className="hero">
        <div className="wrap">
          <div className="kicker">
            <T
              zh="历史人物数字博物馆"
              en="Digital museum of historical figures"
            />
          </div>
          <h1>
            <T zh="与过去的人相遇，" en="Meet the past." />
            <br />
            <T zh="理解今天的世界。" en="Explore our world." />
          </h1>
          <SearchBar />
          <div className="hot">
            探索人物{" "}
            {people.slice(0, 3).map((p) => (
              <Link key={p.id} href={"/people/" + p.slug}>
                {p.name}
              </Link>
            ))}
          </div>
        </div>
      </div>
      <div className="wrap flow">
        <Heading
          title="精选人物"
          tag="人物馆"
          href="/people"
          action="全部人物"
        />
        <People people={people.slice(0, 3)} />
        <div className="featureGrid">
          {proof && (
            <a
              className="discovery"
              href={"/sources/" + proof.edition_id + "#p-" + proof.id}
            >
              <div className="row">
                <small>
                  <Sun size={18} />
                  每日发现
                </small>
                <ArrowRight />
              </div>
              <blockquote>「{proof.content}」</blockquote>
              <p>
                {proof.author}　《{proof.title}》
              </p>
            </a>
          )}
          {topic.nodes.length > 0 && (
            <Link className="topicLink" href="/origins/printing">
              <small>万物溯源　/　专题</small>
              <h2>{topic.title}</h2>
              <span className="inline">
                沿着史料看工序 <ArrowRight size={17} />
              </span>
            </Link>
          )}
        </div>
        {limited && (
          <Link className="sparse row" href={"/people/" + limited.slug}>
            <span>
              史料留白　·　{limited.name}　<em>目前可查资料有限</em>
            </span>
            <ArrowRight size={17} />
          </Link>
        )}
      </div>
    </main>
  );
}
