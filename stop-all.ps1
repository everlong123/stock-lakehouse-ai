# stop-all.ps1
# Stop backend, frontend, background tasks, Docker containers and WSL by default.
# Usage:
#   .\stop-all.ps1              # everything, including WSL memory
#   .\stop-all.ps1 -DevOnly     # backend/frontend/tasks only, keep Docker/WSL
#   .\stop-all.ps1 -DockerOnly  # Docker containers only
#   .\stop-all.ps1 -Wsl         # WSL only
# -All remains accepted for compatibility; it is no longer required.

# Các cờ đầu vào chọn phạm vi dừng của môi trường phát triển.
param(
    [switch]$All,
    [switch]$DevOnly,
    [switch]$DockerOnly, # chỉ docker, không đụng dev
    [switch]$Wsl         # chỉ tắt WSL (giải phóng vmmemWSL)
)

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$distro = "Ubuntu-24.04"
. (Join-Path $root "scripts\wsl-command.ps1")

# Dừng tiến trình backend và frontend cục bộ trước khi giải phóng hạ tầng.
function Stop-Dev {
    # Prevent the daily trigger from leaving another refresh process behind.
    $refresh = Get-ScheduledTask -TaskName "Stock-LH-DailyRefresh" -ErrorAction SilentlyContinue
    if ($refresh) {
        Disable-ScheduledTask -InputObject $refresh | Out-Null
        Stop-ScheduledTask -InputObject $refresh
    }

    Write-Host "[dev] Stopping this project's backend, frontend and workers..." -ForegroundColor Yellow
    $processes = @(Get-CimInstance Win32_Process)
    $python = Join-Path $root "backend\.venv\Scripts\python.exe"
    $pythonw = Join-Path $root "backend\.venv\Scripts\pythonw.exe"
    $rootPattern = [regex]::Escape($root)
    $targets = New-Object 'System.Collections.Generic.HashSet[int]'

    # The set of Python interpreters this project is allowed to touch.
    #
    # WHY THIS IS NOT JUST "the venv python"
    # ---------------------------------------
    # A venv's `python.exe` is a thin launcher: on this machine it re-execs
    # the SYSTEM interpreter (C:\Users\acer\AppData\Local\Programs\Python\
    # Python311\python.exe) and passes the venv through PYTHONHOME/PYTHONPATH.
    # So every WORKER process the backend spawns reports the system
    # interpreter as its ExecutablePath, not the venv one.
    #
    # Symptom seen on 23/11/2026: 17 orphaned `multiprocessing.spawn` workers
    # (their parent uvicorn had already been killed) kept a handle on
    # `backend/logs/dev-backend.log`. The new backend could then not open
    # that log for appending, so it died silently and `start-all.ps1`
    # reported "Backend did not start within 120s" - with NO error anywhere.
    #
    # The fix has two parts:
    #   1. recognise the system interpreter as ours too, so these workers
    #      are killed on the next stop;
    #   2. recognise a worker whose command line mentions multiprocessing
    #      AND whose executable is one of our interpreters, even when the
    #      project path is absent from the command line.
    $allowedPython = New-Object 'System.Collections.Generic.HashSet[string]'
    foreach ($exe in @($python, $pythonw)) {
        if (Test-Path -LiteralPath $exe) { [void]$allowedPython.Add((Get-Item -LiteralPath $exe).FullName) }
    }
    # The system interpreter the venv is built on (read from pyvenv.cfg).
    $pyvenvCfg = Join-Path $root "backend\.venv\pyvenv.cfg"
    if (Test-Path -LiteralPath $pyvenvCfg) {
        $homeLine = Get-Content -LiteralPath $pyvenvCfg -ErrorAction SilentlyContinue |
            Where-Object { $_ -match '^\s*home\s*=' } | Select-Object -First 1
        if ($homeLine) {
            $homeDir = ($homeLine -split '=', 2)[1].Trim()
            foreach ($name in @('python.exe', 'pythonw.exe')) {
                $candidate = Join-Path $homeDir $name
                if (Test-Path -LiteralPath $candidate) { [void]$allowedPython.Add((Get-Item -LiteralPath $candidate).FullName) }
            }
        }
    }

    foreach ($process in $processes) {
        $command = $process.CommandLine
        $isOurPython = $false
        if ($process.ExecutablePath -and $allowedPython.Contains($process.ExecutablePath)) {
            $isOurPython = $true
        }
        if ($command -match $rootPattern) { $isOurPython = $true }

        $backend = $process.Name -in @("python.exe", "pythonw.exe") -and $isOurPython -and
            $command -match 'uvicorn\s+app\.main|multiprocessing\.(spawn|resource_tracker)|daily_refresh\.py'
        $frontend = $process.Name -eq "node.exe" -and $command -match $rootPattern -and $command -match 'vite'
        $launcher = $process.Name -eq "cmd.exe" -and $command -match $rootPattern -and $command -match 'title Stock-LH'
        if ($backend -or $frontend -or $launcher) { [void]$targets.Add([int]$process.ProcessId) }
    }

    # Include descendants (npm, worker pools), even when their command line
    # contains no project path. Do not kill other projects' Python/Vite jobs.
    do {
        $added = $false
        foreach ($process in $processes) {
            if ($targets.Contains([int]$process.ParentProcessId) -and $targets.Add([int]$process.ProcessId)) {
                $added = $true
            }
        }
    } while ($added)
    foreach ($processId in $targets) {
        try {
            if (Get-Process -Id $processId -ErrorAction SilentlyContinue) {
                Write-Host "  Stopping PID $processId"
                Stop-Process -Id $processId -Force
            }
        } catch [Microsoft.PowerShell.Commands.ProcessCommandException] {
            if (Get-Process -Id $processId -ErrorAction SilentlyContinue) { throw }
        }
    }
}

function Invoke-Wsl {
    # Runs a command inside the distro with a hard timeout.
    #
    # WHY a timeout is needed: when `vmmemWSL` is sitting at its 12GB cap the
    # guest stops accepting new wsl.exe calls at all - every command comes back
    # `WSAETIMEDOUT` after the full default timeout. Observed on 2026-10-28
    # 00:26, where `docker compose stop` failed with exit -1 for exactly this
    # reason. Without a bounded call, `stop-all.ps1` hangs for minutes.
    param(
        [string]$Command,
        [int]$TimeoutSec = 45
    )
    return Invoke-ProjectWsl -Command $Command -Distro $distro -TimeoutSec $TimeoutSec
}

# Dừng các dịch vụ Docker thuộc môi trường phát triển.
function Stop-Docker {
    param([string]$Mode)
    if (-not (Test-Path (Join-Path $root "docker-compose.yml"))) {
        Write-Host "[docker] docker-compose.yml not found in $root" -ForegroundColor Red
        return $false
    }
    # An already stopped distro needs no Docker command. Do not boot WSL just
    # to stop containers, especially when stop-all is run twice.
    $running = ((& wsl.exe --list --running --quiet) -join "`n").Replace([string][char]0, "")
    if ($LASTEXITCODE -eq 0 -and $distro -notin @($running -split '\r?\n' | ForEach-Object { $_.Trim() })) {
        Write-Host "[docker] $distro is already stopped." -ForegroundColor Green
        return $true
    }
    Write-Host "[docker] Stopping containers ($Mode profile)..." -ForegroundColor Yellow

    # If the Docker daemon inside the distro is not running, the containers
    # are already gone - there is nothing to stop. Compose would fail with
    # "Cannot connect to the Docker daemon", which used to be reported as a
    # failure even though the goal was already achieved.
    #
    # This happens after `wsl --shutdown` (the daemon starts with systemd on
    # the next boot) and after a WSL VM restart.
    $daemon = Invoke-Wsl -Command "systemctl is-active docker" -TimeoutSec 20
    if ($daemon.Ok -and ($daemon.Output -join " ").Trim() -ne "active") {
        Write-Host "[docker] Docker daemon is not running; containers are already down." -ForegroundColor Green
        return $true
    }

    # The `docker` CLI on PATH is Docker Desktop's, and Docker Desktop is NOT
    # running on this box - the real engine is the native `dockerd` inside the
    # WSL2 distro (started by systemd on boot). So drive compose through wsl.exe.
    $drive = $root.Substring(0, 1).ToLowerInvariant()
    $wslRoot = "/mnt/$drive" + $root.Substring(2).Replace('\', '/')
    $quotedRoot = "'" + $wslRoot.Replace("'", "'\''") + "'"
    $compose = "cd $quotedRoot && docker compose --profile $Mode stop --timeout 20"

    $res = Invoke-Wsl -Command $compose -TimeoutSec 45
    if ($res.Ok) {
        $res.Output | ForEach-Object { Write-Host "  $_" }
        Write-Host "[docker] Containers stopped (named volumes PRESERVED)." -ForegroundColor Green
        return $true
    }

    if ($res.TimedOut) {
        Write-Host "  wsl timed out (guest unresponsive under memory pressure)." -ForegroundColor Yellow
    } else {
        Write-Host "  wsl docker compose failed." -ForegroundColor Yellow
    }

    # The Windows Docker CLI targets a different engine. The default full
    # stop still shuts WSL down below if this bounded graceful stop fails.
    Write-Host "[docker] Could not stop containers gracefully; full stop will shut down WSL." -ForegroundColor Yellow
    return $false
}

# Tắt máy ảo WSL khi lệnh dừng bao gồm hạ tầng.
function Stop-WslVm {
    # Frees the RAM held by `vmmemWSL`. On this box the VM is capped at 12GB
    # (.wslconfig) but `autoMemoryReclaim=gradual` only hands memory back in
    # small steps, so it can sit at ~12GB while the guest is actually idle.
    # `wsl --terminate` is a hard stop: it kills the distro, the dockerd inside
    # it and every container. Named volumes (MySQL data, MinIO buckets) live on
    # the Windows disk, so they survive.
    Write-Host "[wsl] Terminating $distro (frees vmmemWSL)..." -ForegroundColor Yellow

    # Disable the keepalive task FIRST - it holds an attached wsl.exe session
    # and its trigger fires every minute. Merely stopping it is not enough:
    # the next repetition re-attaches and brings the VM straight back up.
    $taskName = "WSL-Distro-Keepalive"
    $task = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
    if ($task) {
        if ($task.State -ne "Disabled") {
            Write-Host "  Disabling scheduled task '$taskName'..." -ForegroundColor Yellow
            Disable-ScheduledTask -TaskName $taskName | Out-Null
        }
        if ($task.State -eq "Running") {
            Stop-ScheduledTask -TaskName $taskName | Out-Null
        }
        Start-Sleep -Seconds 2
    }

    & wsl.exe --terminate $distro 2>&1 | ForEach-Object { Write-Host "  $_" }

    # `wsl --terminate <distro>` only stops THAT distro - the WSL2 VM itself
    # keeps running, and `vmmemWSL` keeps its working set. On this box the VM
    # is pinned at its 12GB cap because `.wslconfig` sets
    # `vmIdleTimeout=-1` (needed so the dockerd inside the distro survives
    # between refresh passes), so the memory is never handed back on its own.
    #
    # `wsl --shutdown` stops the VM and every distro in it, which is what
    # actually frees `vmmemWSL`. Both distros are already stopped at this
    # point, so this costs nothing extra.
    Write-Host "  shutting down the WSL2 VM (frees vmmemWSL)..." -ForegroundColor Yellow
    & wsl.exe --shutdown 2>&1 | ForEach-Object { Write-Host "  $_" }
    if ($LASTEXITCODE -ne 0) { throw "WSL shutdown failed (exit $LASTEXITCODE)." }

    # The VM does not release its memory instantly - `vmmemWSL` is torn down
    # asynchronously and keeps its working set for a few seconds. Measured on
    # 2026-10-28 00:26: 11353 MB right after terminate, ~1000 MB a minute
    # later. So poll instead of reporting the first reading as "still present".
    for ($i = 0; $i -lt 12; $i++) {
        Start-Sleep -Seconds 5
        $vmmem = Get-Process -Name "vmmemWSL" -ErrorAction SilentlyContinue
        if (-not $vmmem) { break }
        $mb = [int]($vmmem.WorkingSet64/1MB)
        Write-Host ("  vmmemWSL: {0} MB (reclaiming...)" -f $mb) -ForegroundColor DarkGray
        if ($mb -lt 2048) { break }
    }
    $vmmem = Get-Process -Name "vmmemWSL" -ErrorAction SilentlyContinue
    if ($vmmem) {
        $mb = [int]($vmmem.WorkingSet64/1MB)
        if ($mb -lt 2048) {
            Write-Host ("[wsl] vmmemWSL down to {0} MB." -f $mb) -ForegroundColor Green
        } else {
            Write-Host ("[wsl] vmmemWSL still at {0} MB." -f $mb) -ForegroundColor Yellow
        }
    } else {
        Write-Host "[wsl] vmmemWSL released." -ForegroundColor Green
    }
}

try {
    if ($Wsl) {
        Stop-WslVm
    } elseif ($DockerOnly) {
        if (-not (Stop-Docker -Mode "all")) { throw "Docker containers could not be stopped." }
    } elseif ($DevOnly) {
        Stop-Dev
        Write-Host "Dev processes stopped. Docker/WSL kept running." -ForegroundColor Cyan
    } else {
        # Stop local work first, then flush containers, then release WSL RAM.
        # Continue shutting down infrastructure even if a local process fails.
        $devError = $null
        try { Stop-Dev } catch { $devError = $_; Write-Host "[dev] $_" -ForegroundColor Red }
        try { Stop-Docker -Mode "all" | Out-Null } catch {
            Write-Host "[docker] Graceful stop failed: $_. Continuing with WSL shutdown." -ForegroundColor Yellow
        }
        Stop-WslVm
        if ($devError) { throw $devError }
    }
    Write-Host "Done." -ForegroundColor Green
    exit 0
} catch {
    Write-Host "[FAIL] $_" -ForegroundColor Red
    exit 1
}

