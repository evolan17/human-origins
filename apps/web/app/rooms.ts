import {
  Search,
  Orbit,
  BookOpen,
  ScrollText,
  Map,
  MessagesSquare,
} from "lucide-react";

export const rooms = [
  { url: "/explore", zh: "证据检索", en: "Search", Icon: Search },
  { url: "/explore/relations", zh: "人物关系", en: "Connections", Icon: Orbit },
  { url: "/explore/works", zh: "作品馆", en: "Works", Icon: BookOpen },
  {
    url: "/explore/timeline",
    zh: "全球时间轴",
    en: "Timeline",
    Icon: ScrollText,
  },
  { url: "/explore/atlas", zh: "历史地图", en: "Map", Icon: Map },
  {
    url: "/explore/roundtable",
    zh: "跨时空圆桌",
    en: "Roundtable",
    Icon: MessagesSquare,
  },
];
