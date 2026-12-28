"use client";
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { ReactNode, useState } from "react";
import { usePathname } from "next/navigation";
import Link from "next/link";
import { UserRound, Bookmark, Menu, X } from "lucide-react";
import { api, Account, Card } from "@origins/api";
import { Button } from "./ui/button";
import { LanguageSwitch, T } from "./language";

export function useMe() {
  return useQuery({
    queryKey: ["me"],
    queryFn: () => api<Account | null>("/auth/me"),
  });
}
export function useStars() {
  const { data: me } = useMe();
  return useQuery({
    queryKey: ["favorites", me?.id],
    queryFn: () => api<Card[]>("/favorites"),
    enabled: !!me,
  });
}
export function enter(path: string) {
  window.location.href = "/auth?next=" + encodeURIComponent(path);
}
export function Star({ id }: { id: string }) {
  const qc = useQueryClient(),
    { data: me, isLoading } = useMe(),
    { data } = useStars();
  const on = data?.some((p) => p.id === id);
  const [busy, set] = useState(false);
  async function toggle() {
    if (!me) return enter(location.pathname + location.search);
    set(true);
    try {
      if (on) await api("/favorites/" + id, "DELETE");
      else await api("/favorites", "POST", { person_id: id });
      await qc.invalidateQueries({ queryKey: ["favorites"] });
    } catch (e) {
      alert((e as Error).message);
    } finally {
      set(false);
    }
  }
  return (
    <Button variant="outline" disabled={busy || isLoading} onClick={toggle}>
      <Bookmark size={17} fill={on ? "currentColor" : "none"} />
      {on ? "取消收藏" : "收藏"}
    </Button>
  );
}
const links = [
  ["/", "首页", "Home"],
  ["/people", "人物馆", "People"],
  ["/ming", "明史卷", "Ming"],
  ["/explore", "馆藏探索", "Explore"],
  ["/origins", "万物溯源", "Origins"],
  ["/me", "我的馆藏", "My collection"],
];
function Header() {
  const path = usePathname(),
    [open, set] = useState(false),
    { data: me } = useMe();
  return (
    <header>
      <div className="wrap row mast">
        <Link href="/" className="brand">
          <svg
            className="mark"
            viewBox="0 0 52 52"
            fill="none"
            stroke="currentColor"
            aria-hidden="true"
          >
            <path
              d="M4 32a23 23 0 1 1 44 0M5 35c9-2 12 2 21 1s14-4 21-1M8 39c6-1 11 2 18 1s11-3 18-2M12 43c11 1 15 2 28-1M18 47q8 3 16-1"
              strokeLinecap="round"
            />
            <path
              d="M3 31l9-10 4 4L26 11l8 13 4-5 11 12M10 33l7-9m-3 10 12-19-5 14 6-6 7 9M30 31l8-10-3 7 4-2 5 6"
              strokeLinejoin="round"
            />
            <circle
              cx="15.6"
              cy="14.8"
              r="3.5"
              fill="currentColor"
              stroke="none"
            />
          </svg>
          人间来处
        </Link>
        <nav className={open ? "opened" : ""}>
          {links.map(([url, name, en]) => (
            <Link
              key={url}
              aria-current={
                path === url || (url !== "/" && path.startsWith(url + "/"))
                  ? "page"
                  : undefined
              }
              href={url}
              onClick={() => set(false)}
            >
              <T zh={name} en={en} />
            </Link>
          ))}
        </nav>
        <div className="row gap-3">
          <LanguageSwitch />
          <Link
            className="sign"
            href={
              me
                ? "/me"
                : "/auth?next=" +
                  encodeURIComponent(path === "/auth" ? "/" : path)
            }
          >
            <UserRound size={17} />
            {me ? (
              <T zh="个人中心" en="Account" />
            ) : (
              <T zh="登录" en="Sign in" />
            )}
          </Link>
          <button
            className="hamb"
            aria-expanded={open}
            aria-label="切换导航"
            onClick={() => set(!open)}
          >
            {open ? <X /> : <Menu />}
          </button>
        </div>
      </div>
    </header>
  );
}
export function Shell({ children }: { children: ReactNode }) {
  const [client] = useState(
    () =>
      new QueryClient({
        defaultOptions: { queries: { retry: false, staleTime: 15000 } },
      }),
  );
  const path = usePathname();
  return (
    <QueryClientProvider client={client}>
      <Header key={path} />
      {children}
      {!path.startsWith("/chat/") && (
        <footer>
          <div className="wrap row">
            <span>人间来处　·　历史人物馆</span>
            <span>默认肖像为 AI 艺术想象</span>
          </div>
        </footer>
      )}
    </QueryClientProvider>
  );
}
