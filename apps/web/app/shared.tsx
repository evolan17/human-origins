import Link from "next/link";
import { T } from "./language";
import { ArrowUpRight, BookOpen, ArrowRight } from "lucide-react";
import { Card, Models, api, ApiError } from "@origins/api";
import { notFound } from "next/navigation";
import { QuickTalk } from "./museum";
import { portraitArt } from "./portraits";
export { SearchBar } from "./museum";

export async function load<T>(path: string) {
  try {
    return await api<T>(path);
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) notFound();
    throw e;
  }
}

export function Portrait({ p }: { p: Card }) {
  const art = portraitArt(p);
  return (
    <div
      className={"portrait" + (art ? "" : " monogram")}
      aria-label={
        p.name +
        " · " +
        (!art ? "姓名字牌" : art.ai ? "AI 艺术想象" : "授权图片")
      }
      role="img"
      style={art?.style}
    >
      {!art ? p.name[0] : null}
    </div>
  );
}
export function PortraitCredit({ p }: { p: Card }) {
  const art = portraitArt(p);
  if (!art) return null;
  return (
    <small>
      {art.ai ? (
        <T zh="人物图像为 AI 艺术想象" en="AI artistic interpretation" />
      ) : (
        <T zh="授权图片" en="Licensed image" />
      )}
      {art.credit && " · " + art.credit}
    </small>
  );
}

export function People({ people }: { people: Card[] }) {
  return (
    <div className="cards">
      {people.map((p) => (
        <article className="figure" key={p.id}>
          <Link className="person" href={"/people/" + p.slug}>
            <div className="art">
              <Portrait p={p} />
            </div>
            {p.limited && (
              <small className="limited">
                <T zh="有限档案" en="Limited record" />
              </small>
            )}
            <div className="cardtext">
              <h3>{p.name}</h3>
              <p>
                {p.era}
                <span>·</span>
                {p.identity}
              </p>
            </div>
          </Link>
          <QuickTalk person={p} />
        </article>
      ))}
    </div>
  );
}

export function Heading({
  title,
  tag,
  href,
  action,
}: {
  title: string;
  tag: string;
  href?: string;
  action?: string;
}) {
  return (
    <div className="row heading">
      <h2>
        <span className="ornament" aria-hidden />
        {title}
        <small>{tag}</small>
      </h2>
      {href && (
        <Link className="inline" href={href}>
          {action}
          <ArrowRight size={16} />
        </Link>
      )}
    </div>
  );
}

export function Evidence({ proof }: { proof: Models["Proof"] }) {
  return (
    <a
      className="proof"
      href={"/sources/" + proof.edition_id + "#p-" + proof.id}
    >
      <BookOpen size={17} />
      <span>
        {proof.relation === "refutes" ? "反驳依据 · " : ""}《{proof.title}》 ·{" "}
        {proof.locator}
      </span>
      <ArrowUpRight size={16} />
    </a>
  );
}
