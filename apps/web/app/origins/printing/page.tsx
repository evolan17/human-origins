import { api, Models } from "@origins/api";
import Graph from "./graph";
import Link from "next/link";
export const metadata = {
  title: "印刷术与知识传播",
  description: "透过活版记载，探索字印的制作、排版与重复使用。",
};
export default async function Page() {
  const data = await api<Models["Topic"]>("/origins/printing");
  return (
    <main className="wrap page">
      <Link className="kicker" href="/origins">
        ← 万物溯源　/　全部专题
      </Link>
      <h1>{data.title}</h1>
      <p className="lead">选择节点，循着每一条关系回到原文。</p>
      {data.nodes.length ? <Graph data={data} /> : <p>相关史料已撤回</p>}
    </main>
  );
}
