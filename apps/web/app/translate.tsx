"use client";
import { Languages } from "lucide-react";
import { useState, useEffect, useRef } from "react";
import { api, Models } from "@origins/api";
import { T, useEnglish } from "./language";
import { useMe, enter } from "./shell";
export function Translate({ text }: { text: string }) {
  const english = useEnglish();
  const { data: me } = useMe();
  const [open, expand] = useState(false),
    [target, set] = useState(""),
    [busy, wait] = useState(false),
    [out, show] = useState(""),
    [error, fail] = useState("");
  const current = useRef(0);
  useEffect(
    () => () => {
      current.current++;
    },
    [text],
  );
  const language =
    target || (english ? "en" : /[一-鿿]/.test(text) ? "en" : "zh");
  async function request() {
    const id = ++current.current;
    wait(true);
    fail("");
    show("");
    try {
      let job = await api<Models["Translation"]>("/translations", "POST", {
        text,
        target: language,
      });
      for (let n = 0; n < 72 && job.state === "pending"; n++) {
        await new Promise((resolve) => setTimeout(resolve, 900));
        if (current.current !== id) return;
        job = await api<Models["Translation"]>("/translations/" + job.id);
      }
      if (job.state !== "ready")
        throw new Error(
          english
            ? "Translation unavailable. Try again."
            : "译文暂不可用，请稍后重试。",
        );
      if (current.current === id) show(job.text);
    } catch (e) {
      if (current.current === id) fail((e as Error).message);
    } finally {
      if (current.current === id) wait(false);
    }
  }
  return (
    <>
      <button
        type="button"
        className="voice"
        aria-expanded={open}
        onClick={() =>
          me ? expand(!open) : enter(location.pathname + location.hash)
        }
      >
        <Languages size={16} />
        <T zh="翻译" en="Translate" />
      </button>
      {open && (
        <div
          style={{
            padding: 14,
            borderLeft: "2px solid #ac945e",
            background: "#122331",
            marginBlock: 8,
          }}
        >
          <small>
            <T
              zh="只将这段文字发给已配置的模型。机器译文仅供参考。"
              en="Only this text goes to the configured model. Machine translation may contain errors."
            />
          </small>
          <div className="choices" style={{ marginTop: 10 }}>
            <select
              aria-label="译文语言"
              disabled={busy}
              value={language}
              onChange={(e) => {
                set(e.target.value);
                show("");
              }}
            >
              <option value="en">English</option>
              <option value="zh">简体中文</option>
              <option value="ja">日本語</option>
              <option value="fr">Français</option>
            </select>
            <button
              type="button"
              disabled={busy || text.length > 1200}
              onClick={request}
            >
              {busy ? "…" : <T zh="生成译文" en="Translate now" />}
            </button>
          </div>
          {text.length > 1200 && (
            <small>
              <T zh="单次限 1200 字" en="Limit of 1200 characters" />
            </small>
          )}
          {error && <p role="alert">{error}</p>}
          {out && <p lang={language}>{out}</p>}
        </div>
      )}
    </>
  );
}
