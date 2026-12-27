import hashlib
from pathlib import Path
from urllib.request import urlopen

BASE = (
    "https://huggingface.co/Xenova/bge-small-zh-v1.5/resolve/75c43b069aac4d136ba6bc1122f995fedcfd2781/"
)
for name, digest in {
    "tokenizer.json": "48cea5d44424912a6fd1ea647bf4fe50b55ab8b1e5879c3275f80e339e8fae26",
    "onnx/model_quantized.onnx": "15b717c382bcb518ba457b93ea6850ede7f4f1cd8937454aa06972366cd19bcc",
}.items():
    with urlopen(BASE + name, timeout=90) as response:
        body = response.read()
    if hashlib.sha256(body).hexdigest() != digest:
        raise RuntimeError(f"model checksum mismatch: {name}")
    Path(name.split("/")[-1]).write_bytes(body)
