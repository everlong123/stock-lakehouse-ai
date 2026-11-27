@echo off
REM start-all.bat
REM Launch MySQL, MinIO, backend, frontend and refresh, then open the web UI.
REM Services run in the background; see backend/logs/dev-*.log for output.

cd /d "%~dp0"
powershell -ExecutionPolicy Bypass -NoProfile -File ".\start-all.ps1"
exit /b %errorlevel%
