"""OpenAI-compatible Chat Completions. Only this worker module reads credentials."""

import json
import os
from urllib.parse import urlsplit

import httpx


class GatewayError(Exception):
    pass


class Invalid(Exception):
    pass


def unpack(line):
    try:
        obj = json.loads(line)
        if not isinstance(obj, dict):
            raise Invalid
        return obj
    except (ValueError, RecursionError) as exc:
        raise Invalid from exc


class ModelGateway:
    def __init__(self, run):
        self.url = os.getenv("LLM_BASE_URL", "").rstrip("/") or "https://api.openai.com/v1"
        self.key = os.getenv("LLM_API_KEY", "")
        if os.getenv("APP_ENV") != "test" and (
            run.model == "test-only" or self.key == "local-test-only"
        ):
            raise GatewayError("测试配置只能用于隔离测试环境")
        if not self.key or not run.model:
            raise GatewayError("模型未配置，请联系管理员设置服务端密钥和模型名称")
        if run.provider != "openai-compatible":
            raise GatewayError("暂不支持该模型供应商协议")
        addr = urlsplit(self.url)
        if addr.scheme != "https" and not (
            addr.scheme == "http"
            and (
                os.getenv("APP_ENV") == "test"
                or (
                    os.getenv("APP_ENV") != "production"
                    and addr.hostname in ("localhost", "127.0.0.1", "host.docker.internal")
                )
            )
        ):
            raise GatewayError("请使用 HTTPS 模型服务")
        self.run = run
        self.remaining = run.budget["tokens"]

    async def stream(self, messages, retry=False):
        # Reserve part of the total output budget for at most one format repair.
        limit = self.remaining if retry else max(1, self.remaining * 3 // 4)
        self.remaining -= limit
        body = {"model": self.run.model, "stream": True, "messages": messages, "max_tokens": limit}
        async with (
            httpx.AsyncClient(timeout=self.run.budget["timeout"]) as client,
            client.stream(
                "POST",
                self.url + "/chat/completions",
                headers={"Authorization": "Bearer " + self.key},
                json=body,
            ) as res,
        ):
            if res.status_code != 200:
                raise GatewayError(f"模型服务返回 {res.status_code}，请检查配置或重试")
            buf = ""
            size = 0
            ended = False
            async for raw in res.aiter_lines():
                size += len(raw)
                if size > 2_000_000:
                    raise Invalid
                if not raw.startswith("data:"):
                    continue
                data = raw[5:].strip()
                if data == "[DONE]":
                    ended = True
                    break
                part = unpack(data)
                if "error" in part:
                    raise GatewayError("模型流异常，请重试")
                if not part.get("choices"):
                    continue
                choice = part["choices"][0]
                if choice.get("finish_reason") == "stop":
                    ended = True
                if choice.get("finish_reason") in ("length", "content_filter"):
                    raise Invalid
                buf += choice.get("delta", {}).get("content") or ""
                while "\n" in buf:
                    line, buf = buf.split("\n", 1)
                    if line.strip():
                        yield unpack(line)
                if len(buf) > 4096:
                    raise Invalid
            if not ended:
                raise GatewayError("模型连接中断，请重试")
            if buf.strip():
                yield unpack(buf)
