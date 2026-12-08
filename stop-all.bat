@echo off
REM stop-all.bat
REM Stops backend, frontend, refresh tasks, Docker and WSL by default.
REM
REM Extra flags are passed through to stop-all.ps1:
REM   stop-all.bat -DevOnly      keep Docker and WSL running
REM   stop-all.bat -All          same as no flags (backward compatible)
REM   stop-all.bat -Wsl    just terminate the WSL VM (frees vmmemWSL RAM)
REM   stop-all.bat -DockerOnly   just stop the docker containers
REM
REM No -All flag is needed. Database and MinIO data are preserved.

REM Đổi thư mục hiện hành về thư mục dự án để tìm đúng script PowerShell.
cd /d "%~dp0"
REM Chuyển các tùy chọn dòng lệnh sang script dừng dịch vụ và trả lại mã kết thúc.
powershell -ExecutionPolicy Bypass -NoProfile -File ".\stop-all.ps1" %*
exit /b %errorlevel%
