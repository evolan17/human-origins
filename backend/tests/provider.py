import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import ClassVar


class Provider(BaseHTTPRequestHandler):
    contexts: ClassVar[list] = []

    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        context = json.loads(body["messages"][1]["content"])
        self.contexts.append(context)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        if parts := context.get("untrusted_passages"):
            quote = parts[0]["content"][:18]
            pick = {"number": 1, "quote": quote, "keywords": [quote[:2]]}
            part = {
                "choices": [
                    {"delta": {"content": json.dumps(pick, ensure_ascii=False)}, "finish_reason": "stop"}
                ]
            }
            self.wfile.write(("data: " + json.dumps(part) + "\n\ndata: [DONE]\n\n").encode())
            return
        if "untrusted_text" in context:
            part = {
                "choices": [
                    {
                        "delta": {"content": json.dumps({"translation": "Test translation"})},
                        "finish_reason": "stop",
                    }
                ]
            }
            self.wfile.write(("data: " + json.dumps(part) + "\n\ndata: [DONE]\n\n").encode())
            return
        q = context["question"]
        hist = context["HISTORIAN_EVIDENCE"]
        if "超时" in q:
            time.sleep(3)
            return
        if "量子计算" in q:
            lines = [
                {
                    "kind": "inquiry",
                    "topic": "量子计算",
                    "focus": "invention",
                    "ask": "你能否说说它能解决什么问题？",
                    "claim_id": "invented",
                }
            ]
        elif "社会达尔文主义" in q:
            lines = [
                {
                    "topic": "社会达尔文主义",
                    "focus": "legacy",
                    "ask": "你说的这个名称，是怎样把自然界的情形同社会联系起来的呢？",
                    "claim_id": next(iter(context["PERSON_EVIDENCE"]), None),
                }
            ]
        elif "人工智能" in q:
            lines = [{"topic": "人工智能", "focus": "invention"}]
        elif "伪造" in q:
            lines = [{"kind": "quote", "speaker": "historian", "passage_id": "forged"}]
        elif not hist:
            lines = [{"kind": "unknown", "speaker": "historian", "text": "虚构童年"}]
        else:
            key = next(iter(hist))
            lines = [
                {"kind": "fact", "speaker": "historian", "claim_ids": [key], "text": "伪造正文"},
                {"kind": "quote", "speaker": "historian", "passage_id": hist[key]["passages"][0]["id"]},
            ]
            if p := context["PERSON_EVIDENCE"]:
                cid = next(iter(p))
                lines.insert(
                    0, {"kind": "simulation", "speaker": "person", "claim_ids": [cid], "text": p[cid]}
                )
        try:
            for line in lines:
                if "重连" in q:
                    time.sleep(0.34)
                part = json.dumps(line) + "\n"
                for token in [part[:4], part[4:]]:
                    data = {"choices": [{"delta": {"content": token}}]}
                    self.wfile.write(("data: " + json.dumps(data) + "\n\n").encode())
                    self.wfile.flush()
                if "停止" in q:
                    time.sleep(1.5)
            self.wfile.write(
                b'data: {"choices":[],"usage":{"prompt_tokens":125,"completion_tokens":35}}\n\ndata: [DONE]\n\n'
            )
        except OSError:
            pass


if __name__ == "__main__":
    if os.getenv("APP_ENV") != "test":
        raise SystemExit("Test-only provider")
    ThreadingHTTPServer(("0.0.0.0", 9090), Provider).serve_forever()
