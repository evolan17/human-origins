import Link from "next/link";
export default function Missing() {
  return (
    <main className="wrap empty">
      未找到档案或资料已撤回。<Link href="/people">返回人物馆</Link>
    </main>
  );
}
