import Stages from "../../stages";
import { Gloss, T } from "../../language";
import Link from "next/link";
import { Profile } from "@origins/api";
import { Heading, Portrait, Evidence, load } from "../../shared";
import { Star } from "../../shell";
import { portraits } from "../../portraits";
type Props = {
  params: Promise<{ slug: string }>;
  searchParams: Promise<{ stage?: string }>;
};
const find = async ({ params }: Props) =>
  load<Profile>("/persons/" + encodeURIComponent((await params).slug));
export async function generateMetadata(props: Props) {
  const p = await find(props);
  return { title: p.name + " · 人物档案", description: p.bio };
}
export default async function Page(props: Props) {
  const p = await find(props);
  return (
    <main className="wrap page">
      <Link href="/people" className="crumb">
        ←　人物馆
      </Link>
      <section className="profile">
        <div>
          <Portrait p={p} />
          {portraits.includes(p.slug) && (
            <small>
              <T zh="人物图像为 AI 艺术想象" en="AI artistic interpretation" />
            </small>
          )}
        </div>
        <div>
          <div className="kicker">
            {p.era}　/　{p.identity}
          </div>
          <h1>{p.name}</h1>
          <p className="lead">{p.bio}</p>
          <p className="note">{p.coverage}</p>
          <div className="flex flex-wrap items-end gap-3">
            <Stages p={p} current={(await props.searchParams).stage} />
            <Star id={p.id} />
          </div>
        </div>
      </section>
      <div className="columns">
        <section>
          <Heading title="生平时间轴" tag="据史料" />
          {p.claims
            .filter((f) => f.timeline)
            .map((f) => (
              <article className="moment" key={f.id}>
                <strong>{f.timeline}</strong>
                <p>
                  {f.status === "disputed" && "【争议】"}
                  {f.body}
                </p>
                <Gloss text={f.english} />
                {f.evidence.map((e) => (
                  <Evidence key={e.id} proof={e} />
                ))}
              </article>
            ))}
          <Heading title="作品与贡献" tag="相关史料" />
          {p.claims
            .filter((f) => !f.timeline || f.category !== "经历")
            .map((f) => (
              <article key={f.id} className="entry">
                <p>
                  {f.status === "unknown"
                    ? "【未知】"
                    : f.status === "disputed"
                      ? "【争议】"
                      : ""}
                  {f.body}
                </p>
                <Gloss text={f.english} />
                {f.evidence.map((e) => (
                  <Evidence key={e.id} proof={e} />
                ))}
              </article>
            ))}
        </section>
        <aside>
          <h3>档案留白</h3>
          <p>
            {p.limited
              ? "目前可查资料有限。"
              : "本馆所录史料尚未明确以下信息。"}
          </p>
          {p.unknowns.map((u, i) => (
            <div className="unknown" key={i}>
              {u}
            </div>
          ))}
          <p className="note">档案版本　{p.revision}</p>
        </aside>
      </div>
    </main>
  );
}
