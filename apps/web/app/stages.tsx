"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { api, Models, Profile } from "@origins/api";
import { MessagesSquare } from "lucide-react";
import { Button } from "./ui/button";
import { enter, useMe } from "./shell";
import { T } from "./language";
export default function Stages({
  p,
  compact = false,
  current,
}: {
  p: Profile;
  compact?: boolean;
  current?: string;
}) {
  const [id, set] = useState(
    current && p.stages.some((s) => s.id === current)
      ? current
      : p.stages.at(-1)?.id,
  );
  const router = useRouter(),
    { data: me, isLoading } = useMe(),
    [busy, wait] = useState(false),
    [error, fail] = useState("");
  const stage = p.stages.find((s) => s.id === id);
  if (!stage) return null;
  async function start() {
    if (!me)
      return enter(
        "/people/" +
          encodeURIComponent(p.slug) +
          "?stage=" +
          encodeURIComponent(id || ""),
      );
    wait(true);
    try {
      const chat = await api<Models["Chat"]>("/conversations", "POST", {
        person_id: p.id,
        stage_id: id,
      });
      router.push("/chat/" + chat.id);
    } catch (e) {
      fail((e as Error).message);
      wait(false);
    }
  }
  return (
    <div className="stage">
      <label>
        <T zh="人生阶段" en="Life stage" />
        <select value={id} onChange={(e) => set(e.target.value)}>
          {p.stages.map((s) => (
            <option key={s.id} value={s.id}>
              {s.label}
            </option>
          ))}
        </select>
      </label>
      <p className="note">{stage.description}</p>
      <Button disabled={busy || isLoading} onClick={start}>
        <MessagesSquare size={17} />
        {compact ? (
          <T zh="开启新会话" en="New chat" />
        ) : (
          <T zh={"与" + p.name + "对话"} en={"Talk to " + p.name} />
        )}
      </Button>
      {compact && (
        <p className="note">
          <T
            zh="切换阶段后另开会话，原记录保留。"
            en="A new stage opens a separate chat. Your previous messages are kept."
          />
        </p>
      )}
      <p role="alert">{error}</p>
    </div>
  );
}
