"""Đếm riêng từng hội thoại, không ghi câu hỏi hay khóa API vào log."""
from contextvars import ContextVar
from functools import wraps

from app.core.config import settings

_meter = ContextVar("agent_usage", default=None)


def record(model, metadata):
    """Phí phụ thuộc model, gói dịch vụ và số token thực tế mà Gemini báo."""
    usage = _meter.get()
    if usage is None:
        return
    usage["responses"] += 1
    if not metadata or model != settings.gemini_model:
        usage["priced"] = False
    if not metadata:
        return
    usage["input_tokens"] += metadata.get("promptTokenCount", 0)
    usage["output_tokens"] += metadata.get("candidatesTokenCount", 0) + metadata.get("thoughtsTokenCount", 0)


def track(function):
    """ContextVar giữ số liệu riêng giữa các yêu cầu đang chạy đồng thời."""
    @wraps(function)
    def measured(*args, **kwargs):
        usage = {"responses": 0, "input_tokens": 0, "output_tokens": 0, "priced": True}
        token = _meter.set(usage)
        try:
            result = function(*args, **kwargs)
            if usage["responses"]:
                valid = usage.pop("priced")
                incoming, outgoing = settings.agent_input_usd_per_million, settings.agent_output_usd_per_million
                if valid and incoming is not None and outgoing is not None:
                    usage["estimated_usd"] = (usage["input_tokens"]*incoming + usage["output_tokens"]*outgoing) / 1e6
                result["usage"] = usage
            return result
        finally:
            _meter.reset(token)
    return measured
