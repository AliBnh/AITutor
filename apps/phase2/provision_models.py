"""Provision the CPU models into the optional local retrieval cache."""
import hashlib
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from fastembed.common.utils import define_cache_dir
from huggingface_hub import snapshot_download
import requests

REPO = "onnx-community/bge-reranker-v2-m3-ONNX"
REVISION = "6f5ff65298512715a1e669753bc754d2bc8f367b"
DIGEST = "912fc1215c2dbff6499700534bd8d31253af01573861abbfc43afd1fab6cce5d"
WEIGHT = Path("onnx/model_int8.onnx")


def verified(path):
    if not path.is_file():
        return False
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == DIGEST


def pinned_snapshot():
    return (define_cache_dir() / "models--onnx-community--bge-reranker-v2-m3-ONNX"
            / "snapshots" / REVISION)


def provision_reranker():
    snapshot = pinned_snapshot()
    if verified(snapshot / WEIGHT):
        return snapshot
    snapshot = Path(snapshot_download(REPO, revision=REVISION, cache_dir=define_cache_dir(),
        allow_patterns=["config.json", "tokenizer.json", "tokenizer_config.json", "special_tokens_map.json"]))
    target = snapshot / WEIGHT
    target.parent.mkdir(exist_ok=True)
    url = f"https://huggingface.co/{REPO}/resolve/{REVISION}/{WEIGHT.as_posix()}?download=true"
    with NamedTemporaryFile(dir=target.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            with requests.get(url, timeout=(15,90), stream=True) as response:
                response.raise_for_status()
                for chunk in response.iter_content(chunk_size=1024 * 1024):
                    stream.write(chunk)
            stream.close()
            if not verified(temporary):
                raise RuntimeError("Reranker weights do not match the reviewed revision")
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)
    return snapshot


if __name__ == "__main__":
    os.environ["AITUTOR_MODELS_OFFLINE"] = "0"
    from rag import embedder

    provision_reranker()
    next(embedder().query_embed("mathématiques"))
    print("Verified and cached Phase 2 retrieval models.")
