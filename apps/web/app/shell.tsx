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
    { data: me } = useMe(),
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
    <Button variant="outline" disabled={busy} onClick={toggle}>
      <Bookmark size={17} fill={on ? "currentColor" : "none"} />
      {on ? "取消收藏" : "收藏"}
    </Button>
  );
}
const links = [
  ["/", "首页", "Home"],
  ["/people", "人物馆", "People"],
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
          <b>
            人间
            <br />
            来处
          </b>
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
            <span>人物图像为 AI 艺术想象</span>
          </div>
        </footer>
      )}
    </QueryClientProvider>
  );
}
