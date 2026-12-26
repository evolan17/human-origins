import Link from "next/link";
import { T } from "./language";
import { ArrowUpRight, BookOpen, ArrowRight } from "lucide-react";
import { Card, Models, api, ApiError } from "@origins/api";
import { notFound } from "next/navigation";
import { QuickTalk } from "./museum";
import { portraits } from "./portraits";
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
  const index = portraits.indexOf(p.slug);
  const offset = index % 5;
  return (
    <div
      className={
        "portrait " +
        (index < 0 ? "monogram" : index < 5 ? "firstScroll" : "secondScroll")
      }
      aria-label={p.name + (index < 0 ? " · 姓名字牌" : " · AI 艺术想象")}
      role="img"
      style={
        index < 0
          ? undefined
          : { backgroundPosition: 0.17 + offset * 24.915 + "% 21%" }
      }
    >
      {index < 0 ? p.name[0] : null}
    </div>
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
