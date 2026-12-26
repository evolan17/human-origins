"use client";
import { useState } from "react";
import { Gloss } from "../../language";
import Link from "next/link";
import { Models } from "@origins/api";
import { Evidence } from "../../shared";
export default function Atlas({ places }: { places: Models["Place"][] }) {
  const [i, pick] = useState(0),
    [zoom, scale] = useState(1);
  const point = places[i],
    { person, claim } = point.record;
  const x = (lon: number) => ((180 + lon) / 360) * 100,
    y = (lat: number) => ((90 - lat) / 180) * 100;
  const left = Math.min(
      0,
      Math.max(100 - zoom * 100, 50 - x(point.lon) * zoom),
    ),
    top = Math.min(0, Math.max(100 - zoom * 100, 50 - y(point.lat) * zoom));
  return (
    <>
      <div
        style={{
          position: "relative",
          overflow: "hidden",
          aspectRatio: "2 / 1",
          background: "#132f3f",
          margin: "22px 0",
          borderRadius: 6,
        }}
      >
        <div
          style={{
            position: "absolute",
            width: zoom * 100 + "%",
            height: zoom * 100 + "%",
            top: top + "%",
            left: left + "%",
            background: "url(/land.svg) center/100% 100% no-repeat",
          }}
        >
          {places.map((p, k) => (
            <button
              key={p.name}
              onClick={() => pick(k)}
              aria-label={p.name}
              aria-pressed={i === k}
              style={{
                position: "absolute",
                top: y(p.lat) + "%",
                left: x(p.lon) + "%",
                transform: "translate(-50%,-50%)",
                background: i === k ? "#b65037" : "#fff6d7",
                color: i === k ? "white" : "#233b35",
                fontSize: 13,
                width: 22,
                height: 22,
                borderRadius: "50%",
                border: "1px solid white",
                boxShadow: "0 0 0 4px #f0c58145",
                zIndex: i === k ? 2 : 1,
              }}
            >
              {k + 1}
            </button>
          ))}
        </div>
      </div>
      <div className="choices">
        <label>
          视野　
          <select value={zoom} onChange={(e) => scale(+e.target.value)}>
            {[1, 2, 5, 10].map((n) => (
              <option key={n} value={n}>
                {n === 1 ? "全球" : n + " 倍"}
              </option>
            ))}
          </select>
        </label>
        {places.map((p, k) => (
          <button
            key={k}
            onClick={() => pick(k)}
            style={{ fontWeight: k === i ? 700 : 400 }}
          >
            {k + 1} · {p.name}
          </button>
        ))}
      </div>
      <article className="folio">
        <small>
          {claim.timeline}　/　
          <Link href={"/people/" + person.slug}>{person.name} ↗</Link>
        </small>
        <h3>{point.name}</h3>
        <p>
          {point.note}　
          <a href={point.source} target="_blank" rel="noreferrer">
            地点依据 ↗
          </a>
          　
          <a href={point.location} target="_blank" rel="noreferrer">
            坐标参考 ↗
          </a>
        </p>
        <p>{claim.body}</p>
        <Gloss text={claim.english} />
        {claim.evidence.map((e) => (
          <Evidence key={e.id} proof={e} />
        ))}
      </article>
      <p className="caption">
        陆地轮廓 ·{" "}
        <a href="https://www.naturalearthdata.com/">Natural Earth 1∶1.1 亿</a>
      </p>
    </>
  );
}
