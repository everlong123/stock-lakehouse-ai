"""Tải một lần, kiểm tra SHA-256 rồi mới cho bộ tìm kiếm đọc mô hình."""
import hashlib
import shutil
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "data/agent_e5"
BASE = "https://huggingface.co/Xenova/multilingual-e5-small/resolve/761b726dd34fb83930e26aab4e9ac3899aa1fa78/"
FILES = {
    "onnx/model_quantized.onnx": "f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193",
    "tokenizer.json": "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
}


def install():
    ROOT.mkdir(parents=True, exist_ok=True)
    for name, checksum in FILES.items():
        target = ROOT / Path(name).name
        if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() == checksum:
            continue
        temp = target.with_suffix(".part")
        with urllib.request.urlopen(BASE + name, timeout=90) as response, temp.open("wb") as output:
            shutil.copyfileobj(response, output)
        if hashlib.sha256(temp.read_bytes()).hexdigest() != checksum:
            raise ValueError(f"Sai mã kiểm tra của {name}")
        temp.replace(target)
        print(target.name, "OK")


if __name__ == "__main__":
    install()
