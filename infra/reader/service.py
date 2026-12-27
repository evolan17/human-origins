"""Stateless CPU inference and bounded document extraction. No credentials or external network."""

import os
import re
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from typing import Literal

import numpy as np
import onnxruntime as ort
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool
from tokenizers import Tokenizer

app = FastAPI(openapi_url=None)
options = ort.SessionOptions()
options.intra_op_num_threads = 2
options.inter_op_num_threads = 1
model = ort.InferenceSession("/model/model_quantized.onnx", options, providers=["CPUExecutionProvider"])
tokenizer = Tokenizer.from_file("/model/tokenizer.json")
tokenizer.enable_truncation(max_length=256)
tokenizer.enable_padding()
ocr_slot = threading.Lock()
inference = threading.Semaphore(2)


@app.get("/health")
def ready():
    return True


class Batch(BaseModel):
    texts: list[str] = Field(min_length=1, max_length=16)


@app.post("/embed")
def embed(batch: Batch):
    if any(len(item) > 2000 for item in batch.texts):
        raise HTTPException(413)
    with inference:
        enc = tokenizer.encode_batch(batch.texts)
        inputs = {
            "input_ids": np.array([i.ids for i in enc], dtype=np.int64),
            "attention_mask": np.array([i.attention_mask for i in enc], dtype=np.int64),
            "token_type_ids": np.array([i.type_ids for i in enc], dtype=np.int64),
        }
        vectors = model.run(None, {i.name: inputs[i.name] for i in model.get_inputs()})[0][:, 0, :]
        return (vectors / np.linalg.norm(vectors, axis=1, keepdims=True)).tolist()


def extract(raw, is_pdf, force, language):
    end = time.monotonic() + 70
    with tempfile.TemporaryDirectory() as folder:

        def run(*args):
            subprocess.run(
                ["prlimit", "--as=805306368", "--fsize=12582912", "--cpu=22", "--", *args],
                check=True,
                cwd=folder,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=min(25, max(0.1, end - time.monotonic())),
                env={**os.environ, "LC_ALL": "C"},
            )

        src = Path(folder, "input")
        src.write_bytes(raw)
        info = Path(folder, "info")
        pages = 1
        if is_pdf:
            with info.open("wb") as f:
                subprocess.run(
                    ["prlimit", "--as=536870912", "--fsize=262144", "--", "pdfinfo", "input"],
                    stdout=f,
                    stderr=subprocess.DEVNULL,
                    stdin=subprocess.DEVNULL,
                    cwd=folder,
                    timeout=6,
                    check=True,
                    env={**os.environ, "LC_ALL": "C"},
                )
            meta = info.read_text(errors="replace")
            count = re.search(r"^Pages:\s+(\d+)", meta, re.MULTILINE)
            if (
                not count
                or not 1 <= (pages := int(count[1])) <= 12
                or re.search(r"Encrypted:\s+yes", meta)
            ):
                raise HTTPException(422, "仅接收未加密且不超过 12 页的 PDF")
        results = []
        for n in range(1, pages + 1):
            txt = Path(folder, "page.txt")
            page_args = ["-f", str(n), "-l", str(n)]
            content = ""
            if is_pdf and not force:
                run("pdftotext", *page_args, "-enc", "UTF-8", "input", "page.txt")
                content = txt.read_text().strip()
            method = "text"
            if not content:
                method = "ocr"
                if is_pdf:
                    run(
                        "pdftoppm",
                        *page_args,
                        "-scale-to",
                        "2300",
                        "-singlefile",
                        "-png",
                        "input",
                        "scan",
                    )
                run(
                    "tesseract",
                    "scan.png" if is_pdf else "input",
                    "page",
                    "-l",
                    {"simplified": "chi_sim+eng", "traditional": "chi_tra+eng", "english": "eng"}[
                        language
                    ],
                    "--psm",
                    "6",
                )
                content = txt.read_text().strip()
            if not content:
                raise HTTPException(422, f"第 {n} 页未读到文字，请移除空白页或提供清晰扫描件")
            if len(content) > 20000:
                raise HTTPException(422, f"第 {n} 页文字过长，请分拆")
            results.append({"page": n, "method": method, "text": content})
        return results


@app.post("/extract")
async def read(
    request: Request,
    force: bool = False,
    language: Literal["simplified", "traditional", "english"] = "simplified",
):
    if not ocr_slot.acquire(False):
        raise HTTPException(429, "正在识别其他文档，请稍后再试")
    try:
        raw = bytearray()
        async for chunk in request.stream():
            raw.extend(chunk)
            if len(raw) > 8 * 1024 * 1024:
                raise HTTPException(413, "文档超过 8 MiB")
        if not raw.startswith((b"%PDF-", b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")):
            raise HTTPException(422, "仅支持 PDF、PNG 或 JPEG")
        return await run_in_threadpool(extract, raw, raw.startswith(b"%PDF-"), force, language)
    except (OSError, ValueError, subprocess.SubprocessError):
        raise HTTPException(422, "文档损坏、加密、超时或超出资源限制，请检查后分拆")
    finally:
        ocr_slot.release()
