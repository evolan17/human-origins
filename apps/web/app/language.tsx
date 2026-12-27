"use client";
import { Globe2, Mic, Volume2, Square } from "lucide-react";
import { Guide, voiceProfile } from "./guide";
import {
  createContext,
  ReactNode,
  useContext,
  useEffect,
  useState,
  useRef,
} from "react";

const Language = createContext({ english: false, toggle: () => {} });
export function Languages({ children }: { children: ReactNode }) {
  const [english, choose] = useState(false);
  useEffect(() => {
    choose(localStorage.getItem("origins.language") === "en");
  }, []);
  useEffect(() => {
    document.documentElement.lang = english ? "en" : "zh-CN";
  }, [english]);
  function toggle() {
    localStorage.setItem("origins.language", english ? "zh" : "en");
    choose(!english);
  }
  return (
    <Language.Provider value={{ english, toggle }}>
      {children}
    </Language.Provider>
  );
}
export function useEnglish() {
  return useContext(Language).english;
}
export function LanguageSwitch() {
  const { english, toggle } = useContext(Language);
  return (
    <button
      title="中文 / English"
      aria-label="中文 / English"
      type="button"
      className="languageSwitch"
      onClick={toggle}
    >
      <Globe2 size={18} aria-hidden />
      {english ? "中文" : "EN"}
    </button>
  );
}
export function T({ zh, en }: { zh: string; en: string }) {
  return useEnglish() ? en : zh;
}
export function Gloss({ text }: { text?: string | null }) {
  const english = useEnglish();
  return english && text ? (
    <p lang="en" className="note" style={{ fontSize: 16, lineHeight: 1.55 }}>
      {text}
    </p>
  ) : null;
}

type Recognition = {
  lang: string;
  onresult: (e: {
    results: ArrayLike<ArrayLike<{ transcript: string }>>;
  }) => void;
  onerror: (e: { error: string }) => void;
  onend: () => void;
  start: () => void;
  stop: () => void;
  abort: () => void;
};
type Engine = new () => Recognition;
export function Dictate({
  value,
  change,
}: {
  value: string;
  change: (x: string) => void;
}) {
  const english = useEnglish();
  const ref = useRef<Recognition | null>(null);
  const [active, record] = useState(false),
    [error, fail] = useState("");
  const latest = useRef(value);
  useEffect(() => {
    latest.current = value;
  }, [value]);
  useEffect(
    () => () => {
      const old = ref.current;
      ref.current = null;
      old?.abort();
    },
    [],
  );
  function begin() {
    fail("");
    if (ref.current) {
      ref.current.stop();
      return;
    }
    const w = window as Window & {
      SpeechRecognition?: Engine;
      webkitSpeechRecognition?: Engine;
    };
    const API = w.SpeechRecognition || w.webkitSpeechRecognition;
    if (!API) {
      fail(
        english
          ? "Dictation is unavailable in this browser."
          : "此浏览器不支持听写，请使用键盘输入。",
      );
      return;
    }
    if (
      !confirm(
        english
          ? "Use the microphone? Your browser may send speech to its recognition service. Review text before sending."
          : "启用麦克风听写？浏览器可能将语音发送给其识别服务。识别结果先填入输入框，不会自动发送。",
      )
    )
      return;
    try {
      const rec = new API();
      ref.current = rec;
      rec.lang = english ? "en-US" : "zh-CN";
      rec.onresult = (e) => {
        if (rec === ref.current)
          change((latest.current + e.results[0][0].transcript).slice(0, 1200));
      };
      rec.onerror = () => {
        if (rec === ref.current)
          fail(
            english
              ? "Dictation failed. Check permission or connection."
              : "听写失败，请检查麦克风权限或连接。",
          );
      };
      rec.onend = () => {
        if (rec === ref.current) {
          record(false);
          ref.current = null;
        }
      };
      rec.start();
      record(true);
    } catch {
      ref.current = null;
      record(false);
      fail(english ? "Microphone unavailable." : "麦克风不可用。");
    }
  }
  return (
    <span>
      <button
        className="voice"
        type="button"
        aria-pressed={active}
        onClick={begin}
      >
        {active ? (
          <Square size={14} aria-hidden />
        ) : (
          <Mic size={16} aria-hidden />
        )}
        {active ? (
          <T zh="停止听写" en="Stop dictation" />
        ) : (
          <T zh="语音输入" en="Dictate" />
        )}
      </button>
      {error && <small role="alert">{error}</small>}
    </span>
  );
}

export function ReadAloud({
  text,
  translation,
  slug,
}: {
  text: string;
  translation?: string | null;
  slug?: string;
}) {
  const [guide, show] = useState(false);
  const english = useEnglish();
  const [playing, play] = useState(false),
    [error, fail] = useState(false);
  const current = useRef<SpeechSynthesisUtterance | null>(null);
  useEffect(
    () => () => {
      if (current.current) {
        current.current = null;
        window.speechSynthesis?.cancel();
      }
    },
    [],
  );
  function read() {
    fail(false);
    const reader = window.speechSynthesis;
    if (!reader || !window.SpeechSynthesisUtterance) {
      fail(true);
      return;
    }
    reader.cancel();
    if (playing) {
      play(false);
      current.current = null;
      return;
    }
    const content = english && translation ? translation : text;
    const line = new SpeechSynthesisUtterance(content);
    line.lang = /[一-鿿]/.test(content) ? "zh-CN" : "en-US";
    if (slug) {
      const options = voiceProfile(slug);
      line.voice =
        reader
          .getVoices()
          .find((v) => v.localService && v.voiceURI === options.voice) ?? null;
      line.rate = options.rate || 1;
      show(!!options.guide);
    }
    const finish = () => {
      if (current.current === line) {
        play(false);
        current.current = null;
      }
    };
    line.onend = finish;
    line.onerror = (e) => {
      if (
        current.current === line &&
        !["interrupted", "canceled"].includes(e.error)
      )
        fail(true);
      finish();
    };
    current.current = line;
    play(true);
    reader.speak(line);
  }
  return (
    <span>
      <button
        className="voice"
        type="button"
        aria-pressed={playing}
        onClick={read}
      >
        {playing ? (
          <Square size={14} aria-hidden />
        ) : (
          <Volume2 size={16} aria-hidden />
        )}
        {playing ? (
          <T zh="停止朗读" en="Stop reading" />
        ) : (
          <T zh="朗读" en="Read aloud" />
        )}
      </button>
      {playing && guide && <Guide />}
      {error && (
        <small role="alert">
          <T
            zh="请检查设备语音包或浏览器支持。"
            en="Check voice support on this device."
          />
        </small>
      )}
    </span>
  );
}
