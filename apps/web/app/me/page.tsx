"use client";
import History from "./history";
import { useMe, useStars } from "../shell";
import { api } from "@origins/api";
import { People, Heading } from "../shared";
import { Button } from "../ui/button";
import Link from "next/link";
export default function Me() {
  const { data: me, isLoading } = useMe(),
    { data: stars } = useStars();
  if (isLoading) return <main className="empty">正在读取馆藏…</main>;
  if (!me)
    return (
      <main className="wrap page">
        <h1>我的馆藏</h1>
        <p className="lead">登录后可查看收藏和历史对话。</p>
        <Button asChild>
          <Link href="/auth?next=/me">登录或注册</Link>
        </Button>
      </main>
    );
  return (
    <main className="wrap page">
      <div className="row pagehead">
        <div>
          <div className="kicker">{me.email}</div>
          <h1>我的馆藏</h1>
        </div>
        <Button
          variant="outline"
          onClick={async () => {
            await api("/auth/logout", "POST");
            location.replace("/");
          }}
        >
          退出登录
        </Button>
      </div>
      <Heading title="收藏人物" tag="私人收藏" />
      {stars?.length ? (
        <People people={stars} />
      ) : (
        <Link className="inline" href="/people">
          去人物馆收藏 →
        </Link>
      )}
      <History uid={me.id} />
      <Link className="inline" href="/explore/roundtable">
        我的圆桌 →
      </Link>
    </main>
  );
}
