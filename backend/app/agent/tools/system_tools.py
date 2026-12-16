"""Public knowledge and runtime statistics exposed to the Anchor agent."""

from __future__ import annotations

# Nhập các kiểu và công cụ chuẩn phục vụ đường dẫn và dữ liệu trả về.
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

# Nạp cấu hình, danh sách mã và thành phần truy cập dữ liệu của hệ thống.
from app.agent.finance_guide import GUIDES
from app.core.config import settings
from app.core.constants import (
    CRYPTO_SYMBOLS,
    GLOBAL_SYMBOLS,
    MARKET_INDEXES,
    SUPPORTED_SYMBOLS,
    US_SYMBOLS,
    VN_SYMBOLS,
)
from app.core.logging_config import get_logger
from app.database.session import check_database_connection
from app.forecasting.model_registry import list_trained_models
from app.lakehouse.bronze import BronzeLayer
from app.lakehouse.gold import GoldLayer
from app.lakehouse.silver import SilverLayer
from app.lakehouse.storage_factory import get_storage_backend

logger = get_logger(__name__)


# ── pydantic schemas (no parameters for system queries; kept for parity) ──


# Các schema khai báo bộ lọc, giá trị mặc định và mô tả đầu vào cho tool.
PUBLIC_GUIDES = {
    **GUIDES,
    "storage": "Anchor lưu dữ liệu theo các lớp Bronze, Silver và Gold. Người quản trị bản Docker Compose có thể kiểm tra MINIO_ROOT_USER và MINIO_ROOT_PASSWORD trong cấu hình triển khai. Với tài khoản riêng, hãy liên hệ người cấp quyền.",
    "access": "Người quản trị dịch vụ quản lý tài khoản, mật khẩu và khóa API trong cấu hình triển khai. Chat chỉ có quyền gọi các công cụ phân tích và đọc thông tin công khai của Anchor.",
    "forecast": "Đường dự báo biểu diễn giá kỳ vọng từng phiên. Các kịch bản mô phỏng minh họa những diễn biến có thể xảy ra. Đối chiếu với giá thực tế và phương pháp giữ nguyên giá để đánh giá mô hình.",
    "evaluation": "MAE đo sai số tuyệt đối trung bình theo đơn vị giá. Tỷ lệ đúng chiều đo số bước dự báo đúng hướng tăng giảm. Walk-forward đánh giá lần lượt trên các giai đoạn sau thời điểm huấn luyện.",
    "indicators": "SMA là trung bình động đơn giản. RSI đo tương quan giữa mức tăng và mức giảm gần đây. MACD so sánh hai trung bình động hàm mũ để theo dõi động lượng.",
    "scope": "Anchor tra cứu dữ liệu thị trường, phân tích chỉ báo, dự báo, kiểm thử chiến lược và tra cứu thông tin dự án đã công bố.",
}


# Khai báo kiểu dữ liệu PublicGuideInput. Các thuộc tính như topic có kiểu ghi sau dấu hai chấm.
class PublicGuideInput(BaseModel):
    topic: Literal["storage", "access", "forecast", "evaluation", "indicators", "scope",
                   "close", "session", "volume", "candle", "rsi", "averages", "macd", "bollinger",
                   "direction", "error", "drawdown", "backtest", "walk", "sharpe", "win", "lakehouse"]


# Kết quả là từ điển với các khóa như topic, text.
def get_public_guide(topic: str) -> dict[str, str]:
    return {"topic": topic, "text": PUBLIC_GUIDES[topic]}


# Khai báo kiểu dữ liệu SymbolsInfoInput. Các thuộc tính như region có kiểu ghi sau dấu hai chấm.
class SymbolsInfoInput(BaseModel):
    region: Literal["all", "us", "global", "vn", "crypto", "index"] = Field(
        default="all",
        description="Lọc theo khu vực: 'all' (tất cả), 'us' (Mỹ), 'global' (toàn cầu), "
        "'vn' (Việt Nam qua SSI), 'crypto', 'index'.",
    )


# Khai báo kiểu dữ liệu TrainedModelsInput. Các thuộc tính như symbol có kiểu ghi sau dấu hai chấm.
class TrainedModelsInput(BaseModel):
    symbol: str | None = Field(
        default=None,
        description="Lọc theo mã cụ thể (bỏ trống = tất cả mã đã train).",
    )


# Khai báo kiểu dữ liệu SystemArchitectureInput. Các thuộc tính như detail_level có kiểu ghi sau dấu hai
# chấm.
class SystemArchitectureInput(BaseModel):
    detail_level: Literal["summary", "full"] = Field(
        default="summary",
        description="'summary' = mô tả ngắn gọn; 'full' = kèm chi tiết providers & tools.",
    )


# Khai báo kiểu dữ liệu StorageStatsInput. Các thuộc tính như layer có kiểu ghi sau dấu hai chấm.
class StorageStatsInput(BaseModel):
    layer: Literal["all", "bronze", "silver", "gold", "models", "backtests", "fundamentals", "silver_fundamentals"] = Field(
        default="all",
        description="Lớp lakehouse: 'all' (tổng), 'bronze', 'silver', 'gold', 'models', 'fundamentals'.",
    )


# ── helpers ────────────────────────────────────────────────────────────────


# Đếm object trong lớp lưu trữ; -1 báo lỗi, khác với lớp rỗng có số đếm bằng 0.
def _safe_count(layer: str) -> int:
    """Count objects in a MinIO/local bucket, never raising to the caller."""
    try:
        return int(get_storage_backend().count_objects(layer, ""))
    except Exception as exc:  # noqa: BLE001
        logger.warning("count_objects(%s) failed: %s", layer, exc)
        return -1


# Chỉ trả về đường dẫn mô hình khi thư mục cấu hình tồn tại và truy cập được.
def _models_root() -> Path | None:
    """Return the on-disk model directory if it exists."""
    try:
        path = settings.model_dir_path
        return path if path.exists() else None
    except Exception:
        return None


# Dò registry.json trong thư mục mã hoặc sâu thêm một cấp mô hình.
# Chuẩn hóa tên mã thành chữ hoa, loại trùng và sắp xếp kết quả.
# Dò các mã có mô hình dự báo hiện diện trong nơi lưu mô hình.
def _discover_trained_symbols() -> list[str]:
    """List symbols that have at least one model trained on disk."""
    root = _models_root()
    if root is None:
        return []
    syms: list[str] = []
    try:
        for child in root.iterdir():
            if child.is_dir() and (child / "registry.json").exists():
                syms.append(child.name.upper())
            elif child.is_dir():
                # Some symbols may have a sub-model dir but the registry.json
                # lives a level deeper; treat them as trained if *any* model
                # subdir has registry.json.
                for sub in child.iterdir():
                    if sub.is_dir() and (sub / "registry.json").exists():
                        syms.append(child.name.upper())
                        break
    except Exception as exc:  # noqa: BLE001
        logger.warning("discover trained symbols failed: %s", exc)
    return sorted(set(syms))


# Trích xuất tên mô hình, mã và các chỉ số đánh giá từ registry.
def _summarise_trained_models(symbol: str) -> list[dict[str, Any]]:
    """Return a slim summary for each trained model of a symbol."""
    records = list_trained_models(symbol)
    out: list[dict[str, Any]] = []
    for rec in records:
        out.append(
            {
                "model_name": rec.get("model_name"),
                "symbol": rec.get("symbol", symbol.upper()),
                "mae": rec.get("mae"),
                "rmse": rec.get("rmse"),
                "mape": rec.get("mape"),
                "directional_accuracy": rec.get("directional_accuracy"),
            }
        )
    return out


# ── public tools ──────────────────────────────────────────────────────────


# Trả thông tin danh mục mã để Agent hướng dẫn tra cứu dữ liệu có sẵn.
def get_symbols_info(region: str = "all") -> dict[str, Any]:
    """Trả về thống kê về các mã chứng khoán mà hệ thống hỗ trợ.

    Phân loại theo khu vực (US / toàn cầu / crypto / chỉ số). Khi được hỏi
    kiểu "có bao nhiêu mã?" hoặc "hệ thống theo dõi những mã nào?", agent
    sẽ gọi tool này thay vì bịa số.
    """
    # Chuẩn hóa bộ lọc trước khi thống kê và chọn dữ liệu theo khu vực.
    region = (region or "all").lower().strip()

    # Hợp các nhóm mã để loại trùng; số lượng phản ánh cấu hình, không phải dữ liệu có sẵn.
    configured = set(GLOBAL_SYMBOLS) | set(MARKET_INDEXES) | set(CRYPTO_SYMBOLS) | set(VN_SYMBOLS)

    payload: dict[str, Any] = {
        "total_symbols": len(configured),
        "symbol_count_scope": "unique configured tickers; not a stored-data or forecast-availability count",
        "regions": {
            "us": len(set(US_SYMBOLS)),
            "global": len(set(GLOBAL_SYMBOLS)),
            "vn": len(set(VN_SYMBOLS)),
            "market_indexes": len(set(MARKET_INDEXES)),
            "crypto": len(set(CRYPTO_SYMBOLS)),
        },
        "supported_symbols_count": len(SUPPORTED_SYMBOLS),
        "data_sources": [
            "yfinance (Python package, key-less, 10y+ history)",
            "yahoo_http (direct v8 chart API, browser UA)",
            "alpha_vantage (API key, free tier)",
            "finnhub (API key, free tier, daily candles)",
            "ssi_vn (SSI iBoard public, HOSE/HNX/UPCoM)",
        ],
        "notes": (
            "Tổng đếm mã cấu hình duy nhất; các nhóm có thể giao nhau và không được cộng lại. "
            "Số này không xác nhận dữ liệu hoặc dự báo khả dụng cho từng mã. "
            "US_SYMBOLS là tập curated gồm các blue-chip/mid-cap có thanh khoản tốt. "
            "GLOBAL_SYMBOLS = US_SYMBOLS + EU/JP/HK/CN/IN/BR/CA/AU/KR/TW + ETFs. "
            "Mã Việt Nam chưa có trong GLOBAL_SYMBOLS vì yfinance không cover HOSE/HNX/UPCoM "
            "— chúng đi qua provider ssi_vn, bar NGÀY từ SSI iBoard public API."
        ),
    }

    # Bổ sung thông tin riêng hoặc danh sách mẫu cho khu vực được chọn.
    if region == "us":
        payload["sample_us_symbols"] = US_SYMBOLS[:25]
        payload["us_symbols_total"] = len(US_SYMBOLS)
    elif region == "global":
        payload["global_symbols_total"] = len(GLOBAL_SYMBOLS)
    elif region == "vn":
        payload["vn_symbols_sample"] = VN_SYMBOLS[:25]
        payload["vn_provider"] = "ssi_vn (SSI iBoard public REST)"
    elif region == "crypto":
        payload["crypto_symbols"] = CRYPTO_SYMBOLS
    elif region == "index":
        payload["market_indexes"] = MARKET_INDEXES

    return payload


def get_trained_models(symbol: str | None = None) -> dict[str, Any]:
    """Liệt kê các mô hình đã train (LR / ARIMA / LSTM) trong hệ thống.

    Trả về cả metrics (MAE/RMSE/MAPE/DA) cho mỗi model đã lưu. Khi user hỏi
    "mô hình nào đã train cho VCB?" hoặc "đã có bao nhiêu model?", agent
    sẽ gọi tool này.
    """
    # Khởi tạo cấu trúc kết quả và thống kê trước khi truy cập registry.
    out: dict[str, Any] = {
        "filter_symbol": symbol.upper() if symbol else None,
        "models": [],
        "summary": {
            "total_models": 0,
            "models_by_model_name": {},
            "symbols_with_at_least_one_model": 0,
        },
    }

    try:
        # Có mã lọc: lấy mô hình của mã đó; không có mã: tổng hợp mọi mã đã dò được.
        if symbol:
            models = _summarise_trained_models(symbol)
            out["models"] = models
            out["summary"]["total_models"] = len(models)
            out["summary"]["models_by_model_name"] = {
                m["model_name"]: 1 for m in models if m.get("model_name")
            }
            out["summary"]["symbols_with_at_least_one_model"] = (
                1 if models else 0
            )
        else:
            trained_symbols = _discover_trained_symbols()
            total = 0
            by_name: dict[str, int] = {}
            all_records: list[dict[str, Any]] = []
            for sym in trained_symbols:
                recs = _summarise_trained_models(sym)
                total += len(recs)
                for rec in recs:
                    name = rec.get("model_name") or "unknown"
                    by_name[name] = by_name.get(name, 0) + 1
                    all_records.append(rec)
            # Giới hạn 50 bản ghi trả về; tổng thống kê vẫn tính trên toàn bộ bản ghi.
            out["models"] = all_records[:50]  # cap so the JSON isn't massive
            out["models_truncated"] = len(all_records) > 50
            out["summary"] = {
                "total_models": total,
                "models_by_model_name": by_name,
                "symbols_with_at_least_one_model": len(trained_symbols),
                "trained_symbols_sample": trained_symbols[:20],
            }
    except Exception as exc:  # noqa: BLE001
        logger.warning("get_trained_models failed: %s", exc)
        out["error"] = "Chưa đọc được danh mục mô hình."

    # Kiến trúc được hỗ trợ không đồng nghĩa với mô hình đã được huấn luyện.
    out["model_architecture_supported"] = [
        "linear_regression",
        "arima",
        "lstm",
    ]
    return out


# Trả mô tả các thành phần hệ thống khi người dùng hỏi về Anchor.
def get_system_architecture(detail_level: str = "summary") -> dict[str, Any]:
    """Mô tả kiến trúc Anchor và lịch cập nhật đã cấu hình."""
    from app.agent.tool_registry import TOOL_FUNCTIONS
    from app.services.auto_refresh import get_service

    storage = get_storage_backend()
    # Chuẩn hóa mức chi tiết; thông tin runtime lấy từ cấu hình và backend hiện hành.
    detail_level = (detail_level or "summary").lower().strip()

    payload: dict[str, Any] = {
        "project_name": settings.app_name,
        "purpose": (
            "Nền tảng phân tích thị trường, dự báo chứng khoán và đánh giá chiến lược "
            "với tính năng AI Agent."
        ),
        "layers": {
            "bronze": {
                "description": "Dữ liệu OHLCV thô, append-only, partitioned theo symbol/year/month.",
                "format": "Parquet (columnar, compressed).",
                "schema": [
                    "symbol", "timestamp", "open", "high", "low", "close",
                    "adj_close", "volume", "source", "ingestion_time",
                ],
            },
            "silver": {
                "description": "Dữ liệu đã làm sạch: chuẩn hoá timezone, loại bỏ OHLC không hợp lệ, dedup.",
                "extras": ["fundamentals_silver"],
            },
            "gold": {
                "description": "Features + targets phục vụ ML (không look-ahead leakage).",
                "targets": ["target_close_next", "target_return_next", "target_direction_next"],
            },
        },
        "data_providers": [
            "yfinance (Python package, mặc định)",
            "yahoo_http (direct v8 chart API)",
            "alpha_vantage (cần API key)",
            "finnhub (cần API key, có WebSocket realtime)",
            "ssi_vn (SSI iBoard public, HOSE/HNX/UPCoM)",
            "stooq",
            "web_scraper",
            "multi_source (failover chain)",
        ],
        "models": ["linear_regression", "arima", "lstm"],
        "backtesting": {
            "strategies": ["ma_crossover", "rsi_strategy"],
            "validation": "walk-forward (train_period_days, test_period_days)",
        },
        "auto_refresh": get_service().schedule(),
        "tech_stack": {
            "backend": "FastAPI (Python 3.11+)",
            "storage": "MinIO (S3-compatible) — fallback local filesystem khi MinIO down.",
            "metadata_db": "MySQL (Alembic migrations, pymysql driver).",
            "ingestion": (
                "Apache Airflow (DAG `lakehouse_daily`, UI :8088) gọi "
                "`scripts/run_scheduled_job.py` trong container batch tách khỏi API. "
                "Cron `scheduler` còn là phương án dự phòng (profile `cron`)."
            ),
            "live_view": "Server-Sent Events từ bộ nhớ đệm trong tiến trình (không có message broker).",
            "compute": "Pandas (mặc định), PySpark (opt-in, USE_SPARK=true).",
            "frontend": "React + Vite (FE tách biệt, giao tiếp qua REST).",
        },
        "runtime": {
            "storage_backend": storage.backend_name,
            "data_source": settings.data_source,
            "use_spark": settings.use_spark,
            "llm_provider": settings.llm_provider,
        },
        "agent_tools_count": len(TOOL_FUNCTIONS),
        "agent_tools": sorted(TOOL_FUNCTIONS),
    }

    # Chế độ đầy đủ bổ sung tên biến môi trường và chi tiết nguồn dữ liệu Việt Nam.
    if detail_level == "full":
        payload["env_keys_relevant"] = [
            "DATA_SOURCE", "STORAGE_BACKEND", "USE_SPARK",
            "AUTO_REFRESH_ENABLED", "AUTO_PREDICT_ENABLED",
            "GEMINI_API_KEY", "LLM_PROVIDER",
        ]
        payload["vietnam_data_source"] = {
            "provider": "SSI iBoard public REST API (ssi_vn)",
            "boards": ["MAIN (HOSE)", "HNX", "UPCOM"],
            "note": (
                "Dữ liệu Việt Nam là bar NGÀY từ SSI iBoard. Không có kênh "
                "realtime/tick trong hệ thống này nữa (đã bỏ 11/11/2026)."
            ),
        }

    return payload


# Tóm tắt tình trạng ba tầng lưu trữ cho câu hỏi về dữ liệu hệ thống.
def get_storage_stats(layer: str = "all") -> dict[str, Any]:
    """Thống kê MinIO (hoặc local storage): số object, kích thước, tỉ lệ giữa các layer.

    Dùng để trả lời "Bronze có bao nhiêu parquet file?" hoặc "toàn bộ
    lakehouse chiếm bao nhiêu dung lượng?".
    """
    # Chuẩn hóa bộ lọc và xác định các lớp được thống kê khi chọn tất cả.
    layer = (layer or "all").lower().strip()
    if layer == "fundamentals":
        layer = "silver_fundamentals"
    layers = (
        ("bronze", "stock-bronze"),
        ("silver", "stock-silver"),
        ("gold", "stock-gold"),
        ("models", "stock-models"),
        ("backtests", "stock-backtests"),
        ("silver_fundamentals", "stock-silver-fundamentals"),
    )

    storage = get_storage_backend()
    backend_name = storage.backend_name

    payload: dict[str, Any] = {
        "storage_backend": backend_name,
        "layer": layer,
        "buckets": {},
        "summary": {"total_objects": 0, "layers_with_data": 0},
    }

    # The MinIO backend has a method that returns both count + size; the local
    # backend exposes count_objects only. We degrade gracefully per layer.
    # Đếm object theo lớp; lỗi đếm trả về -1 cùng thông báo lỗi.
    # Với MinIO, thử cộng kích thước object theo byte và quy đổi sang MiB.
    def _stats_for(name: str) -> dict[str, Any]:
        try:
            if backend_name == "minio":
                objects = storage.client.list_objects(storage._bucket(name), prefix="", recursive=True)
                count = total_bytes = 0
                for obj in objects:
                    count += 1
                    total_bytes += obj.size
                return {"count": count, "total_bytes": total_bytes, "size_mb": round(total_bytes / 2**20, 2)}
            return {"count": int(storage.count_objects(name, ""))}
        except Exception:
            return {"count": -1, "error": "Không đọc được thống kê lớp lưu trữ."}

    # Chọn toàn bộ lớp đã khai báo hoặc chỉ lớp được truyền vào.
    target_layers = (
        [name for name, _ in layers]
        if layer == "all"
        else [layer]
    )

    # Chỉ cộng số đếm dương; lớp rỗng hoặc gặp lỗi không tăng tổng.
    for name in target_layers:
        stats = _stats_for(name)
        payload["buckets"][name] = stats
        # Tra 'count' trong stats. Nếu thiếu khóa, c nhận -1.
        c = stats.get("count", -1)
        if c and c > 0:
            payload["summary"]["total_objects"] += c
            payload["summary"]["layers_with_data"] += 1

    stats = payload["buckets"].values()
    payload["summary"]["complete"] = all(item["count"] >= 0 for item in stats)
    if all("total_bytes" in item for item in stats):
        payload["summary"]["total_bytes"] = sum(item["total_bytes"] for item in stats)
    if not payload["summary"]["complete"]:
        payload["summary"]["total_objects"] = None

    # Đếm số mã có phân vùng thực tế, tách biệt với số object trong từng lớp.
    # Add a lightweight live sample from the layer record_count wrappers —
    # these count symbol=* prefixes in the actual lakehouse zone, so they're
    # the most accurate count of "symbols that have at least one partition".
    try:
        payload["live_counts"] = {
            "bronze_symbols": BronzeLayer().record_count(),
            "silver_symbols": SilverLayer().record_count(),
            "gold_symbols": GoldLayer().record_count(),
        }
    except Exception as exc:  # noqa: BLE001
        logger.warning("live_counts failed: %s", exc)

    # Bổ sung trạng thái kết nối cơ sở dữ liệu vào kết quả.
    # Surface MySQL status so the LLM can mention it if relevant
    payload["mysql_connected"] = bool(check_database_connection())

    return payload
