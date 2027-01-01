"use client";
import { useEffect, useState } from "react";
import { Models } from "@origins/api";
import { T } from "../../language";
export default function Passage({ route }: { route: Models["Journey"] }) {
  const [i, pick] = useState(0),
    [playing, play] = useState(false);
  const stop = route.stops[i],
    end = route.stops.length - 1;
  useEffect(() => {
    if (!playing) return;
    const id = setTimeout(() => {
      if (i < end) pick(i + 1);
      if (i >= end - 1) play(false);
    }, 2400);
    return () => clearTimeout(id);
  }, [i, playing, end]);
  const points = route.stops.map((p) => [p.lon + 180, 90 - p.lat]);
  const x = points.map((p) => p[0]),
    y = points.map((p) => p[1]);
  const bounds = [
    Math.min(...x) - 8,
    Math.min(...y) - 10,
    Math.max(...x) - Math.min(...x) + 33,
    Math.max(...y) - Math.min(...y) + 20,
  ];
  return (
    <section style={{ marginBlock: 48 }}>
      <div className="kicker">01 — {route.source}</div>
      <h2>
        <T zh={route.title} en={route.en} />
      </h2>
      <p>
        <T
          zh="连线仅示意文献所记先后，点位取现代地名近似位置，实际航迹未知。"
          en="Lines show the order of the stops. Locations are approximate, and the exact track is unknown."
        />
      </p>
      <div className="columns">
        <svg
          role="img"
          aria-label={route.title}
          width="100%"
          viewBox={bounds.join(" ")}
          style={{ background: "#112e40", borderRadius: 8 }}
        >
          <image
            href="/land.svg"
            width={360}
            height={180}
            preserveAspectRatio="none"
          />
          <polyline
            points={points.join(" ")}
            stroke="#eee8d9"
            fill="none"
            strokeWidth={0.32}
            strokeDasharray="1 1"
          />
          <polyline
            points={points.slice(0, i + 1).join(" ")}
            stroke="#ffca72"
            fill="none"
            strokeWidth={0.65}
          />
          {points.map(([x, y], k) => (
            <g
              key={k}
              onClick={() => {
                pick(k);
                play(false);
              }}
              style={{ cursor: "pointer" }}
            >
              <circle
                cx={x}
                cy={y}
                r={i === k ? 3 : 1.6}
                stroke="#ffda94"
                strokeWidth=".4"
                fill={i === k ? "#cb592f" : "#163847"}
              />
              <text
                x={x + 4}
                y={y + 1.4}
                fontSize={3.6}
                fill="#fff5da"
                opacity={i === k || route.stops.length < 7 ? 1 : 0}
              >
                {route.stops[k].en}
              </text>
            </g>
          ))}
        </svg>
        <div aria-live="polite">
          <div className="kicker">
            {stop.date} · {i + 1} / {end + 1}
          </div>
          <h3>
            <T zh={stop.name} en={stop.en} />
          </h3>
          <p>
            <T zh={stop.note} en={stop.translation} />
          </p>
          <a
            className="proof"
            href={route.url}
            target="_blank"
            rel="noreferrer"
          >
            {stop.locator} ↗
          </a>
          <input
            type="range"
            aria-label="行程时间"
            style={{
              display: "block",
              width: "100%",
              marginBlock: 20,
              accentColor: "#edbd74",
            }}
            min={0}
            max={end}
            value={i}
            onChange={(e) => {
              play(false);
              pick(+e.target.value);
            }}
          />
          <div className="choices">
            <button
              disabled={!i}
              onClick={() => {
                play(false);
                pick(i - 1);
              }}
            >
              ←
            </button>
            <button
              onClick={() => {
                if (i === end) pick(0);
                play(!playing);
              }}
            >
              {playing ? (
                <T zh="暂停" en="Pause" />
              ) : (
                <T zh="播放行程" en="Play route" />
              )}
            </button>
            <button
              disabled={i === end}
              onClick={() => {
                play(false);
                pick(i + 1);
              }}
            >
              →
            </button>
          </div>
        </div>
      </div>
    </section>
  );
}
