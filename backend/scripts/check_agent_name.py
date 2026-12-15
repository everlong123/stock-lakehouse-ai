"""Temporary check: does the agent still call itself by the OLD product name?

Run:  python backend/scripts/check_agent_name.py
"""
# Kiểm tra tên sản phẩm mà Agent sử dụng trong câu trả lời.
import json
import sys
import urllib.request
from uuid import uuid4

OLD = "StockVision AI"
NEW = "Anchor"

url = "http://127.0.0.1:8000/api/v1/agent/chat"
payload = json.dumps(
    {"message": "Ban la gi? Ten san pham cua ban la gi?", "session_id": "rename-check"}
).encode("utf-8")
req = urllib.request.Request(
    url, data=payload, headers={"Content-Type": "application/json; charset=utf-8", "X-Anchor-Chat": str(uuid4())}
)
with urllib.request.urlopen(req, timeout=120) as resp:
    body = json.loads(resp.read().decode("utf-8"))

message = body["data"]["assistant_message"]
print("--- agent reply ---")
print(message)
print("--- checks ---")
print(f"mentions OLD name ({OLD!r}):", OLD.lower() in message.lower())
print(f"mentions NEW name ({NEW!r}):", NEW.lower() in message.lower())
sys.exit(0 if (NEW.lower() in message.lower() and OLD.lower() not in message.lower()) else 1)
