import { T } from "../language";
import Link from "next/link";
import { ReactNode } from "react";
import "./library.css";
export default function Layout({ children }: { children: ReactNode }) {
  return (
    <main className="wrap page library">
      <div className="libraryNav">
        <Link href="/explore">
          <T zh="证据检索" en="Search" />
        </Link>
        <Link href="/explore/relations">
          <T zh="人物关系" en="Connections" />
        </Link>
        <Link href="/explore/works">
          <T zh="作品馆" en="Works" />
        </Link>
        <Link href="/explore/timeline">
          <T zh="全球时间轴" en="Timeline" />
        </Link>
        <Link href="/explore/atlas">
          <T zh="历史地图" en="Map" />
        </Link>
        <Link href="/explore/roundtable">
          <T zh="跨时空圆桌" en="Roundtable" />
        </Link>
      </div>
      {children}
    </main>
  );
}
