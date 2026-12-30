param(
    [switch]$NoBrowser
)

$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot
$backendDir = Join-Path $projectRoot "backend"
$frontendDir = Join-Path $projectRoot "frontend"

function Test-HttpEndpoint {
    param([string]$Url)

    try {
        Invoke-WebRequest -Uri $Url -TimeoutSec 2 -UseBasicParsing | Out-Null
        return $true
    } catch {
        return $false
    }
}

$logDir = Join-Path $projectRoot "logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$backendLog = Join-Path $logDir "backend.log"
$frontendLog = Join-Path $logDir "frontend.log"

if (-not (Test-HttpEndpoint "http://127.0.0.1:8000/health")) {
    $backendCommand = "Set-Location '$backendDir'; & '.\venv\Scripts\python.exe' -m uvicorn app.main:app --host 127.0.0.1 --port 8000 *>> '$backendLog'"
    Start-Process -FilePath "powershell.exe" -ArgumentList "-NoExit", "-Command", $backendCommand -WorkingDirectory $backendDir
}

if (-not (Test-HttpEndpoint "http://127.0.0.1:5173/")) {
    $frontendCommand = "Set-Location '$frontendDir'; npm run dev -- --host 127.0.0.1 *>> '$frontendLog'"
    Start-Process -FilePath "powershell.exe" -ArgumentList "-NoExit", "-Command", $frontendCommand -WorkingDirectory $frontendDir
}

$deadline = (Get-Date).AddSeconds(60)
do {
    Start-Sleep -Milliseconds 500
    $backendReady = Test-HttpEndpoint "http://127.0.0.1:8000/health"
    $frontendReady = Test-HttpEndpoint "http://127.0.0.1:5173/"
} while (-not ($backendReady -and $frontendReady) -and (Get-Date) -lt $deadline)

if (-not $NoBrowser) {
    if ($frontendReady) {
        Start-Process "http://127.0.0.1:5173/"
    }
}

if (-not $backendReady) {
    Write-Warning "Backend did not become ready at http://127.0.0.1:8000 (see $backendLog)"
}
if (-not $frontendReady) {
    Write-Warning "Frontend did not become ready at http://127.0.0.1:5173 (see $frontendLog)"
}
