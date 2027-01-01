"use client";
import { useEnglish } from "../language";
import History from "./history";
import { Center } from "../personal";
import Membership from "./membership";
import { useMe, useStars } from "../shell";
import { api } from "@origins/api";
import { People, Heading } from "../shared";
import { Button } from "../ui/button";
import Link from "next/link";
export default function Me() {
  const en = useEnglish();
  const { data: me, isLoading } = useMe(),
    { data: stars } = useStars();
  if (isLoading)
    return <main className="empty">{en ? "Loading…" : "正在读取馆藏…"}</main>;
  if (!me)
    return (
      <main className="wrap page">
        <h1>{en ? "My collection" : "我的馆藏"}</h1>
        <p className="lead">
          {en
            ? "Sign in to view favorites and past conversations."
            : "登录后可查看收藏和历史对话。"}
        </p>
        <Button asChild>
          <Link href="/auth?next=/me">
            {en ? "Sign in or register" : "登录或注册"}
          </Link>
        </Button>
      </main>
    );
  return (
    <main className="wrap page">
      <div className="row pagehead">
        <div>
          <div className="kicker">{me.email}</div>
          <h1>{en ? "My collection" : "我的馆藏"}</h1>
        </div>
        <Button
          variant="outline"
          onClick={async () => {
            await api("/auth/logout", "POST");
            location.replace("/");
          }}
        >
          {en ? "Sign out" : "退出登录"}
        </Button>
      </div>
      <Heading
        title={en ? "Favorite people" : "收藏人物"}
        tag={en ? "Private" : "私人收藏"}
      />
      {stars?.length ? (
        <People people={stars} />
      ) : (
        <Link className="inline" href="/people">
          {en ? "Browse people →" : "去人物馆收藏 →"}
        </Link>
      )}
      <Membership key={me.id} />
      <Center key={"personal" + me.id} />
      <History uid={me.id} />
      <Link className="inline" href="/explore/roundtable">
        {en ? "My roundtables →" : "我的圆桌 →"}
      </Link>
    </main>
  );
}
