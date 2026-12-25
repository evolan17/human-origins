import { T } from "./language";
import Link from "next/link";
import { ArrowUpRight, BookOpen, Search, ArrowRight } from "lucide-react";
import { Card, Models, api, ApiError } from "@origins/api";
import { notFound } from "next/navigation";
export async function load<T>(path: string) {
  try {
    return await api<T>(path);
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) notFound();
    throw e;
  }
}
export function SearchBar({ value = "" }: { value?: string }) {
  return (
    <form action="/people" role="search" className="search">
      <Search size={20} />
      <input
        aria-label="搜索人物"
        type="search"
        name="q"
        maxLength={80}
        defaultValue={value}
        placeholder="姓名、作品或原文关键词"
      />
      <button>
        <T zh="搜索" en="Search" />
        <ArrowRight size={17} />
      </button>
    </form>
  );
}
export function Portrait({ p }: { p: Card }) {
  const index = ["su-shi", "li-qingzhao", "bi-sheng"].indexOf(p.slug);
  return (
    <div
      className={"portrait " + (index < 0 ? "monogram" : "")}
      aria-label={p.name + (index < 0 ? " · 姓名字牌" : " · AI 艺术想象")}
      role="img"
      style={{ backgroundPosition: index * 50 + "% center" }}
    >
      {index < 0 ? p.name[0] : null}
    </div>
  );
}
export function People({ people }: { people: Card[] }) {
  return (
    <div className="cards">
      {people.map((p) => (
        <Link key={p.id} className="person" href={"/people/" + p.slug}>
          <div className="art">
            <Portrait p={p} />
          </div>
          <div className="cardtext">
            <small>{p.era}</small>
            <h3>{p.name}</h3>
            <p>{p.identity}</p>
            <span>
              {p.limited ? (
                <T zh="有限档案" en="Limited record" />
              ) : (
                <T zh="走进档案" en="View record" />
              )}{" "}
              <ArrowUpRight size={15} />
            </span>
          </div>
        </Link>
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
