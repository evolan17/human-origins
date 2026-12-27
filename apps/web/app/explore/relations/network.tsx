"use client";
import { useState, useEffect } from "react";
import { api, Models } from "@origins/api";
import { T, Gloss } from "../../language";
import { Evidence } from "../../shared";
import Link from "next/link";
const initial = { page: 1, q: "", slug: "", edition: "" };
export default function Network() {
  const [query, set] = useState(initial),
    [result, show] = useState<Models["NetworkPage"]>(),
    [error, fail] = useState(""),
    [index, pick] = useState(0);
  useEffect(() => {
    let active = true;
    const params = new URLSearchParams({
      page: String(query.page),
      q: query.q,
      slug: query.slug,
    });
    if (query.edition) params.set("edition", query.edition);
    api<Models["NetworkPage"]>("/library/network?" + params)
      .then((data) => {
        if (active) {
          show(data);
          pick(0);
          fail("");
        }
      })
      .catch((e) => {
        if (active) fail(e.message);
      });
    return () => {
      active = false;
    };
  }, [query]);
  const row = result?.paths[index];
  return (
    <section style={{ marginBlock: 42 }}>
      <div className="kicker">COLLECTION INDEX</div>
      <h2>
        <T zh="馆藏知识图谱" en="Collection graph" />
      </h2>
      <p>
        <T
          zh="选择人物或作品展开关联主张。连线表示文献依据，不推断交往或师承。"
          en="Select a person or edition to explore claims. Lines indicate documentary evidence only."
        />
      </p>
      <form
        className="choices"
        onSubmit={(e) => {
          e.preventDefault();
          set({
            ...initial,
            q: String(new FormData(e.currentTarget).get("q") || ""),
          });
        }}
      >
        <input
          name="q"
          maxLength={64}
          aria-label="图谱检索"
          placeholder="人物 / 作品 / 主张"
        />
        <button type="submit">
          <T zh="查找" en="Search" />
        </button>
        <button type="reset" onClick={() => set({ ...initial })}>
          <T zh="全部" en="Reset" />
        </button>
      </form>
      {error ? (
        <p role="alert">{error}</p>
      ) : (
        result && (
          <>
            <div className="columns">
              <div style={{ paddingBlock: 16, minWidth: 0 }}>
                {result.paths.map(({ claim, person }, i) => (
                  <div
                    key={claim.id}
                    style={{
                      display: "grid",
                      gridTemplateColumns: "1fr 1fr 1.4fr",
                      gap: 10,
                      alignItems: "center",
                      paddingBlock: 7,
                      background:
                        "linear-gradient(#5b737a,#5b737a) center/85% 1px no-repeat",
                    }}
                  >
                    <button
                      style={chip}
                      onClick={() => set({ ...initial, slug: person.slug })}
                    >
                      {person.name}
                    </button>
                    <button
                      style={{
                        ...chip,
                        background: i === index ? "#ebc47f" : "#193e49",
                        color: i === index ? "#09202a" : "#f8ead7",
                      }}
                      aria-pressed={index === i}
                      onClick={() => pick(i)}
                    >
                      <T zh="主张" en="Claim" /> {i + 1}
                    </button>
                    <div>
                      {claim.evidence.map((e) => (
                        <button
                          key={e.id}
                          style={{ ...chip, width: "100%" }}
                          onClick={() =>
                            set({ ...initial, edition: e.edition_id })
                          }
                        >
                          《{e.title}》
                        </button>
                      ))}
                    </div>
                  </div>
                ))}
                {!result.paths.length && (
                  <p>
                    <T zh="暂无匹配" en="No results" />
                  </p>
                )}
              </div>
              {row && (
                <div className="folio">
                  <Link href={"/people/" + row.person.slug}>
                    {row.person.name} ↗
                  </Link>
                  <p>{row.claim.body}</p>
                  <Gloss text={row.claim.english} />
                  {row.claim.evidence.map((p) => (
                    <div key={p.id}>
                      <blockquote>{p.content}</blockquote>
                      <Evidence proof={p} />
                    </div>
                  ))}
                </div>
              )}
            </div>
            <div className="choices">
              <button
                disabled={query.page === 1}
                onClick={() => set({ ...query, page: query.page - 1 })}
              >
                ←
              </button>
              {query.page}
              <button
                disabled={!result.more}
                onClick={() => set({ ...query, page: query.page + 1 })}
              >
                →
              </button>
            </div>
          </>
        )
      )}
    </section>
  );
}
const chip = {
  background: "#122937",
  border: "1px solid #466575",
  color: "#f1d093",
  padding: "10px 3px",
  borderRadius: 8,
  overflowWrap: "anywhere" as const,
  fontSize: 15,
};
