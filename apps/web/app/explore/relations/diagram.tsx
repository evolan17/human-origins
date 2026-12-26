"use client";
import { useState } from "react";
import { Models } from "@origins/api";
import { Evidence } from "../../shared";
import { Gloss } from "../../language";
import Link from "next/link";
export default function Diagram({ data }: { data: Models["Topic"] }) {
  const [active, focus] = useState(data.nodes[0].id);
  const node = (id: string) => data.nodes.find((n) => n.id === id)!;
  const xy = (id: string) => {
    const a =
      (2 * Math.PI * data.nodes.indexOf(node(id))) / data.nodes.length - 0.35;
    return [240 + 164 * Math.cos(a), 222 + 164 * Math.sin(a)];
  };
  const pairs = [
    ...new Map(data.edges.map((e) => [e.source + e.target, e])).values(),
  ];
  return (
    <div className="columns">
      <div>
        <svg
          viewBox="0 0 480 444"
          width="100%"
          style={{ maxWidth: 600, background: "#101f2c", marginBlock: 16 }}
          aria-label="人物关系连线"
        >
          <defs>
            <marker
              id="pointer"
              viewBox="0 0 10 10"
              refX={9}
              refY={5}
              markerWidth={7}
              markerHeight={7}
              orient="auto"
            >
              <path d="M0 0L10 5L0 10Z" fill="#d4b277" />
            </marker>
          </defs>
          <circle
            cx="240"
            cy="222"
            r="164"
            stroke="#486370"
            fill="none"
            strokeDasharray="4 6"
          />
          {pairs.map((e) => {
            const [x, y] = xy(e.source),
              [u, v] = xy(e.target),
              angle = Math.atan2(v - y, u - x);
            return (
              <line
                key={e.source + e.target}
                x1={x}
                y1={y}
                x2={u - 46 * Math.cos(angle)}
                y2={v - 46 * Math.sin(angle)}
                stroke="#d4b277"
                strokeWidth={
                  active === e.source || active === e.target ? 3 : 1.5
                }
                markerEnd="url(#pointer)"
              />
            );
          })}
          {data.nodes.map((n) => (
            <g
              key={n.id}
              transform={"translate(" + xy(n.id) + ")"}
              onClick={() => focus(n.id)}
              style={{ cursor: "pointer" }}
            >
              <circle
                r="42"
                stroke="#ceac70"
                fill={active === n.id ? "#236273" : "#142a3d"}
              />
              <text
                x="0"
                y="7"
                fontSize={n.label.length > 3 ? 14 : 21}
                textAnchor="middle"
                fill={active === n.id ? "white" : "#f8e6be"}
              >
                {n.label}
              </text>
            </g>
          ))}
        </svg>
        <div className="choices">
          {data.nodes.map((n) => (
            <button
              key={n.id}
              onClick={() => focus(n.id)}
              aria-pressed={active === n.id}
            >
              {n.label}
            </button>
          ))}
        </div>
      </div>
      <aside>
        <h3>
          <Link href={"/people/" + node(active).slug}>
            {node(active).label} ↗
          </Link>
        </h3>
        {data.edges
          .filter((e) => [e.source, e.target].includes(active))
          .map((e) => (
            <article className="entry" key={e.claim.id + e.target}>
              <strong>
                <button onClick={() => focus(e.source)}>
                  {node(e.source).label}
                </button>{" "}
                →{" "}
                <button onClick={() => focus(e.target)}>
                  {node(e.target).label}
                </button>
              </strong>
              <p>{e.claim.body}</p>
              <Gloss text={e.claim.english} />
              {e.claim.evidence.map((p) => (
                <Evidence key={p.id} proof={p} />
              ))}
            </article>
          ))}
      </aside>
    </div>
  );
}
