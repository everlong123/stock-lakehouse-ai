# Mã hóa lệnh trước khi chuyển qua Windows và WSL, rồi thử lại khi phiên WSL hết thời gian chờ.
function Invoke-ProjectWsl {
    param(
        [string]$Command,
        [string]$Distro = "Ubuntu-24.04",
        [int]$TimeoutSec = 45,
        [int]$Retries = 2
    )

    # Run WSL as a direct child. A separate PowerShell job can time out
    # connecting to WSL even while direct calls to the same distro work.
    #
    # WHY THE COMMAND IS BASE64-ENCODED INSTEAD OF PIPED ON STDIN
    # -------------------------------------------------------------
    # The first version piped the command into `bash -s` on stdin. That
    # breaks on Windows PowerShell 5.1 (.NET Framework, which is what the
    # .bat wrappers launch): its stdin writer emits a UTF-8 BOM, and bash
    # reads the BOM as part of the first command name:
    #     bash: line 1: ﻿cd: command not found
    # A BOM at the start of a shell script is not whitespace to bash - it is
    # part of the command name.
    #
    # The symptom was confusing: `start-all.ps1` printed "[FAIL] Cannot stop
    # old application containers" even though the containers were fine, while
    # the very same compose command run by hand worked. Note that PowerShell
    # 7 (.NET Core) does NOT have the problem, so the launcher only failed
    # when started through the .bat wrapper - which is exactly how a user
    # starts it.
    #
    # Base64 sidesteps the whole issue: the payload is pure ASCII with no
    # quotes, spaces or newlines, so it survives every argument-passing
    # layer unchanged, and `base64 -d` reconstructs the exact bytes inside
    # the distro. There is no encoding step left to get wrong.
    $encoded = [Convert]::ToBase64String(
        (New-Object System.Text.UTF8Encoding($false)).GetBytes(
            $Command.Replace("`r`n", "`n") + "`n"
        )
    )

    # ---------------------------------------------------------------
    # WHY A RETRY LOOP
    # ---------------------------------------------------------------
    # The WSL service occasionally refuses a new `wsl.exe` session for a
    # few seconds after a previous one was torn down (this happens when
    # the guest is under memory pressure, or right after `wsl --shutdown`).
    # The symptom is a WSAETIMEDOUT on a command that works perfectly
    # when run by hand a second later.
    #
    # The launcher calls this helper several times in a row (compose stop,
    # compose up, hostname -I, ...), so one flaky call used to abort the
    # whole startup with a misleading error.
    #
    # The retry only fires when the call TIMED OUT or the service reported
    # a connection error - a command that ran and returned a non-zero exit
    # code is a REAL failure and is never retried (otherwise a genuine
    # `docker compose` error would be retried and hide its message).
    # ---------------------------------------------------------------
    $attempt = 0
    $lastResult = $null

    while ($attempt -le $Retries) {
        $attempt++
        $lastResult = Invoke-ProjectWslOnce -Encoded $encoded -Distro $Distro -TimeoutSec $TimeoutSec

        if (-not $lastResult.TimedOut) {
            return $lastResult
        }

        if ($attempt -gt $Retries) { break }

        # A timed-out session may leave a stale wsl.exe behind. Clear it
        # before retrying, otherwise the retry queues behind the corpse.
        Write-Host ("  [wsl] attempt {0} timed out, retrying in 3s..." -f $attempt) -ForegroundColor Yellow
        Get-Process wsl -ErrorAction SilentlyContinue |
            Where-Object { $_.StartTime -gt (Get-Date).AddMinutes(-2) } |
            ForEach-Object {
                try { & taskkill.exe /PID $_.Id /T /F 2>&1 | Out-Null } catch { }
            }
        Start-Sleep -Seconds 3
    }

    return $lastResult
}

# Khởi chạy một tiến trình WSL và thu đầu ra để script gọi biết lệnh hoàn tất hay hết thời gian chờ.
function Invoke-ProjectWslOnce {
    param(
        [string]$Encoded,
        [string]$Distro,
        [int]$TimeoutSec
    )

    $info = New-Object System.Diagnostics.ProcessStartInfo
    $info.FileName = Join-Path $env:SystemRoot "System32\wsl.exe"
    $info.Arguments = "-d $Distro -u root -- bash -c `"echo $Encoded | base64 -d | bash`""
    $info.UseShellExecute = $false
    $info.CreateNoWindow = $true
    $info.RedirectStandardOutput = $true
    $info.RedirectStandardError = $true
    $info.StandardOutputEncoding = New-Object System.Text.UTF8Encoding($false)
    $info.StandardErrorEncoding = New-Object System.Text.UTF8Encoding($false)

    $process = New-Object System.Diagnostics.Process
    $process.StartInfo = $info
    try {
        [void]$process.Start()
        # Drain both pipes while the command runs, including verbose compose output.
        $stdout = $process.StandardOutput.ReadToEndAsync()
        $stderr = $process.StandardError.ReadToEndAsync()
        if (-not $process.WaitForExit($TimeoutSec * 1000)) {
            # TIMEOUT: kill the WHOLE process tree.
            #
            # WHY Kill() ON THE PROCESS ALONE IS NOT ENOUGH
            # ------------------------------------------------
            # `wsl.exe` is only a thin client: it talks to the WSL service and
            # the real work happens in `wslhost.exe` inside the VM. Killing
            # `wsl.exe` leaves the client half-dead, and the NEXT call to
            # `wsl.exe` queues behind the stale session until the service
            # gives up - which surfaces as a WSAETIMEDOUT on a later,
            # unrelated command.
            #
            # Symptom seen on 23/11/2026: `start-all.ps1` printed
            # "[FAIL] compose up returned exit -1" and later
            # "[FAIL] Cannot determine the current WSL IP address" while the
            # very same compose command run by hand worked fine. The launcher
            # calls wsl.exe several times in a row; one of those calls hung,
            # was killed, and poisoned the next one.
            #
            # `taskkill /T` kills the process AND its children.
            try {
                & taskkill.exe /PID $process.Id /T /F 2>&1 | Out-Null
            } catch { }
            try { $process.Kill() } catch { }
            [void]$process.WaitForExit(5000)
            return [pscustomobject]@{ Output = @(); ExitCode = -1; Ok = $false; TimedOut = $true }
        }

        # Wait for the async reads to settle. Without this, a large stdout
        # (verbose compose output) can still be in flight when the function
        # returns, and the next GetResult() call blocks.
        [void]$stdout.Wait(5000)
        [void]$stderr.Wait(5000)

        $output = ($stdout.GetAwaiter().GetResult() + "`n" + $stderr.GetAwaiter().GetResult()).Replace([string][char]0, "")
        return [pscustomobject]@{
            Output = @($output -split '\r?\n' | Where-Object { $_.Length -gt 0 })
            ExitCode = $process.ExitCode
            Ok = ($process.ExitCode -eq 0)
            TimedOut = $false
        }
    } finally {
        $process.Dispose()
    }
}
