#!/usr/bin/env sh
# Backend container entrypoint.
# Runs Alembic migrations (idempotent) and then execs the CMD.

# Dừng khởi động khi gặp lỗi chưa được xử lý. Các lệnh có nhánh dự phòng chỉ định cách tiếp tục ngay bên cạnh.
set -e

echo "[entrypoint] Waiting for MySQL at ${MYSQL_HOST:-mysql}:${MYSQL_PORT:-3306}..."
# Thử mở kết nối TCP theo chu kỳ để MySQL có thời gian khởi động trước khi Alembic chạy.
python - <<'PY' || true
import os, socket, time
host, port = os.environ.get("MYSQL_HOST", "mysql"), int(os.environ.get("MYSQL_PORT", "3306"))
for _ in range(60):
    try:
        with socket.create_connection((host, port), timeout=2):
            print(f"[entrypoint] MySQL reachable at {host}:{port}")
            break
    except OSError:
        time.sleep(2)
else:
    print("[entrypoint] WARNING: MySQL not reachable after 120s, continuing anyway")
PY

echo "[entrypoint] Running Alembic upgrade head..."
# Áp dụng migration đến revision mới nhất trước khi khởi động API.
alembic upgrade head || echo "[entrypoint] alembic skipped (no migrations yet)"

echo "[entrypoint] Bootstrapping infrastructure (MinIO buckets)..."
# Chuẩn bị các bucket để pipeline có thể ghi dữ liệu vào MinIO.
python scripts/bootstrap_infrastructure.py || echo "[entrypoint] bootstrap skipped"

echo "[entrypoint] Starting: $@"
# Thay tiến trình shell bằng lệnh container để ứng dụng nhận tín hiệu dừng trực tiếp.
exec "$@"
