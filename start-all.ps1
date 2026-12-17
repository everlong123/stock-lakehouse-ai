# start-all.ps1
# Start MySQL, MinIO and Airflow in WSL, with the API and web on Windows.
# The launcher exits after checking readiness. Services run in the background;
# their console output is in backend/logs/dev-backend.log and dev-frontend.log.
#
# CÁCH DÙNG:
#   cd D:\School\kltn\stock-lakehouse-ai
#   powershell -ExecutionPolicy Bypass -File .\start-all.ps1
# Hoặc double-click start-all.bat
#
# Use -RebuildBatch after changing code or dependencies packaged into the Airflow batch image.
# Opens http://127.0.0.1:5173 when ready. Stop everything: .\stop-all.ps1

# param khai báo đầu vào. Tham số kiểu switch được bật bằng cách ghi tên cờ khi chạy, ví dụ -NoBrowser.
param([switch]$RebuildBatch, [switch]$NoBrowser)

$ErrorActionPreference = "Continue"
$root      = $PSScriptRoot
$backend   = Join-Path $root "backend"
$frontend  = Join-Path $root "frontend"
$venvPy    = Join-Path $backend  ".venv\Scripts\python.exe"
$backendPort  = 8000
$frontendPort = 5173
$airflowUrl = "http://127.0.0.1:8088"
. (Join-Path $root "scripts\wsl-command.ps1")

# Dừng tiến trình cũ để bản mới có thể dùng các cổng cần thiết.
function Stop-Existing {
    & (Join-Path $root "stop-all.ps1") -DevOnly
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[FAIL] Cannot stop the previous dev processes." -ForegroundColor Red
        exit 1
    }
}

# Đổi tên nhật ký cũ trước khi dịch vụ mở nhật ký mới, kể cả khi tiến trình cũ còn giữ tệp.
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

# Tìm tên tiến trình đang lắng nghe ở cổng được hỏi. param([int]$Port) nhận số cổng dưới dạng số nguyên.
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

# Thử kết nối đến cổng trong khoảng thời gian cho phép. Khi người gọi truyền tên tiến trình, kiểm tra cả
# tiến trình sở hữu cổng.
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

# Thử đọc trạng thái Airflow nhiều lần để chờ dịch vụ sẵn sàng.
function Wait-Airflow {
    param([int]$TimeoutSec = 120)
    $timer = [System.Diagnostics.Stopwatch]::StartNew()
    while ($timer.Elapsed.TotalSeconds -lt $TimeoutSec) {
        try {
            $health = Invoke-RestMethod -Uri "$airflowUrl/health" -TimeoutSec 5 -ErrorAction Stop
            if ($health.metadatabase.status -eq "healthy" -and $health.scheduler.status -eq "healthy") {
                Write-Host "  [OK] Airflow webserver, metadata database and scheduler are ready." -ForegroundColor Green
                return $true
            }
            $lastError = "metadata=$($health.metadatabase.status), scheduler=$($health.scheduler.status)"
        } catch {
            $lastError = $_.Exception.Message
        }
        Start-Sleep -Seconds 2
    }
    Write-Host "  [FAIL] Airflow is not ready: $lastError" -ForegroundColor Red
    return $false
}

# Probe the published services from Windows. WSL can keep serving requests
# even while opening a new wsl.exe session times out.
# Đọc bản trạng thái Airflow đã ghi trong vòng 60 giây gần nhất. ConvertFrom-Json đổi văn bản thành đối
# tượng có thuộc tính.
function Get-AirflowSnapshot {
    try {
        $snapshot = Get-Item (Join-Path $backend "logs\monitor\airflow.json") -ErrorAction Stop
        if ($snapshot.LastWriteTimeUtc -lt [DateTime]::UtcNow.AddSeconds(-60)) { return }
        $status = Get-Content -Raw -LiteralPath $snapshot.FullName -ErrorAction Stop | ConvertFrom-Json -ErrorAction Stop
        return $status
    } catch { return }
}

# Thử lần lượt các địa chỉ WSL và địa chỉ cục bộ để tìm hạ tầng đang phục vụ được MinIO, Airflow và
# MySQL.
function Find-ReadyInfra {
    $status = Get-AirflowSnapshot
    if ($status.scheduler -ne 'healthy' -or -not $status.heartbeat) { return }
    # Check Airflow through the candidate WSL address below. A stale Windows
    # localhost forwarder must not force a Compose restart of healthy services.

    # Containerized app services must release the two native dev ports first.
    foreach ($entry in @(@($backendPort, '^pythonw?$'), @($frontendPort, '^node$'))) {
        $owner = Get-PortOwner -Port $entry[0]
        if ($owner -and $owner -notmatch $entry[1]) { return }
    }
    $addresses = @(Get-NetNeighbor -AddressFamily IPv4 -InterfaceAlias "vEthernet (WSL*" -ErrorAction SilentlyContinue |
        Where-Object { $_.State -in 'Reachable','Stale','Delay','Probe' } |
        Select-Object -ExpandProperty IPAddress)
    foreach ($address in (@($addresses) + '127.0.0.1' | Select-Object -Unique)) {
        $client = New-Object Net.Sockets.TcpClient
        try {
            $response = Invoke-WebRequest "http://${address}:9000/minio/health/ready" -UseBasicParsing -TimeoutSec 2 -ErrorAction Stop
            if ($response.StatusCode -ne 200) { continue }
            $health = Invoke-RestMethod -Uri "http://${address}:8088/health" -TimeoutSec 5 -ErrorAction Stop
            if ($health.metadatabase.status -ne 'healthy' -or $health.scheduler.status -ne 'healthy') { continue }
            if (-not $client.ConnectAsync($address, 3307).Wait(1000)) { continue }
            # A stale localhost forwarder can accept TCP but never deliver MySQL's greeting.
            $stream = $client.GetStream()
            $stream.ReadTimeout = 1500
            $reader = New-Object IO.BinaryReader($stream)
            $header = $reader.ReadBytes(5)
            if ($header.Length -eq 5 -and $header[3] -eq 0 -and $header[4] -eq 10) { return $address }
        } catch { continue } finally { $client.Dispose() }
    }
}

# Khởi chạy các dịch vụ hạ tầng bằng Docker Compose, có kiểm tra trạng thái tác vụ Airflow trước khi
# thay đổi.
function Start-ComposeInfra {
    $status = Get-AirflowSnapshot
    if ($status.state -in 'running','queued') {
        throw "Airflow run $($status.run_id) is active. Retry infrastructure changes after it finishes."
    }
    Write-Host "[docker] Starting MySQL, MinIO and Airflow..." -ForegroundColor Cyan
    $wslRoot = "/mnt/" + $root.Substring(0, 1).ToLowerInvariant() + $root.Substring(2).Replace('\', '/')
    $wslRoot = "'" + $wslRoot.Replace("'", "'\''") + "'"
    # Use one WSL session for Compose and address discovery to avoid flaky reconnects.
    $startInfra = @"
set -e
cd $wslRoot
docker compose stop --timeout 20 backend frontend scheduler
docker compose --profile orchestration build batch-init
docker compose --profile orchestration up -d airflow airflow-status
ip -4 -o addr show eth0 | tr -s ' ' | cut -d' ' -f4 | cut -d/ -f1
hostname -I
"@
    $probe = Invoke-ProjectWsl -Command 'true' -TimeoutSec 20 -Retries 1
    if (-not $probe.Ok) {
        throw "WSL did not accept a startup command. Check Ubuntu-24.04 and run start-all again. $($probe.Output -join ' ')"
    }
    $infraStart = Invoke-ProjectWsl -Command $startInfra -TimeoutSec 900 -Retries 0
    if (-not $infraStart.Ok) {
        $infraStart.Output | ForEach-Object { Write-Host "  $_" -ForegroundColor DarkGray }
        if ($infraStart.TimedOut) {
            Write-Host "  [FAIL] Compose timed out starting Airflow and its dependencies." -ForegroundColor Red
        } else {
            Write-Host "  [FAIL] Compose up returned exit $($infraStart.ExitCode)." -ForegroundColor Red
        }
        exit 1
    }

    # Prefer eth0 for host-networked MinIO, then fall back to non-Docker addresses.
    $wslHostIp = $infraStart.Output | Where-Object { $_ -match '^\d+\.\d+\.\d+\.\d+$' } | Select-Object -First 1
    if (-not $wslHostIp) {
        $wslHostIp = (($infraStart.Output -join " ") -split '\s+' |
            Where-Object { $_ -match '^\d+\.\d+\.\d+\.\d+$' -and $_ -notmatch '^172\.(1[0-9]|2[0-9])\.' } |
            Select-Object -First 1)
    }
    if (-not $wslHostIp) {
        Write-Host "  [FAIL] Cannot determine the current WSL IP address." -ForegroundColor Red
        $infraStart.Output | ForEach-Object { Write-Host "    $_" -ForegroundColor DarkGray }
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
    return $wslHostIp
}

# Khởi chạy dịch vụ ở nền và chuyển đầu ra cùng thông báo lỗi vào tệp nhật ký được truyền vào.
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
Write-Host "  Airflow:  $airflowUrl" -ForegroundColor Gray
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

# Both launchers would otherwise stop each other's new processes on the same ports.
$launcherLock = New-Object Threading.Mutex($false, 'Local\AnchorDevStack-8000-5173')
try {
    try { $acquired = $launcherLock.WaitOne(0) }
    catch [Threading.AbandonedMutexException] { $acquired = $true }
    if (-not $acquired) {
        Write-Host "[dev] Startup is already in progress." -ForegroundColor Yellow
        exit 0
    }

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

    $wslHostIp = if (-not $RebuildBatch) { Find-ReadyInfra }
    if ($wslHostIp) {
        Write-Host "[docker] Reusing MySQL, MinIO and the running Airflow scheduler. Restarting the local app." -ForegroundColor Green
    } else {
        $wslHostIp = Start-ComposeInfra
    }
    $airflowUrl = "http://${wslHostIp}:8088"
    Stop-Existing
    $logDir = Join-Path $backend "logs"
    New-Item -ItemType Directory -Force -Path $logDir | Out-Null
    Release-LogFiles -LogDir $logDir

    # ---- Start the backend in the background ----
    Write-Host "[1/2] Starting backend (uvicorn on :$backendPort)..." -ForegroundColor Cyan
    # Khởi động Uvicorn với địa chỉ WSL để backend trên Windows kết nối được các dịch vụ lưu trữ.
    $backendCmd = "cd /d `"$backend`" && set `"STOCK_LH_WSL_IP=$wslHostIp`" && set `"ORCHESTRATOR=airflow`" && set `"ANCHOR_CATALOG=1`" && title Stock-LH Backend :$backendPort && `"$venvPy`" -m uvicorn app.main:app --host 127.0.0.1 --port $backendPort"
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
        if (-not (Wait-Airflow)) {
            Write-Host "  Check Airflow logs in WSL: docker logs stock-lakehouse-airflow" -ForegroundColor Yellow
            exit 1
        }
        Write-Host "All services are up." -ForegroundColor Green
        Write-Host "  - Web: http://127.0.0.1:$frontendPort" -ForegroundColor Green
        Write-Host "  - Airflow: $airflowUrl/dags/lakehouse_daily/grid" -ForegroundColor Green
        Write-Host "  - MinIO console: http://${wslHostIp}:9001" -ForegroundColor Green
        Write-Host "  - Stop everything: .\stop-all.ps1" -ForegroundColor Green
        if (-not $NoBrowser) { Start-Process "http://127.0.0.1:$frontendPort" }
    } else {
        Write-Host "Some services failed to start. Check the logs for errors." -ForegroundColor Red
        Write-Host "  - Backend:  $logDir\dev-backend.log" -ForegroundColor Gray
        Write-Host "  - Frontend: $logDir\dev-frontend.log" -ForegroundColor Gray
        & (Join-Path $root "stop-all.ps1") -DevOnly
        exit 1
    }
    Write-Host ""
    exit 0
} finally {
    if ($acquired) { $launcherLock.ReleaseMutex() }
    $launcherLock.Dispose()
}
