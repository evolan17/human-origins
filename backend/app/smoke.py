"""Explicit opt-in: two paid requests against an already configured local worker."""

import json
import os
import secrets
from uuid import uuid4

import httpx
from websockets.sync.client import connect

from .auth import COOKIE, CSRF, origin


def smoke():
    if (
        os.getenv("APP_ENV") in ("production", "test")
        or not os.getenv("LLM_API_KEY")
        or not os.getenv("LLM_MODEL")
        or os.environ["LLM_MODEL"] == "test-only"
    ):
        raise SystemExit("BLOCKED：需在本地 worker 设置真实模型和密钥")
    with httpx.Client(
        base_url="http://nginx/api/v1/", headers={"origin": origin}, trust_env=False
    ) as client:
        client.get("auth/me").raise_for_status()

        def post(path, data):
            response = client.post(path, json=data, headers={"x-csrf-token": client.cookies[CSRF]})
            response.raise_for_status()
            return response.json()

        post(
            "auth/register",
            {"email": f"smoke-{uuid4()}@example.org", "password": secrets.token_urlsafe(30)},
        )
        p = client.get("persons/su-shi").json()
        stage = next(s for s in p["stages"] if s["as_of_year"] == 1083)
        chat = post("conversations", {"stage_id": stage["id"], "person_id": p["id"]})
        with connect(
            "ws://nginx/api/v1/realtime",
            origin=origin,
            proxy=None,
            additional_headers={"Cookie": COOKIE + "=" + client.cookies[COOKIE]},
        ) as ws:
            for question in [
                "沙湖遇雨时你经历了什么？请附可核对的原文。",
                "接着刚才的话，你在《定风波》末尾写了什么？请引用。",
            ]:
                ws.send(
                    json.dumps(
                        {
                            "protocol_version": "1.0",
                            "conversation_id": chat["id"],
                            "request_id": str(uuid4()),
                            "type": "message.send",
                            "payload": {"content": question},
                        }
                    )
                )
                while True:
                    e = json.loads(ws.recv(timeout=210))
                    if e["type"] in ("error", "agent.failed", "agent.cancelled"):
                        raise SystemExit("FAIL：任务失败，请通过运行记录检查配置")
                    if e["type"] == "agent.completed":
                        break
                run = client.get("runs/" + e["run_id"]).json()
                if run["budget"].get("degraded") or not any(b["citations"] for b in run["result"]):
                    raise SystemExit("FAIL：回答降级或未产生引用")
                print("PASS", run["id"], run["elapsed_ms"], "ms", [b["kind"] for b in run["result"]])
        post("auth/logout", {})


if __name__ == "__main__":
    smoke()
