# Multi-stage build for the FastAPI backend.
# Stage 1: builder - install dependencies into a venv we can copy across.
# Stage 2: runtime - slim image with only the venv + source.
#
# NOTE: base image is python:3.12-bookworm (was 3.11-slim).
# The 3.11-slim registry copy on this host's mirror has a corrupt
# libstdc++.so.6 ("invalid ELF header") that breaks apt-get inside the
# container. 3.12-bookworm is fine and we already have it cached locally.
# PYTHON_VERSION pin is mirrored in backend/.python-version.

# Cài phụ thuộc vào môi trường ảo trong giai đoạn build để chép sang image chạy.
FROM python:3.12-bookworm AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /build

# OS deps for wheels (pandas/pyarrow compile against these on slim).
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    gcc \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
# Local Airflow jobs run on CPU. Avoid installing the CUDA runtime in the batch image.
RUN pip install --upgrade pip \
    && pip install --index-url https://download.pytorch.org/whl/cpu "torch>=2.4.0" \
    && pip install -r requirements.txt

# ── Runtime stage ─────────────────────────────────────────────────────────
# Tạo image chạy với môi trường ảo từ giai đoạn trước và các công cụ cần khi vận hành.
FROM python:3.12-bookworm AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    APP_HOME=/app

# Minimal runtime libs (PyMySQL + cryptography + curl for healthcheck)
#
# `cron` is here for the `scheduler` service, which mounts `backend/crontab`
# into /etc/cron.d and runs `cron -f`. Debian's base image does not ship
# cron, so without this package the scheduler container would exit
# immediately with "cron: command not found".
RUN apt-get update && apt-get install -y --no-install-recommends \
    cron \
    curl \
    default-libmysqlclient-dev \
    pkg-config \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --shell /bin/bash app

WORKDIR ${APP_HOME}

# Pre-create writable dirs for runtime user (non-root).
RUN mkdir -p ${APP_HOME}/logs ${APP_HOME}/data ${APP_HOME}/data/models \
    && chown -R app:app ${APP_HOME}

# Copy the prepared venv from the builder stage.
COPY --from=builder /opt/venv /opt/venv

# Copy the application source.
COPY --chown=app:app alembic.ini ${APP_HOME}/alembic.ini
COPY --chown=app:app alembic ${APP_HOME}/alembic
COPY --chown=app:app app ${APP_HOME}/app
COPY --chown=app:app scripts ${APP_HOME}/scripts
COPY --chown=app:app tests ${APP_HOME}/tests
# The crontab is owned by ROOT, not by the runtime user, and is NOT
# group/other-writable. cron refuses to load a crontab file that fails
# those checks ("crontab: installing new crontab: (..): bad file mode"),
# and it would refuse to run the `scheduler` container at all.
COPY --chown=root:root crontab ${APP_HOME}/crontab
RUN chmod 0644 ${APP_HOME}/crontab
COPY --chown=app:app entrypoint.sh /entrypoint.sh
RUN sed -i 's/\r$//' /entrypoint.sh && chmod +x /entrypoint.sh && chown app:app /entrypoint.sh

USER app

EXPOSE 8000

# Compose configures the HTTP probe on the API service only. Airflow runs
# the same image as a batch process and checks its exit status.

# Chạy bước chuẩn bị hạ tầng rồi chuyển sang tiến trình Uvicorn mặc định.
ENTRYPOINT ["/entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
