@echo off
REM ===================================================================
REM  DON RAC TAM / CACHE TREN O C:
REM  Chi xoa muc tam & cache. KHONG dung du lieu ca nhan.
REM  KHONG dung project. KHONG dung file he thong dang chay.
REM ===================================================================
REM Giới hạn các biến tạm trong phạm vi script dọn dẹp.
setlocal

set "PS1=%~dp0scripts\system\clean-c-drive.ps1"

if not exist "%PS1%" (
    echo [LOI] Khong tim thay script:
    echo        %PS1%
    echo.
    pause
    exit /b 1
)

echo.
echo ===============================================================
echo   DON RAC TAM / CACHE TREN O C:
echo   Chi xoa muc tam ^& cache - KHONG dung du lieu ca nhan.
echo ===============================================================
echo.
echo   1^) Quet va don that        ^(cache/tam, an toan^)
echo   2^) Chi quet, khong xoa     ^(dry-run - xem se xoa gi^)
echo   3^) Don that + gioi han pagefile tren C:  ^(can quyen Admin^)
echo   4^) Don that + Docker/WSL build cache tren D:
echo   5^) Lan manh: don het ca cache lon ^& Service Worker
echo   6^) DAT PAGEFILE LON (fix app tu tat giua chung) ^(can quyen Admin^)
echo.
set /p CHOICE="   Lua chon [1/2/3/4/5/6] (mac dinh 1): "

if "%CHOICE%"=="" set "CHOICE=1"

echo.
echo   Dang chay... (vai giay)
echo.

REM Lựa chọn thứ hai bổ sung các mục dọn dẹp khác.
if /i "%CHOICE%"=="2" (
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%PS1%" -DryRun
) else if /i "%CHOICE%"=="3" (
    echo.
    echo   [!] Can quyen Administrator de gioi han pagefile.
    echo.
    net session >nul 2>&1
    if %errorlevel% neq 0 (
        echo   Dang yeu cau quyen Administrator...
        powershell.exe -NoProfile -Command "Start-Process -FilePath '%~f0' -ArgumentList '3' -Verb RunAs"
        exit /b
    )
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%PS1%" -ShrinkPagefile
) else if /i "%CHOICE%"=="4" (
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%PS1%" -DockerCleanup
) else if /i "%CHOICE%"=="5" (
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%PS1%" -Aggressive
) else if /i "%CHOICE%"=="6" (
    echo.
    echo   [!] Can quyen Administrator de doi cau hinh pagefile.
    echo.
    net session >nul 2>&1
    if %errorlevel% neq 0 (
        echo   Dang yeu cau quyen Administrator...
        powershell.exe -NoProfile -Command "Start-Process -FilePath '%~f0' -ArgumentList '6' -Verb RunAs"
        exit /b
    )
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\system\set-pagefile.ps1"
) else (
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%PS1%"
)

echo.
echo   Xong. Nhan phim bat ky de dong.
pause >nul
endlocal
