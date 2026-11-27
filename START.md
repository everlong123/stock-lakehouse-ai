# Quick Start

> 📖 **Đọc `LOCAL_DEV.md` trước** — nó là source of truth cho mọi thứ liên quan đến
> setup, troubleshooting, và quyết định local vs Docker.

## 1 lệnh để chạy local

```powershell
# Từ D:\School\kltn\stock-lakehouse-ai
.\start-all.bat
```

MySQL + MinIO trong WSL, backend :8000, frontend :5173 và tác vụ cập nhật
được khởi động. Backend dùng MinIO kể cả khi `.env.local` đang chọn local.

Web tự mở khi sẵn sàng: **http://127.0.0.1:5173**.
Log: `backend/logs/dev-backend.log` và `backend/logs/dev-frontend.log`.

Tắt: `.\stop-all.bat` — mặc định dừng cả backend, frontend, workers,
tasks, containers và WSL; không cần `-All`. Dữ liệu được giữ nguyên.
Muốn chỉ dừng ứng dụng và giữ hạ tầng: `.\stop-all.bat -DevOnly`.

## Khi nào dùng Docker

Code đã ổn định (≥ 1 ngày không regress) thì mới chạy Docker. Xem
`LOCAL_DEV.md` mục "Từ local sang Docker" để biết chi tiết.
