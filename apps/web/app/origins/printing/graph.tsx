"use client";
import { useState } from "react";
import Link from "next/link";
import { Models } from "@origins/api";
import { Evidence } from "../../shared";
const labels: Record<string, string> = {
  MENTIONS: "档案提及",
  PROCESS_STEP: "下一道工序",
  CONTRIBUTED_TO: "技术贡献",
  DOCUMENTED_IN: "见于文献",
  PRECEDED: "时间在先",
};
export default function Graph({ data }: { data: Models["Topic"] }) {
  const [focus, set] = useState(
    data.nodes.find((n) => n.code === "clay") || data.nodes[0],
  );
  const node = (id: string) => data.nodes.find((n) => n.id === id)!;
  return (
    <section>
      <div className="graph">
        {data.nodes.map((n, i) => (
          <button
            key={n.id}
            aria-pressed={focus.id === n.id}
            onClick={() => set(n)}
          >
            <small>{String(i + 1).padStart(2, "0")}</small>
            {n.label}
          </button>
        ))}
      </div>
      <div className="columns">
        <div>
          {data.edges
            .filter((e) => e.source === focus.id || e.target === focus.id)
            .map((e) => (
              <article className="entry" key={e.claim.id + e.target}>
                <strong>
                  <button onClick={() => set(node(e.source))}>
                    {node(e.source).label}
                  </button>
                  　→　{labels[e.kind]}　→　
                  <button onClick={() => set(node(e.target))}>
                    {node(e.target).label}
                  </button>
                </strong>
                <p>{e.claim.body}</p>
                {e.claim.evidence.map((proof) => (
                  <Evidence key={proof.id} proof={proof} />
                ))}
              </article>
            ))}
        </div>
        <aside>
          <h3>{focus.label}</h3>
          {focus.code === "work" && !focus.slug && (
            <Link href={"/sources/" + focus.id}>查阅文献 →</Link>
          )}
          {focus.slug && (
            <Link href={"/people/" + focus.slug}>查看人物档案 →</Link>
          )}
          <p>现代观察</p>
          <p>{data.question}</p>
        </aside>
      </div>
    </section>
  );
}
