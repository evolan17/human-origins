import Link from "next/link";
import { Models } from "@origins/api";
import { load } from "../../shared";
import Graph from "../printing/graph";
export const metadata = { title: "馆藏专题" };
export default async function Page({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  const data = await load<Models["Topic"]>(
    "/origins/" + encodeURIComponent(slug),
  );
  return (
    <main className="wrap page">
      <Link className="kicker" href="/origins">
        ← 万物溯源　/　全部专题
      </Link>
      <h1>{data.title}</h1>
      <p className="lead">选择人物或词条，查阅档案中的记载与对应原文。</p>
      <Graph data={data} />
    </main>
  );
}
