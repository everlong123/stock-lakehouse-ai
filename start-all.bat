@echo off
REM start-all.bat
REM Launch MySQL, MinIO, Airflow, backend and frontend, then open the web UI.
REM Services run in the background; see backend/logs/dev-*.log for output.

REM Đưa thư mục hiện hành về thư mục dự án theo vị trí của tệp batch.
cd /d "%~dp0"
REM Gọi script khởi động các dịch vụ và trả mã kết thúc về nơi gọi.
powershell -ExecutionPolicy Bypass -NoProfile -File ".\start-all.ps1" %*
exit /b %errorlevel%
