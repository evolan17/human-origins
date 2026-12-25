import { ReactNode } from "react";
import { Shell } from "./shell";
import "./globals.css";
import { Languages } from "./language";
export const metadata = {
  title: { default: "人间来处 · 与过去的人相遇", template: "%s · 人间来处" },
  description: "沿着人物的生平与留下的文字，走近历史。",
};
export default function Layout({ children }: { children: ReactNode }) {
  return (
    <html lang="zh-CN">
      <body>
        <Languages>
          <Shell>{children}</Shell>
        </Languages>
      </body>
    </html>
  );
}
