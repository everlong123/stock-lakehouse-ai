"""Application configuration loaded from environment variables."""

# Trì hoãn đánh giá chú thích kiểu, giúp khai báo kiểu linh hoạt hơn.
from __future__ import annotations

# Thao tác với biến môi trường và nhận diện hệ điều hành.
import os

# Bộ nhớ đệm giữ lại kết quả tạo cấu hình giữa các lần gọi.
from functools import lru_cache

# Kiểm tra và chuẩn hóa địa chỉ IPv4.
from ipaddress import IPv4Address

# Path hỗ trợ xử lý đường dẫn độc lập với hệ điều hành.
from pathlib import Path

# Literal giới hạn các giá trị cấu hình được phép.
from typing import Literal

# Công cụ khai báo trường và kiểm tra giá trị cấu hình bằng Pydantic.
from pydantic import Field, field_validator

# Đọc cấu hình từ biến môi trường và thiết lập cách nạp tệp môi trường.
from pydantic_settings import BaseSettings, SettingsConfigDict

# Phân tích và cập nhật URL kết nối cơ sở dữ liệu.
from sqlalchemy.engine import make_url

# Xác định thư mục backend từ vị trí tệp hiện tại; thư mục cha là gốc dự án.
BACKEND_ROOT = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_ROOT.parent

# .env.local (machine-specific overrides, not committed) is loaded into
# os.environ BEFORE pydantic-settings reads the canonical .env, so values
# in .env.local win. Production deployments should not have .env.local.
# Tệp ghi đè cục bộ nằm trong backend; chỉ xử lý khi tệp tồn tại.
_LOCAL_ENV = BACKEND_ROOT / ".env.local"
if _LOCAL_ENV.exists():
    # Đọc UTF-8 và xử lý lần lượt từng dòng cấu hình.
    for _line in _LOCAL_ENV.read_text(encoding="utf-8").splitlines():
        # Strip leading whitespace and inline comments before "=" parse
        # Bỏ khoảng trắng ngoài dòng trước khi kiểm tra nội dung.
        _stripped = _line.strip()
        # Bỏ qua dòng rỗng, dòng comment và dòng không có dấu bằng.
        if not _stripped or _stripped.startswith("#") or "=" not in _stripped:
            continue
        # Chia tại dấu bằng đầu tiên để giá trị vẫn có thể chứa dấu bằng.
        _k, _, _v = _stripped.partition("=")
        # Chuẩn hóa khoảng trắng quanh tên và giá trị biến.
        _k = _k.strip()
        _v = _v.strip()
        # Remove inline # comments from value (only outside quotes - good enough
        # for our flat .env.local format).
        # Chỉ loại comment sau dấu # khi giá trị không bắt đầu bằng dấu nháy.
        if "#" in _v and not (_v.startswith('"') or _v.startswith("'")):
            _v = _v.split("#", 1)[0].strip()
        # Loại dấu nháy kép hoặc đơn ở hai đầu giá trị.
        _v = _v.strip('"').strip("'")
        # Only set if not already in real env (so exports in shell still win).
        # Biến môi trường đã có sẵn được ưu tiên hơn tệp cục bộ.
        if _k and _k not in os.environ:
            os.environ[_k] = _v
    # Xóa tham chiếu tới các giá trị tạm sau khi đọc tệp.
    _line = _stripped = _k = _v = None


# Tập hợp cấu hình ứng dụng; BaseSettings tự đọc giá trị từ môi trường.
# Định nghĩa cấu hình chạy ứng dụng và đọc các giá trị ghi đè từ môi trường.
class Settings(BaseSettings):
    """Runtime configuration for the Anchor platform."""

    # Cấu hình thứ tự tệp .env, mã hóa và quy tắc xử lý tên/trường.
    model_config = SettingsConfigDict(
        # .env values are loaded after we already injected .env.local into
        # os.environ above, so .env.local wins for any key it defines.
        # Đọc .env trong backend rồi .env tại gốc dự án.
        env_file=(str(BACKEND_ROOT / ".env"), str(PROJECT_ROOT / ".env")),
        # Dùng UTF-8 khi đọc các tệp môi trường.
        env_file_encoding="utf-8",
        # Bỏ qua khóa bổ sung không khai báo trong Settings.
        extra="ignore",
        # Không phân biệt chữ hoa và chữ thường khi đối chiếu tên biến.
        case_sensitive=False,
        # Bảo vệ tiền tố settings_ khỏi xung đột tên thuộc tính.
        protected_namespaces=("settings_",),
    )

    # Tên ứng dụng, môi trường chạy và trạng thái chế độ debug.
    app_name: str = "Anchor"
    app_env: Literal["development", "production", "test"] = "development"
    app_debug: bool = True

    # Địa chỉ, cổng, tiền tố API và danh sách nguồn CORS dạng chuỗi phân cách bằng dấu phẩy.
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    api_prefix: str = "/api/v1"
    forecast_train_token: str = Field(default="", repr=False, exclude=True)
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174,http://localhost:5175,http://127.0.0.1:5175,https://*.vercel.app"

    # Thông số MySQL và URL kết nối mặc định; URL riêng có thể ghi đè.
    mysql_host: str = "localhost"
    mysql_port: int = 3306
    mysql_database: str = "stock_lakehouse"
    mysql_user: str = "root"
    mysql_password: str = "123456"
    database_url: str = "mysql+pymysql://root:123456@localhost:3306/stock_lakehouse"

    # Chọn bộ lưu trữ cục bộ hoặc MinIO và thư mục dữ liệu.
    storage_backend: Literal["local", "minio"] = "local"
    data_root: str = "data"

    # Địa chỉ, thông tin truy cập, HTTPS và tên bucket cho từng loại dữ liệu.
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "minioadmin"
    minio_secret_key: str = "minioadmin"
    minio_secure: bool = False
    minio_bucket_bronze: str = "stock-bronze"
    minio_bucket_silver: str = "stock-silver"
    minio_bucket_gold: str = "stock-gold"
    minio_bucket_models: str = "stock-models"
    minio_bucket_backtests: str = "stock-backtests"
    minio_bucket_silver_fundamentals: str = "stock-silver-fundamentals"

    # Bật Spark và khai báo tên ứng dụng cùng địa chỉ Spark master.
    use_spark: bool = False
    spark_app_name: str = "stock-lakehouse"
    spark_master: str = "local[*]"

    # Gemini Free API (Google AI Studio - free tier)
    # Khóa truy cập Gemini; chuỗi rỗng là giá trị mặc định.
    gemini_api_key: str = ""
    agent_redis_url: str = ""
    agent_planner_seconds: float = 5
    agent_generation_seconds: float = 6
    agent_input_usd_per_million: float | None = None
    agent_output_usd_per_million: float | None = None
    # Default model. The old "gemini-2.0-flash-exp" alias now returns HTTP 404
    # ("no longer available"), and the "gemini-flash-latest" alias HANGS for
    # 75s+ on this project key before the socket times out - both were making
    # the agent look like it was "thinking" for minutes before falling back.
    # "gemini-3.5-flash-lite" answers in ~1.5s and stays inside the free tier.
    # Tên mô hình Gemini được chọn mặc định.
    gemini_model: str = "gemini-3.5-flash-lite"
    # Địa chỉ gốc của API Gemini.
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta"
    # Per-HTTP-attempt timeout. Kept short on purpose: a hung model must fail
    # fast so the fallback chain can move on instead of burning the request.
    # Thời gian chờ tối đa tính bằng giây cho mỗi lần gọi HTTP.
    gemini_timeout_seconds: int = 25

    # ── Background work (off for a "minimal" / demo run) ───────────────────
    # Each of these spawns a background thread that keeps the box busy even
    # when nobody is looking at the UI. Turn them off to run the API in a
    # low-footprint mode; the REST endpoints still work, they just don't
    # proactively fetch or re-count anything.
    #
    #   warm_layer_counts_on_start -> pre-counts Bronze/Silver/Gold objects at
    #     startup. This walks ~300k objects in MinIO, so it costs 20-30s of
    #     CPU on boot for a page the user may never open.
    # Bật đếm trước số đối tượng ở các lớp dữ liệu khi khởi động.
    warm_layer_counts_on_start: bool = True
    #   crawl_enabled -> continuous background fetch every crawl_interval_seconds.
    #   auto_refresh_enabled -> incremental Bronze->Silver->Gold refresh pass
    #     (966 symbols) once per day; keep AUTO_REFRESH_ON_START=0 so boot stays fast.
    # Bật làm mới dữ liệu tự động trong nền.
    auto_refresh_enabled: bool = True
    # Who owns the EOD batch. `inprocess` = FastAPI thread (start-all.ps1).
    # `airflow` / `cron` = dedicated orchestrator; the API must not also refresh.
    orchestrator: Literal["inprocess", "airflow", "cron"] = "inprocess"

    # Automatic next-session forecasting.
    #
    # When this is on, the refresh pass calls `predict_symbol()` for every
    # symbol that has a trained model, right after its Silver/Gold layers
    # are rebuilt, and stores the result in the `predictions` table.
    #
    # WHY IT IS OFF BY DEFAULT
    # ------------------------
    # The `predictions` table needs its Alembic migration (0002). With the
    # flag on and the migration missing, the write fails - and a failed write
    # must never take the refresh pass down with it. The code catches that
    # and skips the symbol, but then the flag would be lying about what the
    # system does, so it defaults to off until the migration is applied.
    #
    # NOTE: this NEVER trains a model. It only uses models that already
    # exist on disk. Training happens manually, on a machine with enough
    # RAM for the LSTM.
    # Bật dự báo tự động bằng mô hình đã huấn luyện; mặc định tắt.
    auto_predict_enabled: bool = False
    # The model used for the automatic next-session forecast. It must be a
    # model that has already been trained for the symbol.
    #
    # WHY LINEAR REGRESSION AND NOT ARIMA
    # -----------------------------------
    # Measured on the lakehouse (13/11/2026): 973 symbols have a trained
    # `linear_regression` model, 8 have `arima`, 6 have `lstm`. Pointing
    # this at `arima` would silently skip ~965 symbols - the forecast would
    # "succeed" for a handful of tickers and produce nothing for the rest
    # of the universe, without any error.
    #
    # Linear regression is also the model the scheduled universe job uses
    # (`run_scheduled_job.py universe-forecast --model linear_regression`),
    # so both paths agree on the number.
    # Chọn loại mô hình đã huấn luyện cho dự báo tự động.
    auto_predict_model: str = "linear_regression"

    # LLM provider selection: "gemini" (recommended - free tier) or "local"
    # (offline tool router fallback when no API key is configured).
    # Chọn nhà cung cấp LLM Gemini hoặc bộ định tuyến cục bộ.
    llm_provider: Literal["gemini", "local"] = "gemini"

    # Server-side deadline for one agent chat request.
    #
    # WHY: the frontend aborts an axios request after 90s and shows
    # "Yêu cầu mất quá lâu". When the server keeps working after that abort,
    # the user sees a timeout even though the answer was about to arrive, and
    # the orphaned work keeps competing for CPU and MinIO connections with
    # the next request.
    #
    # The deadline is deliberately shorter than the frontend's 90s so the
    # server can return a real, actionable error (a 504 with an explanation)
    # instead of letting the client time out blind. Raise it only if the
    # tool set gets genuinely slower; the auto-refresh contention that used
    # to dominate these requests has been fixed, so the heavy tools now
    # finish in seconds rather than minutes.
    # Giới hạn thời gian xử lý yêu cầu chat phía máy chủ, tính bằng giây.
    agent_request_timeout_seconds: int = 75

    # Mã chứng khoán, chu kỳ và khoảng lịch sử mặc định.
    default_symbol: str = "AAPL"
    default_interval: str = "1d"
    default_lookback_days: int = 3650  # ~10 years (exceeds 5-year requirement)

    # Single-interval lakehouse - only daily bars are collected.
    # Intraday (1h/15m/5m) collection is intentionally disabled so the
    # Bronze/Silver/Gold tables stay 1d-aligned and easy to reason about.

    # Thư mục mô hình và hạt giống ngẫu nhiên phục vụ khả năng tái lập.
    model_dir: str = "data/models"
    random_seed: int = 42

    # Tỷ lệ chia dữ liệu thành tập huấn luyện, xác thực và kiểm thử.
    train_ratio: float = 0.70
    validation_ratio: float = 0.15
    test_ratio: float = 0.15

    # Độ dài chuỗi, kiến trúc và siêu tham số huấn luyện mô hình LSTM.
    lstm_sequence_length: int = 60
    lstm_hidden_size: int = 64
    lstm_num_layers: int = 2
    lstm_dropout: float = 0.2
    lstm_learning_rate: float = 0.001
    lstm_batch_size: int = 32
    lstm_epochs: int = 20
    lstm_patience: int = 5

    # Ba tham số p, d, q của ARIMA, lưu dưới dạng chuỗi phân cách bằng dấu phẩy.
    arima_order: str = "5,1,0"

    # Các nguồn dữ liệu được phép lựa chọn; mặc định dùng yfinance.
    data_source: Literal[
        "yfinance",
        "yfinance_direct",
        "alpha_vantage",
        "finnhub",
        "web_scraper",
        "vnstock",
        "ssi_vn",
        "yahoo_http",
        "stooq",
        "multi_source",
    ] = "yfinance"
    # Thời gian chờ và thông tin xác thực cho các nguồn dữ liệu bên ngoài.
    yfinance_timeout: int = 30
    alpha_vantage_api_key: str = ""
    finnhub_api_key: str = ""
    finnhub_webhook_secret: str = ""

    # Crawler settings
    # Bật crawler, đặt chu kỳ chạy theo giây và danh sách mã cần thu thập.
    crawl_enabled: bool = True
    crawl_interval_seconds: int = 300  # 5 minutes
    # US stocks: top 5 liquid tickers — enough for the demo, easy to reason about.
    crawl_symbols: str = "AAPL,MSFT,NVDA,TSLA,GOOGL"

    # Mức độ ghi log và đường dẫn tệp log.
    log_level: str = "INFO"
    log_file: str = "logs/app.log"

    # Kiểm tra từng tỷ lệ chia dữ liệu khi tạo hoặc xác thực cấu hình.
    # Kiểm tra tỷ lệ dùng cho các thiết lập cần nằm trong khoảng hợp lệ.
    @field_validator("train_ratio", "validation_ratio", "test_ratio")
    @classmethod
    def validate_ratio(cls, value: float) -> float:
        # Chỉ chấp nhận tỷ lệ nằm giữa 0 và 1, không bao gồm hai đầu.
        if value <= 0 or value >= 1:
            raise ValueError("Split ratios must be between 0 and 1.")
        # Trả lại giá trị hợp lệ cho Pydantic.
        return value

    # Duyệt self.cors_origins.split(','), lần lượt đặt mỗi phần tử vào item để tạo kết quả.
    @property
    # Chuyển chuỗi CORS thành danh sách, bỏ khoảng trắng và phần tử rỗng.
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    # Biến BACKEND_ROOT giữ kết quả được chuyển về nơi gọi.
    @property
    # Cung cấp đường dẫn tuyệt đối tới thư mục backend.
    def backend_root(self) -> Path:
        return BACKEND_ROOT

    # Biến path giữ kết quả được chuyển về nơi gọi.
    @property
    # Chuyển thư mục dữ liệu tương đối thành đường dẫn tính từ backend.
    def data_root_path(self) -> Path:
        path = Path(self.data_root)
        # Giữ nguyên đường dẫn tuyệt đối; nối backend khi đường dẫn tương đối.
        if not path.is_absolute():
            path = BACKEND_ROOT / path
        return path

    # Biến path giữ kết quả được chuyển về nơi gọi.
    @property
    # Chuyển thư mục mô hình tương đối thành đường dẫn tính từ backend.
    def model_dir_path(self) -> Path:
        path = Path(self.model_dir)
        # Giữ nguyên đường dẫn tuyệt đối; nối backend khi đường dẫn tương đối.
        if not path.is_absolute():
            path = BACKEND_ROOT / path
        return path

    # Biến path giữ kết quả được chuyển về nơi gọi.
    @property
    # Chuyển đường dẫn log tương đối thành đường dẫn tính từ backend.
    def log_file_path(self) -> Path:
        path = Path(self.log_file)
        # Giữ nguyên đường dẫn tuyệt đối; nối backend khi đường dẫn tương đối.
        if not path.is_absolute():
            path = BACKEND_ROOT / path
        return path

    # Trả về 3 giá trị theo thứ tự parts[0], parts[1], parts[2].
    @property
    # Tách chuỗi ARIMA thành bộ ba số nguyên và kiểm tra số lượng.
    def arima_order_tuple(self) -> tuple[int, int, int]:
        # Bỏ khoảng trắng quanh từng phần rồi chuyển sang số nguyên.
        parts = [int(item.strip()) for item in self.arima_order.split(",")]
        # Báo lỗi khi số tham số khác ba.
        if len(parts) != 3:
            raise ValueError("ARIMA_ORDER must be three integers, e.g. 5,1,0")
        return parts[0], parts[1], parts[2]

    # Ghép cấu hình kết nối thành URL để SQLAlchemy mở cơ sở dữ liệu.
    @property
    # Ưu tiên URL có sẵn; chỉ ghép từ thông số MySQL khi URL rỗng.
    def sqlalchemy_url(self) -> str:
        # Trả trực tiếp URL kết nối đã cấu hình.
        if self.database_url:
            return self.database_url
        # Ghép URL SQLAlchemy theo định dạng MySQL dùng trình điều khiển PyMySQL.
        return (
            f"mysql+pymysql://{self.mysql_user}:{self.mysql_password}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}"
        )


# Lưu cấu hình sau lần tạo đầu tiên để các lần gọi tiếp theo dùng chung.
# Cung cấp cấu hình đã nạp cho API và các tác vụ nền.
@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    # Khởi tạo cấu hình từ giá trị mặc định và môi trường.
    config = Settings()
    # The Windows launcher supplies the current WSL address. WSL changes this
    # address after shutdown. The full-stack launcher uses the Compose ports,
    # not obsolete relay ports or local-storage overrides in .env.local.
    # Chỉ đọc địa chỉ WSL do launcher cung cấp khi đang chạy trên Windows.
    wsl_ip = os.environ.get("STOCK_LH_WSL_IP") if os.name == "nt" else None
    # Khi có địa chỉ WSL, chuyển kết nối MySQL và MinIO sang địa chỉ này.
    if wsl_ip:
        # Xác thực địa chỉ IPv4 trước khi sử dụng.
        host = str(IPv4Address(wsl_ip))
        # Chọn MinIO và cập nhật máy chủ, cổng MySQL theo cấu hình Compose.
        config.storage_backend = "minio"
        config.mysql_host = host
        config.mysql_port = 3307
        # Thay host và cổng trong URL hiện tại, giữ mật khẩu trong URL kết quả.
        config.database_url = make_url(config.database_url).set(host=host, port=3307).render_as_string(hide_password=False)
        # Cập nhật địa chỉ API MinIO theo host WSL.
        config.minio_endpoint = f"{host}:9000"
    # Trả về cấu hình đã áp dụng các điều chỉnh theo môi trường.
    return config


# Tạo sẵn cấu hình dùng chung khi module được nạp.
settings = get_settings()
