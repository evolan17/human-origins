"use client";
import { useEffect, useRef, useState } from "react";
import { T } from "./language";

const key = (slug: string) => "origins.reader." + slug;
export function voiceProfile(slug: string) {
  try {
    return JSON.parse(localStorage.getItem(key(slug)) || "{}") as {
      voice?: string;
      rate?: number;
      guide?: boolean;
    };
  } catch {
    return {};
  }
}
export function VoiceOptions({ slug }: { slug: string }) {
  const [voices, list] = useState<SpeechSynthesisVoice[]>([]);
  const [settings, change] = useState<ReturnType<typeof voiceProfile>>({});
  useEffect(() => {
    change(voiceProfile(slug));
    const speech = window.speechSynthesis;
    if (!speech) return;
    const load = () => list(speech.getVoices().filter((v) => v.localService));
    load();
    speech.addEventListener("voiceschanged", load);
    return () => speech.removeEventListener("voiceschanged", load);
  }, [slug]);
  function update(fields: typeof settings) {
    const data = { ...settings, ...fields };
    change(data);
    localStorage.setItem(key(slug), JSON.stringify(data));
  }
  return (
    <details style={{ marginBlock: 16 }}>
      <summary style={{ cursor: "pointer", color: "var(--gold)" }}>
        <T zh="人物朗读设置" en="Voice for this profile" />
      </summary>
      <p className="note">
        <T
          zh="音色按人物保存在此设备，均为合成朗读。视频由原创虚拟讲解员演示。"
          en="Device preferences for synthesized narration and an original virtual guide."
        />
      </p>
      <label>
        <T zh="设备音色" en="Device voice" />
        <select
          value={settings.voice || ""}
          onChange={(e) => update({ voice: e.target.value })}
          style={{ maxWidth: "100%" }}
        >
          <option value="">Auto</option>
          {voices.map((v) => (
            <option key={v.voiceURI} value={v.voiceURI}>
              {v.name} · {v.lang}
            </option>
          ))}
        </select>
      </label>
      <label>
        <T zh="语速" en="Speed" /> {settings.rate || 1}×
        <input
          type="range"
          min={0.65}
          max={1.4}
          step={0.05}
          value={settings.rate || 1}
          onChange={(e) => update({ rate: +e.target.value })}
        />
      </label>
      <label style={{ display: "flex", alignItems: "center", gap: 8 }}>
        <input
          type="checkbox"
          checked={!!settings.guide}
          style={{ width: "auto" }}
          onChange={(e) => update({ guide: e.target.checked })}
        />
        <T zh="朗读时显示视频讲解员" en="Show the video guide while reading" />
      </label>
    </details>
  );
}

// An original brass lantern automaton. No facial image or recorded voice is used.
export function Guide() {
  const video = useRef<HTMLVideoElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const [streaming, start] = useState(false);
  useEffect(() => {
    const surface = canvas.current!,
      element = video.current!,
      ctx = surface.getContext("2d");
    if (!ctx) return;
    const stream = surface.captureStream?.(24);
    if (stream) {
      element.srcObject = stream;
      element
        .play()
        .then(() => start(true))
        .catch(() => start(false));
    }
    const reduce = window.matchMedia(
      "(prefers-reduced-motion: reduce)",
    ).matches;
    const render = () => {
      const t = reduce ? 0 : performance.now() / 1000;
      ctx.fillStyle = "#0e202b";
      ctx.fillRect(0, 0, 420, 230);
      const ellipse = (
        x: number,
        y: number,
        w: number,
        h: number,
        color: string,
      ) => {
        ctx.beginPath();
        ctx.ellipse(x, y, w, h, 0, 0, Math.PI * 2);
        ctx.fillStyle = color;
        ctx.fill();
      };
      ctx.save();
      ctx.translate(210, 120 + Math.sin(t * 2) * 4);
      for (let k = 0; k < 60; k++) {
        const a = (k * Math.PI) / 30;
        ellipse(
          95 * Math.cos(a),
          95 * Math.sin(a),
          k % 5 ? 1 : 2,
          1.5,
          "#967646",
        );
      }
      const glow = ctx.createRadialGradient(0, 0, 10, 0, 0, 100);
      glow.addColorStop(0, "#fff0bc");
      glow.addColorStop(1, "#b26d33");
      ctx.fillStyle = glow;
      ctx.beginPath();
      ctx.roundRect(-65, -53, 130, 110, 35);
      ctx.fill();
      ellipse(0, -56, 60, 11, "#a8723d");
      ellipse(0, -61, 57, 9, "#f4cc8b");
      ellipse(0, -76, 9, 10, "#f1be77");
      ellipse(0, 56, 50, 8, "#ac7446");
      ellipse(0, 62, 42, 6, "#f1be77");
      const blink = t % 4 > 3.84;
      for (const x of [-25, 25]) {
        ellipse(x, -10, 7, blink ? 1 : 10, "#173a42");
        if (!blink) ellipse(x + 2, -14, 2, 2, "#fff");
      }
      ellipse(
        0,
        20,
        12 + Math.sin(t * 9) * 3,
        3 + Math.abs(Math.sin(t * 13)) * 8,
        "#462e23",
      );
      ctx.restore();
    };
    render();
    const timer = setInterval(render, 42);
    return () => {
      clearInterval(timer);
      stream?.getTracks().forEach((track) => track.stop());
      element.srcObject = null;
    };
  }, []);
  return (
    <div>
      <video
        aria-label="虚拟讲解员"
        muted
        playsInline
        ref={video}
        hidden={!streaming}
        style={{ width: "min(100%,350px)" }}
      />
      <canvas
        width={420}
        height={230}
        hidden={streaming}
        ref={canvas}
        style={{ width: "min(100%,350px)" }}
      />
    </div>
  );
}
