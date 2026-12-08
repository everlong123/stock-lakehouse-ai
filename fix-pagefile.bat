@echo off
REM ===================================================================
REM  FIX: PAGEFILE - ngan app backend/frontend "tu tat" giua chung.
REM
REM  V Sao can?
REM  Do ngay 24/11/2026: bam "Chay backtest" xong app bien mat khong
REM  dau vet - khong traceback. Windows Event Log, Event 2004:
REM    18:01 - vmmemWSL 8.6GB + python.exe 1.58GB + Cursor.exe 1.1GB
REM    18:09 - vmmemWSL 8.6GB + python.exe 1.60GB + python.exe 1.28GB
REM  Pagefile chi 2GB, AutomaticManagedPagefile=False => het bo nho ao,
REM  Windows kill thang process.
REM
REM  Script nay dat pagefile system-managed tren D: (o C: chi con 20GB).
REM  CAN QUYEN ADMINISTRATOR. Can KHOI DONG LAI may de co hieu luc.
REM ===================================================================
REM Giới hạn các biến đường dẫn trong script và tìm script PowerShell cùng thư mục.
setlocal

set "PS1=%~dp0scripts\system\set-pagefile.ps1"

if not exist "%PS1%" (
    echo [LOI] Khong tim thay script:
    echo        %PS1%
    echo.
    pause
    exit /b 1
)

net session >nul 2>&1
if %errorlevel% neq 0 (
    echo.
    echo [!] Can quyen Administrator. Dang yeu cau...
    echo.
    powershell.exe -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

REM Chuyển việc cấu hình pagefile sang PowerShell với ổ D làm đích.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%PS1%" -Drive D:

echo.
pause >nul
endlocal
