# start-all.ps1
# Start MySQL + MinIO in WSL, local API + web, and the refresh task.
# The launcher exits after checking readiness. Services run in the background;
# their console output is in backend/logs/dev-backend.log and dev-frontend.log.
#
# CÁCH DÙNG:
#   cd D:\School\kltn\stock-lakehouse-ai
#   powershell -ExecutionPolicy Bypass -File .\start-all.ps1
# Hoặc double-click start-all.bat
#
# Opens http://127.0.0.1:5173 when ready. Stop everything: .\stop-all.ps1

# Khởi động MySQL và MinIO trong WSL, sau đó chạy backend và frontend trực tiếp trên Windows.
$ErrorActionPreference = "Continue"
$root      = $PSScriptRoot
$backend   = Join-Path $root "backend"
$frontend  = Join-Path $root "frontend"
$venvPy    = Join-Path $backend  ".venv\Scripts\python.exe"
$backendPort  = 8000
$frontendPort = 5173
. (Join-Path $root "scripts\wsl-command.ps1")

# Dừng tiến trình cũ để bản mới có thể dùng các cổng cần thiết.
function Stop-Existing {
    & (Join-Path $root "stop-all.ps1") -DevOnly
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[FAIL] Cannot stop the previous dev processes." -ForegroundColor Red
        exit 1
    }
    Start-Sleep -Seconds 1
}

function Release-LogFiles {
    <#
    The dev logs are opened in APPEND mode by the backend and the frontend.
    A worker process that outlived its parent keeps that handle open, and
    Windows then refuses to let the next process open the same file for
    appending - the new service dies silently with no error in any log.

    Symptom seen on 23/11/2026: `start-all.ps1` printed
    "[WARN] Backend did not start within 120s" while `dev-backend.log` had
    not been touched since two days earlier and no error was logged anywhere.
    The cause was 17 orphaned `multiprocessing.spawn` workers still holding
    the file.

    Rotating the log to a timestamped sibling and starting a fresh file
    releases the handle without losing any history.
    #>
    param([string]$LogDir)

    foreach ($name in @("dev-backend.log", "dev-frontend.log")) {
        $path = Join-Path $LogDir $name
        if (-not (Test-Path -LiteralPath $path)) { continue }

        $locked = $false
        try {
            $fs = [System.IO.File]::Open($path, 'Open', 'ReadWrite', 'None')
            $fs.Close()
        } catch {
            $locked = $true
        }
        if (-not $locked) { continue }

        $stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
        $backup = Join-Path $LogDir ("{0}.{1}.old" -f $name, $stamp)
        try {
            Move-Item -LiteralPath $path -Destination $backup -Force -ErrorAction Stop
            Write-Host "  [log] '$name' was held by an old process - rotated to $(Split-Path $backup -Leaf)" -ForegroundColor Yellow
        } catch {
            Write-Host "  [WARN] Cannot rotate '$name' (still locked). The service may fail to start." -ForegroundColor Yellow
        }
    }
}

function Get-PortOwner {
    # Returns the name of the process listening on $Port, or $null.
    # Used to tell "our uvicorn is up" apart from "something else already
    # holds this port" (e.g. the backend container publishing 8000:8000).
    param([int]$Port)
    try {
        $conns = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
        if (-not $conns) { return $null }
        $names = @()
        foreach ($c in $conns) {
            $p = Get-Process -Id $c.OwningProcess -ErrorAction SilentlyContinue
            if ($p) { $names += $p.ProcessName }
        }
        if (-not $names) { return $null }
        return ($names | Select-Object -Unique) -join ","
    } catch {
        return $null
    }
}

function Wait-Port {
    param([int]$Port, [string]$Name, [int]$TimeoutSec = 30, [string]$ExpectProcess = "")
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    while ($sw.Elapsed.TotalSeconds -lt $TimeoutSec) {
        $client = New-Object System.Net.Sockets.TcpClient
        try {
            $iar = $client.BeginConnect("127.0.0.1", $Port, $null, $null)
            $ok = $iar.AsyncWaitHandle.WaitOne(500, $false)
            if ($ok) {
                # A completed async connect may have FAILED. EndConnect must
                # succeed before the port can be reported as listening.
                $client.EndConnect($iar)
                $client.Close()
                if ($ExpectProcess) {
                    $owner = Get-PortOwner -Port $Port
                    if ($owner -and $owner -notmatch $ExpectProcess) {
                        # Something else already owns this port - almost always
                        # a container. The local service cannot have bound it.
                        Write-Host "  [FAIL] :$Port is held by '$owner', not $ExpectProcess" -ForegroundColor Red
                        return $false
                    }
                }
                Write-Host "  [OK] $Name listening on :$Port ($([int]$sw.Elapsed.TotalSeconds)s)" -ForegroundColor Green
                return $true
            }
            $client.Close()
        } catch { try { $client.Close() } catch {} }
        Start-Sleep -Milliseconds 500
    }
    Write-Host "  [WARN] $Name did not start within ${TimeoutSec}s" -ForegroundColor Red
    return $false
}

# Chờ backend báo sẵn sàng trước khi mở giao diện.
function Wait-Ready {
    param([int]$TimeoutSec = 120)
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $lastError = "API not responding"
    while ($sw.Elapsed.TotalSeconds -lt $TimeoutSec) {
        try {
            $health = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/health" -TimeoutSec 5
            $storage = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/pipeline/storage/status" -TimeoutSec 10
            if ($storage.backend -ne "minio") {
                Write-Host "  [FAIL] API is using '$($storage.backend)' storage; MinIO is required. Check backend/logs/." -ForegroundColor Red
                return $false
            }
            $status = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/system/status" -TimeoutSec 30
            $web = Invoke-WebRequest -Uri "http://127.0.0.1:5173/" -UseBasicParsing -TimeoutSec 5
            $proxy = Invoke-RestMethod -Uri "http://127.0.0.1:5173/api/v1/health" -TimeoutSec 5
            if ($health.data.status -eq "ok" -and $status.data.mysql.status -eq "connected" -and $storage.available -and $web.StatusCode -eq 200 -and $proxy.data.status -eq "ok") {
                Write-Host "  [OK] API, MySQL, MinIO and web (including API proxy) are ready" -ForegroundColor Green
                return $true
            }
            $lastError = "MySQL=$($status.data.mysql.status), storage=$($storage.available)"
        } catch {
            $lastError = $_.Exception.Message
        }
        Start-Sleep -Seconds 2
    }
    Write-Host "  [FAIL] Backend dependencies are not ready: $lastError" -ForegroundColor Red
    return $false
}

function Start-Window {
    param(
        [string]$Title,
        [string]$Command,
        [string]$LogPath
    )
    # Keep services detached, with persistent logs for startup failures.
    Start-Process -FilePath "cmd.exe" `
        -ArgumentList "/D", "/C", "title $Title && $Command >> `"$LogPath`" 2>&1" `
        -WindowStyle Hidden -ErrorAction Stop
}

Write-Host ""
Write-Host "============================================" -ForegroundColor Cyan
Write-Host "  Anchor - Dev Stack Launcher  " -ForegroundColor Cyan
Write-Host "============================================" -ForegroundColor Cyan
Write-Host "  Backend:  http://127.0.0.1:$backendPort"      -ForegroundColor Gray
Write-Host "  Frontend: http://127.0.0.1:$frontendPort"     -ForegroundColor Gray
Write-Host "  Agent UI: http://127.0.0.1:$frontendPort/agent" -ForegroundColor Gray
Write-Host ""

if (-not (Test-Path $venvPy)) {
    Write-Host "[ERROR] Backend venv not found: $venvPy" -ForegroundColor Red
    Write-Host "        Create it first: cd backend && python -m venv .venv && .venv\Scripts\pip install -r requirements.txt" -ForegroundColor Red
    exit 1
}

if (-not (Test-Path (Join-Path $frontend "node_modules"))) {
    Write-Host "[ERROR] frontend/node_modules missing. Run 'npm install' in frontend/ first." -ForegroundColor Red
    exit 1
}

Stop-Existing

# ---- Re-enable the WSL keepalive task ----
# `stop-all.ps1` disables it (the trigger fires every minute, so merely
# stopping the task lets the next repetition re-attach and bring the VM back).
# Docker lives inside the WSL2 distro, so without this task the distro is torn
# down when the last wsl.exe client exits, and every container dies with it -
# which shows up as "connect failed" on the backend and the frontend.
$keepalive = Get-ScheduledTask -TaskName "WSL-Distro-Keepalive" -ErrorAction SilentlyContinue
if ($keepalive -and $keepalive.State -eq "Disabled") {
    Write-Host "[wsl] Re-enabling 'WSL-Distro-Keepalive'..." -ForegroundColor Cyan
    Enable-ScheduledTask -TaskName "WSL-Distro-Keepalive" -ErrorAction Stop | Out-Null
    # Re-query: the object above still carries the old State.
    $keepalive = Get-ScheduledTask -TaskName "WSL-Distro-Keepalive" -ErrorAction SilentlyContinue
}
if ($keepalive -and $keepalive.State -eq "Ready") {
    Write-Host "[wsl] Starting 'WSL-Distro-Keepalive'..." -ForegroundColor Cyan
    Start-ScheduledTask -TaskName "WSL-Distro-Keepalive" -ErrorAction Stop | Out-Null
    Start-Sleep -Seconds 2
}

# ---- Kick the daily refresh off now ----
# The scheduled task fires at 06:00, when nothing is running yet, so it
# always found the API down and the day was silently missed. Now that
# backend/daily_refresh.py waits for the API to come up, the task is safe on
# its own - but the run is much more useful right after the stack starts, so
# the launcher triggers it here too. The task itself is Hidden and runs under
# pythonw.exe, so nothing pops up on screen.

# ---- Bring the infra containers back up ----
# `docker compose stop` marks a container as manually stopped, so
# `restart: unless-stopped` will NOT bring it back - only `compose up -d` does.
# Without this step the infra (mysql/minio) stays down and
# the backend fails to connect to MySQL.
#
# Named services, NOT `--profile all`: the `backend` container publishes
# 8000:8000 and the `frontend` container 8081:80, so bringing them up steals
# the port from the local dev uvicorn/vite that this script starts right
# after. The symptom is subtle: `Wait-Port` sees the port already open (the
# container owns it) and reports "[OK] Backend listening" even though the
# local uvicorn died with "address already in use".
#
# `--no-deps` is REQUIRED, not just an optimisation: without it, compose
# pulls the backend container up as a side effect and it takes :8000 away
# from the local dev backend.
#
# WHY ONLY mysql AND minio: Apache Kafka and Apache Iceberg were removed
# from the project on 10/11/2026, so there is no broker and no catalog to
# start. Stop the `scheduler` container: this workstation uses the backend's
# refresh thread, so cron would fetch the same symbols at the same time.
Write-Host "[docker] Starting infra containers..." -ForegroundColor Cyan
$wslRoot = "/mnt/" + $root.Substring(0, 1).ToLowerInvariant() + $root.Substring(2).Replace('\', '/')
$wslRoot = "'" + $wslRoot.Replace("'", "'\''") + "'"
# Yêu cầu Compose bật hai dịch vụ lưu trữ và đợi chúng báo sẵn sàng.
$composeUp = "cd $wslRoot && docker compose up -d --no-deps --wait --wait-timeout 120 mysql minio"

# Release :8000 / :8081 first in case the app containers are still up from a
# previous session - they must not hold those ports.
$composeDownApp = "cd $wslRoot && docker compose stop --timeout 20 backend frontend scheduler"

function Invoke-Compose {
    param([string]$Command, [int]$TimeoutSec = 180)
    return Invoke-ProjectWsl -Command $Command -TimeoutSec $TimeoutSec
}

# Release :8000 / :8081 first in case the app containers are still up from a
# previous session - they must not hold those ports.
$appStop = Invoke-Compose -Command $composeDownApp -TimeoutSec 60
if ($appStop.ExitCode -ne 0) {
    $appStop.Output | ForEach-Object { Write-Host "  $_" -ForegroundColor DarkGray }
    Write-Host "  [FAIL] Cannot stop old application containers." -ForegroundColor Red
    exit 1
}

$infraStart = Invoke-Compose -Command $composeUp -TimeoutSec 180
if (-not $infraStart.TimedOut) {
    if ($infraStart.Ok) {
        Write-Host "  [OK] Infra containers up." -ForegroundColor Green
    } else {
        $infraStart.Output | ForEach-Object { Write-Host "  $_" -ForegroundColor DarkGray }
        Write-Host "  [FAIL] compose up returned exit $($infraStart.ExitCode)." -ForegroundColor Red
        exit 1
    }
} else {
    Write-Host "  [FAIL] compose up timed out after 180s." -ForegroundColor Red
    exit 1
}

# The WSL address of the HOST side of the virtual NIC, so Windows can reach
# MinIO (which runs with network_mode: host inside the distro).
#
# WHY NOT JUST "hostname -I" AND TAKE THE FIRST ONE:
# `hostname -I` lists EVERY address, including the Docker bridge interfaces
# (172.17.0.1, 172.18.0.1). Those point at the container network, not at
# MinIO - picking one of them by position is a coin flip. The host address
# is the one on eth0, so read it from there instead.
$ipResult = Invoke-Compose -Command "ip -4 -o addr show eth0 | tr -s ' ' | cut -d' ' -f4 | cut -d/ -f1" -TimeoutSec 20
$wslHostIp = (($ipResult.Output -join " ") -split '\s+' | Where-Object { $_ -match '^\d+\.\d+\.\d+\.\d+$' } | Select-Object -First 1)
if (-not $wslHostIp) {
    # Fallback: the first non-Docker address from `hostname -I`.
    $fallback = Invoke-Compose -Command "hostname -I" -TimeoutSec 20
    $wslHostIp = (($fallback.Output -join " ") -split '\s+' |
        Where-Object { $_ -match '^\d+\.\d+\.\d+\.\d+$' -and $_ -notmatch '^172\.(1[0-9]|2[0-9])\.' } |
        Select-Object -First 1)
}
if (-not $wslHostIp) {
    Write-Host "  [FAIL] Cannot determine the current WSL IP address." -ForegroundColor Red
    $ipResult.Output | ForEach-Object { Write-Host "    $_" -ForegroundColor DarkGray }
    exit 1
}
Write-Host "  [OK] WSL host address: $wslHostIp" -ForegroundColor Green

# MinIO has no Compose healthcheck. Confirm it is reachable from Windows
# before starting an API which would otherwise cache a local-storage fallback.
$minioReady = $false
$minioWait = [System.Diagnostics.Stopwatch]::StartNew()
while ($minioWait.Elapsed.TotalSeconds -lt 60) {
    try {
        $response = Invoke-WebRequest -Uri "http://${wslHostIp}:9000/minio/health/ready" -UseBasicParsing -TimeoutSec 4
        if ($response.StatusCode -eq 200) { $minioReady = $true; break }
    } catch {}
    Start-Sleep -Seconds 2
}
if (-not $minioReady) {
    Write-Host "  [FAIL] MinIO is not reachable at ${wslHostIp}:9000 from Windows." -ForegroundColor Red
    exit 1
}
Write-Host "  [OK] MinIO is ready at ${wslHostIp}:9000" -ForegroundColor Green
$logDir = Join-Path $backend "logs"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
Release-LogFiles -LogDir $logDir

# ---- Start the backend in the background ----
Write-Host "[1/2] Starting backend (uvicorn on :$backendPort)..." -ForegroundColor Cyan
# Khởi động Uvicorn với địa chỉ WSL để backend trên Windows kết nối được các dịch vụ lưu trữ.
$backendCmd = "cd /d `"$backend`" && set `"STOCK_LH_WSL_IP=$wslHostIp`" && title Stock-LH Backend :$backendPort && `"$venvPy`" -m uvicorn app.main:app --host 127.0.0.1 --port $backendPort"
Start-Window -Title "Stock-LH-Backend" -Command $backendCmd -LogPath (Join-Path $logDir "dev-backend.log")

# ---- Start the frontend in the background ----
Write-Host "[2/2] Starting frontend (vite on :$frontendPort)..." -ForegroundColor Cyan
# Khởi động Vite ở cổng đã định để đường dẫn mở trình duyệt trỏ đúng tiến trình.
$frontendCmd = "cd /d `"$frontend`" && title Stock-LH Frontend :$frontendPort && npm run dev -- --strictPort"
Start-Window -Title "Stock-LH-Frontend" -Command $frontendCmd -LogPath (Join-Path $logDir "dev-frontend.log")

Write-Host ""
Write-Host "[wait] Waiting for services to come up..." -ForegroundColor Yellow
$backendUp  = Wait-Port -Port $backendPort  -Name "Backend"  -TimeoutSec 120 -ExpectProcess "python"
$frontendUp = Wait-Port -Port $frontendPort -Name "Frontend" -TimeoutSec 45 -ExpectProcess "node"
$backendReady = $false
if ($backendUp) { $backendReady = Wait-Ready }

Write-Host ""
if ($backendReady -and $frontendUp) {
    $dailyRefresh = Get-ScheduledTask -TaskName "Stock-LH-DailyRefresh" -ErrorAction SilentlyContinue
    if ($dailyRefresh) {
        if ($dailyRefresh.State -eq "Disabled") {
            Enable-ScheduledTask -TaskName "Stock-LH-DailyRefresh" -ErrorAction Stop | Out-Null
        }
        if ($dailyRefresh.State -ne "Running") {
            Write-Host "[refresh] Triggering 'Stock-LH-DailyRefresh'..." -ForegroundColor Cyan
            Start-ScheduledTask -TaskName "Stock-LH-DailyRefresh" -ErrorAction Stop | Out-Null
        }
    }
    Write-Host "All services are up." -ForegroundColor Green
    Write-Host "  - Web: http://127.0.0.1:$frontendPort" -ForegroundColor Green
    Write-Host "  - MinIO console: http://${wslHostIp}:9001" -ForegroundColor Green
    Write-Host "  - Stop everything: .\stop-all.ps1" -ForegroundColor Green
    Start-Process "http://127.0.0.1:$frontendPort"
} else {
    Write-Host "Some services failed to start. Check the logs for errors." -ForegroundColor Red
    Write-Host "  - Backend:  $logDir\dev-backend.log" -ForegroundColor Gray
    Write-Host "  - Frontend: $logDir\dev-frontend.log" -ForegroundColor Gray
    & (Join-Path $root "stop-all.ps1") -DevOnly
    exit 1
}
Write-Host ""
exit 0
