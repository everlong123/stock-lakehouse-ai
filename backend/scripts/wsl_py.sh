#!/bin/bash
# Chạy Python trong môi trường WSL với đường dẫn và tham số được chuẩn bị cho dự án.
# Run a Python script inside the WSL distro against the local MinIO lakehouse.
# Usage: ./scripts/wsl_py.sh scripts/diagnose_calendar_gaps.py AAPL MSFT
set -e
cd /mnt/d/School/kltn/stock-lakehouse-ai/backend
# "$@" chuyển nguyên từng đối số của script cho Python, kể cả đối số có khoảng trắng.
exec python3 "$@"
