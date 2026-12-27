import Link from "next/link";
import { ReadAloud, T } from "../../language";
import { Translate } from "../../translate";
import { Models } from "@origins/api";
import { load, Heading } from "../../shared";
import { ExternalLink } from "lucide-react";
type Props = { params: Promise<{ id: string }> };
const get = async ({ params }: Props) =>
  load<Models["Source"]>("/sources/" + encodeURIComponent((await params).id));
export async function generateMetadata(props: Props) {
  const d = await get(props);
  return {
    title: d.title,
    description: d.author + " · " + d.original_date + " · " + d.edition,
  };
}
export default async function Page(props: Props) {
  const d = await get(props);
  return (
    <main className="page wrap reading">
      <div className="kicker">
        <T zh="史料阅览　/　卷本" en="Sources / Edition" /> {d.revision}
      </div>
      <h1>{d.title}</h1>
      <p className="lead">
        {d.author}　·　{d.original_date}{" "}
        {d.formed_year && "　成文年份 " + d.formed_year}
      </p>
      <Heading title="原文片段" tag="据录入版本" />
      {d.passages.map((p) => (
        <article className="excerpt" id={"p-" + p.id} key={p.id}>
          <small>{p.locator}</small>
          <blockquote>{p.content}</blockquote>
          <ReadAloud text={p.content} />
          <Translate text={p.content} />
        </article>
      ))}
      <section className="credits">
        <h3>
          <T zh="版本与授权" en="Edition and rights" />
        </h3>
        <p>
          {d.edition}　·　取得于 {d.accessed}
        </p>
        <p>{d.license}</p>
        <a className="inline" href={d.url} target="_blank" rel="noreferrer">
          <T zh="查阅出处" en="Visit source" /> <ExternalLink size={15} />
        </a>
      </section>
      <div className="flex gap-4">
        <T zh="关联人物" en="Related people" />{" "}
        {d.people.map((p) => (
          <Link className="inline" key={p.id} href={"/people/" + p.slug}>
            {p.name} →
          </Link>
        ))}
      </div>
    </main>
  );
}
