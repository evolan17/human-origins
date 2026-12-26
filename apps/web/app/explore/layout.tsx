"use client";
import { T } from "../language";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { ReactNode } from "react";
import { rooms } from "../rooms";
import "./library.css";

export default function Layout({ children }: { children: ReactNode }) {
  const path = usePathname();
  return (
    <main className="wrap page library">
      <div className="libraryNav" role="navigation" aria-label="馆藏探索">
        {rooms.map(({ url, zh, en, Icon }) => (
          <Link
            key={url}
            href={url}
            aria-current={
              url === path || (url !== "/explore" && path.startsWith(url + "/"))
                ? "page"
                : undefined
            }
          >
            <Icon size={18} />
            <T zh={zh} en={en} />
          </Link>
        ))}
      </div>
      {children}
    </main>
  );
}
