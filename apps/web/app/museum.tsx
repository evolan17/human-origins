"use client";
import { useEffect, useRef, useState, ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import {
  ArrowRight,
  ChevronLeft,
  ChevronRight,
  Expand,
  MessagesSquare,
  Search,
  X,
} from "lucide-react";
import { api, Profile, Card } from "@origins/api";
import Stages from "./stages";
import { T, useEnglish } from "./language";

export function SearchBar({ value = "" }: { value?: string }) {
  const en = useEnglish();
  return (
    <form action="/people" role="search" className="search">
      <Search size={21} aria-hidden />
      <input
        aria-label={en ? "Search people" : "搜索人物"}
        type="search"
        name="q"
        maxLength={80}
        defaultValue={value}
        key={value}
        placeholder={
          en ? "Name, work or passage" : "搜索人物、作品或原文关键词"
        }
      />
      <button>
        <T zh="搜索" en="Search" />
        <ArrowRight size={17} />
      </button>
    </form>
  );
}

export function ArtViewer() {
  const dialog = useRef<HTMLDialogElement>(null);
  const en = useEnglish();
  const open = en ? "View painting" : "赏画";
  return (
    <>
      <button
        type="button"
        className="inspect"
        aria-label={open}
        title={open}
        onClick={() => dialog.current?.showModal()}
      >
        <Expand size={17} />
        <span>{open}</span>
      </button>
      <dialog
        className="panorama"
        ref={dialog}
        aria-label={open}
        onClick={() => dialog.current?.close()}
      >
        <div
          role="img"
          aria-label="月照千山，青绿山水中的一位古代文人"
          className="panorama-art"
        />
        <div className="row">
          <span>
            <T
              zh="月照千山　·　AI 艺术创作"
              en="Moon over mountains · AI illustration"
            />
          </span>
          <button
            className="orb"
            aria-label={en ? "Close" : "关闭赏画"}
            onClick={() => dialog.current?.close()}
          >
            <X size={18} />
          </button>
        </div>
      </dialog>
    </>
  );
}

export function QuickTalk({ person }: { person: Card }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [open, set] = useState(false);
  const en = useEnglish();
  const { data, error } = useQuery({
    queryKey: ["stage-picker", person.version_id],
    queryFn: () => api<Profile>("/persons/" + person.slug),
    enabled: open,
    staleTime: 0,
    retry: false,
  });
  const label = en
    ? "Choose a life stage for " + person.name
    : "选择" + person.name + "的对话阶段";
  return (
    <>
      <button
        type="button"
        className="talk orb"
        aria-label={label}
        title={label}
        onClick={() => {
          set(true);
          dialog.current?.showModal();
        }}
      >
        <MessagesSquare size={19} />
      </button>
      <dialog
        ref={dialog}
        className="picker"
        aria-label={label}
        onClose={() => set(false)}
        onClick={(e) => {
          if (e.currentTarget === e.target) dialog.current?.close();
        }}
      >
        <div>
          <button
            type="button"
            className="close orb"
            aria-label={en ? "Close" : "关闭"}
            onClick={() => dialog.current?.close()}
          >
            <X size={16} />
          </button>
          <div className="kicker">
            {person.era}　/　{person.identity}
          </div>
          <h2>{person.name}</h2>
          {open &&
            (error ? (
              <p role="alert">{error.message}</p>
            ) : data ? (
              <Stages p={data} />
            ) : (
              <p role="status">
                <T zh="正在读取人生阶段…" en="Loading life stages…" />
              </p>
            ))}
          <p className="note">
            <T
              zh="人物由 AI 模拟，史料可查阅原文。"
              en="AI simulation with links to primary sources."
            />
          </p>
        </div>
      </dialog>
    </>
  );
}

export function Gallery({ children }: { children: ReactNode }) {
  const track = useRef<HTMLDivElement>(null);
  const [overflow, setOverflow] = useState(false);
  const en = useEnglish();
  useEffect(() => {
    const scroller = track.current!;
    const update = () =>
      setOverflow(scroller.scrollWidth > scroller.clientWidth + 1);
    const observer = new ResizeObserver(update);
    observer.observe(scroller);
    update();
    return () => observer.disconnect();
  }, []);
  function move(direction: number) {
    const el = track.current;
    if (!el) return;
    const end = el.scrollWidth - el.clientWidth;
    const card = el.querySelector<HTMLElement>(".person");
    if (!card) return;
    const gap = parseFloat(getComputedStyle(card.closest(".cards")!).columnGap);
    const step = card.getBoundingClientRect().width + gap;
    const n = Math.max(1, Math.round((el.clientWidth + gap) / step));
    const left =
      direction === 1 && el.scrollLeft >= end - 2
        ? 0
        : direction === -1 && el.scrollLeft < 2
          ? end
          : el.scrollLeft + direction * step * n;
    el.scrollTo({ left });
  }
  return (
    <section aria-labelledby="features">
      <div className="row galleryHead">
        <h2 id="features">
          <span className="ornament" aria-hidden />
          <T zh="精选人物" en="Featured figures" />
        </h2>
        <div className="galleryControls">
          {overflow && (
            <>
              <button
                className="orb"
                aria-label={en ? "Previous figures" : "上一组人物"}
                onClick={() => move(-1)}
              >
                <ChevronLeft size={18} />
              </button>
              <button
                className="orb"
                aria-label={en ? "Next figures" : "下一组人物"}
                onClick={() => move(1)}
              >
                <ChevronRight size={18} />
              </button>
            </>
          )}
          <Link className="inline" href="/people">
            <T zh="全部人物" en="View all" />
            <ArrowRight size={17} />
          </Link>
        </div>
      </div>
      <div className="galleryScroll" ref={track}>
        {children}
      </div>
    </section>
  );
}
