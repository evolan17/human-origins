import type { Card } from "./index";
// Five figures per sheet. Never infer slots from API row order.
export const portraits = [
  "su-shi",
  "li-qingzhao",
  "du-fu",
  "charles-darwin",
  "bi-sheng",
  "fan-zhongyan",
  "wang-anshi",
  "sima-guang",
  "su-zhe",
  "abraham-lincoln",
  "han-yu",
  "li-bai",
  "zhuge-liang",
  "tao-yuanming",
  "tao-hongjing",
  "wu-jun",
  "liu-yuxi",
  "ouyang-xiu",
  "zhou-dunyi",
  "du-mu",
  "zheng-he",
  "yu-qian",
  "qi-jiguang",
  "zhang-juzheng",
  "xu-guangqi",
];
export function artOrder(slug: string) {
  const index = portraits.indexOf(slug);
  return index < 0 ? portraits.length : index;
}

const sheets = ["i", "ii", "iii", "iv", "v"];
export function portraitArt(p: Card, preview = false) {
  if (p.portrait) {
    const prefix = preview ? "/api/v1/admin/portraits/" : "/api/v1/portraits/";
    return {
      style: {
        backgroundImage: "url(" + prefix + p.portrait.id + ")",
        backgroundSize: "cover",
        backgroundPosition: "center 32%",
      },
      ai: p.portrait.kind === "ai",
      credit: p.portrait.credit,
    };
  }
  const i = portraits.indexOf(p.slug);
  if (i < 0) return null;
  return {
    style: {
      backgroundImage:
        "url(/portrait-scroll-" + sheets[Math.floor(i / 5)] + ".webp)",
      backgroundSize: "505% auto",
      backgroundPosition: 0.17 + (i % 5) * 24.915 + "% 21%",
    },
    ai: true,
    credit: "",
  };
}
