@echo off
REM Chuyển cả ổ đĩa và thư mục sang backend để Python tìm thấy gói app.
cd /d D:\School\kltn\stock-lakehouse-ai\backend
REM Cho Python biết thư mục gốc chứa mã nguồn backend.
set PYTHONPATH=D:\School\kltn\stock-lakehouse-ai\backend
REM Chạy Uvicorn trong môi trường ảo và ghi cả thông báo lẫn lỗi vào cùng tệp log.
D:\School\kltn\stock-lakehouse-ai\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload > D:\School\kltn\stock-lakehouse-ai\backend\logs\uvicorn.log 2>&1
