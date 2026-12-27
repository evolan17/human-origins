"""Only public Chinese Wikisource work pages. Never interpret user input as a URL."""

import re
import time
from html.parser import HTMLParser
from urllib.parse import quote

import httpx
from fastapi import HTTPException


class Paragraphs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.depth = 0
        self.omit = []
        self.current = None
        self.parts = []

    def handle_starttag(self, tag, attrs):
        classes = set((dict(attrs).get("class") or "").split())
        if tag == "div":
            if self.depth:
                self.depth += 1
            elif "mw-parser-output" in classes:
                self.depth = 1
        if not self.depth:
            return
        if (
            tag in {"script", "style", "sup", "table", "footer", "nav", "ol", "ul"}
            or (
                tag in {"div", "span"}
                and classes
                & {
                    "noprint",
                    "reference",
                    "reflist",
                    "licenseContainer",
                    "licensetpl",
                    "licensecontainer",
                    "metadata",
                    "mw-editsection",
                    "catlinks",
                }
            )
            or self.omit
            and tag == self.omit[-1]
        ):
            self.omit.append(tag)
        if not self.omit:
            if tag == "p":
                self.current = []
            if tag == "br" and self.current is not None:
                self.current.append("\n")

    def handle_endtag(self, tag):
        if not self.depth:
            return
        if self.omit and tag == self.omit[-1]:
            self.omit.pop()
        if tag == "p" and self.current is not None:
            value = "".join(self.current).strip()
            if value and not re.search(
                "公有[领領]域|Public domain|知[识識]共享|Creative Commons", value
            ):
                self.parts.append(value)
            self.current = None
        if tag == "div":
            self.depth -= 1

    def handle_data(self, data):
        if not self.omit and self.current is not None:
            self.current.append(data)


def fetch(title):
    if not re.fullmatch(r"[一-鿿A-Za-z0-9][一-鿿A-Za-z0-9_（）()· 、，。-]{0,79}", title):
        raise HTTPException(422, "请提供中文维基文库作品页名，不能输入链接、分站或路径")
    url = "https://zh.wikisource.org/wiki/" + quote(title.replace(" ", "_"), safe="")
    headers = {
        "User-Agent": "HumanOrigins/0.1 (https://github.com/evolan17/human-origins)",
        "Accept": "text/html",
        "Accept-Encoding": "identity",
    }
    raw = bytearray()
    end = time.monotonic() + 20
    try:
        with httpx.stream("GET", url, timeout=12, headers=headers, follow_redirects=False) as r:
            if (
                r.status_code != 200
                or "text/html" not in r.headers.get("content-type", "")
                or r.headers.get("content-encoding", "identity") != "identity"
            ):
                raise HTTPException(422, f"文库未返回可解析的正文（HTTP {r.status_code}），请核对页名")
            for buf in r.iter_raw():
                if len(raw) + len(buf) > 2_000_000 or time.monotonic() > end:
                    raise HTTPException(422, "页面过大或下载超时")
                raw.extend(buf)
        html = raw.decode("utf8")
        parser = Paragraphs()
        parser.feed(html)
        parser.close()
    except httpx.HTTPError, ValueError:
        raise HTTPException(502, "未能读取维基文库，请稍后重试")
    if not parser.parts:
        raise HTTPException(422, "未识别到正文段落，请改用人工录入")
    revision = re.search(r'"wgRevisionId":(\d+)', html)
    if revision:
        url = "https://zh.wikisource.org/w/index.php?oldid=" + revision[1]
    return url, parser.parts
