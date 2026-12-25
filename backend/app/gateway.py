"""OpenAI-compatible Chat Completions. Only this worker module reads credentials."""

import json
import os
import re
from urllib.parse import urlsplit

import httpx


class GatewayError(Exception):
    pass


class Invalid(Exception):
    pass


def safe_model(value):
    # Model IDs may be returned in run snapshots. Reject credentials before persistence.
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9:._/-]{0,127}", value) or re.search(
        r"(?i)(?:^|/)(?:sk[-_]|ghp_|github_pat_|AIza|AKIA)|[0-9a-f]{32,}", value
    ):
        return ""
    return value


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
        if not self.key or not safe_model(run.model) or run.model == self.key:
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
        self.deepseek = addr.hostname == "api.deepseek.com"
        self.usage = {"attempts": 0, "reports": 0, "input": 0, "output": 0}
        self.remaining = run.budget["tokens"]

    async def stream(self, messages, retry=False):
        # Reserve part of the total output budget for at most one format repair.
        limit = self.remaining if retry else max(1, self.remaining * 3 // 4)
        self.remaining -= limit
        body = {"model": self.run.model, "stream": True, "messages": messages, "max_tokens": limit}
        if self.deepseek:
            body["thinking"] = {"type": "disabled"}
            body["stream_options"] = {"include_usage": True}
        self.usage["attempts"] += 1
        reported = False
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
                if res.status_code in (400, 401, 402, 403, 429):
                    reason = {
                        400: "请求参数或模型名无效",
                        401: "鉴权失败",
                        402: "余额不足",
                        403: "没有访问权限",
                        429: "供应商限流",
                    }
                    raise GatewayError(f"模型服务 {res.status_code} · {reason[res.status_code]}")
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
                usage = part.get("usage") or {}
                if (
                    isinstance(usage, dict)
                    and not reported
                    and all(
                        type(usage.get(k)) is int and 0 <= usage[k] < 10**9
                        for k in ("prompt_tokens", "completion_tokens")
                    )
                ):
                    self.usage["reports"] += 1
                    self.usage["input"] += usage["prompt_tokens"]
                    self.usage["output"] += usage["completion_tokens"]
                    reported = True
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
