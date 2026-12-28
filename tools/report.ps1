# Runs even when the daemon or the application will not start.
$ErrorActionPreference = 'SilentlyContinue'
$file = Join-Path (Get-Location) ("study-report-" + [guid]::NewGuid().ToString("N") + ".txt")
$lines = @("Study Lab", "Windows")
$version = Get-Content core/VERSION -First 1
if ($version -match '^[0-9]+\.[0-9]+\.[0-9]+$') { $lines += $version }
$docker = docker --version 2>$null
if ($docker -match '^Docker version ([0-9]+\.[0-9]+\.[0-9]+)') { $lines += "Docker " + $Matches[1] }
else { $lines += "Docker unavailable" }
$states = docker compose ps -a --format '{{.State}}' 2>$null
if (!$states) { $lines += "Container unknown" }
foreach ($state in $states) {
    if ($state -cmatch '^(running|created|paused|restarting|removing|exited|dead)$') { $lines += "Container " + $state }
}
foreach ($line in (docker compose logs --no-color --no-log-prefix --tail 40 study 2>$null)) {
    if ($line -cmatch '^(TypeError|ValueError|KeyError|RuntimeError|OSError|PermissionError|FileNotFoundError|ImportError|ModuleNotFoundError|SyntaxError):') {
        $lines += $Matches[1]
    } elseif ($line -cmatch 'File ".*/(server|catalog|start|update|reports|machines|backup|provider)\.py", line ([0-9]+)') {
        $lines += $Matches[1] + ".py:" + $Matches[2]
    } elseif ($line -match 'Traceback') { $lines += "Traceback" }
    elseif ($line -match 'ERROR') { $lines += "Error" }
    elseif ($line -match 'WARNING') { $lines += "Warning" }
    else { $lines += "Log entry" }
}
Set-Content -Path $file -Value $lines -Encoding utf8 -ErrorAction Stop
Write-Output $file
