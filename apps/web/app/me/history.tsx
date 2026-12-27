"use client";
import { useEnglish } from "../language";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";
import { api, Models } from "@origins/api";
import { Heading } from "../shared";
export default function History({ uid }: { uid: string }) {
  const en = useEnglish();
  const { data, error, refetch } = useQuery({
    queryKey: ["chats", uid],
    queryFn: () => api<Models["Chat"][]>("/conversations"),
    staleTime: 0,
  });
  async function erase(id: string) {
    if (
      !confirm(
        en
          ? "Permanently delete this conversation and its citations?"
          : "永久删除这段对话和其中的引用？",
      )
    )
      return;
    try {
      await api("/conversations/" + id, "DELETE");
      await refetch();
    } catch (e) {
      alert((e as Error).message);
    }
  }
  return (
    <section className="history">
      <Heading
        title={en ? "Chat history" : "历史对话"}
        tag={en ? "By date" : "按创建时间"}
      />
      {error?.message}
      {data?.length === 0 && (
        <p className="note">
          {en
            ? "Choose a life stage on a profile to start a conversation."
            : "在人物档案选择人生阶段，即可开始对话。"}
        </p>
      )}
      {data?.map((c) => (
        <div className="row" key={c.id}>
          <Link href={"/chat/" + c.id}>
            <strong>{c.person.name}</strong>　{c.stage.label}　
            <small>
              {new Date(c.created_at).toLocaleString("zh-CN")}　
              {c.active ? (en ? "Generating" : "生成中") : ""}
            </small>
          </Link>
          <button aria-label="删除会话" onClick={() => erase(c.id)}>
            <Trash2 size={18} />
          </button>
        </div>
      ))}
    </section>
  );
}
