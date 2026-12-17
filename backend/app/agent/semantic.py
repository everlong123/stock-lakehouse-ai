"""Embedding đa ngôn ngữ chạy cục bộ. Không gửi câu hỏi hay bộ nhớ đến dịch vụ embedding."""
import atexit
import json
import logging
import os
import subprocess
import sys
import threading
from functools import lru_cache
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2] / "data/agent_e5"
_lock = threading.Lock()
logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _load():
    """Nạp một lần cho mỗi tiến trình. Không tải qua mạng trong lúc chat."""
    path = ROOT / "model_quantized.onnx"
    if not path.exists() or os.getenv("ANCHOR_E5", "1") == "0":
        return None
    import onnxruntime as ort
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file(str(ROOT / "tokenizer.json"))
    tokenizer.enable_truncation(max_length=192)
    tokenizer.enable_padding(pad_id=1, pad_token="<pad>")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    return tokenizer, ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])


def _encode(texts, *, query=False):
    """E5 cần tiền tố riêng cho câu hỏi và tài liệu. Chỉ tính trung bình trên token thực."""
    if not texts:
        return None
    try:
        with _lock:
            loaded = _load()
        if not loaded:
            return None
        tokenizer, session = loaded
        prefix = "query: " if query else "passage: "
        batches = []
        for offset in range(0, len(texts), 8):
            tokens = tokenizer.encode_batch([prefix + t for t in texts[offset:offset+8]])
            ids = np.asarray([t.ids for t in tokens], dtype=np.int64)
            mask = np.asarray([t.attention_mask for t in tokens], dtype=np.int64)
            inputs = {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)}
            hidden = session.run(None, {item.name: inputs[item.name] for item in session.get_inputs()})[0]
            pooled = (hidden * mask[:, :, None]).sum(axis=1)
            batches.append(pooled / np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-9))
        return np.concatenate(batches).astype("float32")
    except Exception as exc:
        logger.warning("Không dùng được E5 (%s), giữ tìm kiếm cục bộ", type(exc).__name__)
        return None


_worker = None
_pipe_lock = threading.Lock()


@atexit.register
def _close():
    if _worker is not None and _worker.poll() is None:
        _worker.terminate()
        _worker.wait(timeout=3)


def encode(texts, *, query=False):
    """Cách ly thư viện ONNX khỏi PyTorch trên Windows. Mỗi lượt chỉ gửi văn bản qua ống cục bộ."""
    global _worker
    if not texts or os.getenv("ANCHOR_E5", "1") == "0" or not (ROOT / "model_quantized.onnx").is_file():
        return None
    if not _pipe_lock.acquire(timeout=3):
        return None
    try:
        if _worker is None or _worker.poll() is not None:
            _worker = subprocess.Popen(
                [sys.executable, "-X", "utf8", "-u", __file__], text=True, encoding="utf-8",
                stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        timer = threading.Timer(6, _worker.kill)
        timer.start()
        try:
            _worker.stdin.write(json.dumps([texts, query]) + "\n")
            _worker.stdin.flush()
            result = json.loads(_worker.stdout.readline())
            return np.asarray(result, dtype="float32") if result else None
        finally:
            timer.cancel()
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        logger.warning("Không đọc được vector (%s)", type(exc).__name__)
        _close()
        return None
    finally:
        _pipe_lock.release()


if __name__ == "__main__":
    for line in sys.stdin:
        batch, is_query = json.loads(line)
        vectors = _encode(batch, query=is_query)
        print(json.dumps(vectors.tolist() if vectors is not None else None))
