<#
.SYNOPSIS
    mi-saina — Démarrage manuel sous Windows (Ollama + backend + frontend).

.DESCRIPTION
    Lance Ollama s'il n'écoute pas, puis le backend FastAPI (uvicorn) et le
    frontend Next.js. Les ports sont configurables. Ctrl+C arrête les processus
    lancés par ce script.

.PARAMETER BackendPort
    Port du backend FastAPI. Par défaut 8000.

.PARAMETER FrontendPort
    Port du frontend Next.js. Par défaut 3000.

.PARAMETER BackendOnly
    Ne lancer que le backend (utile pour tester l'API).

.PARAMETER Reload
    Rechargement automatique du backend à chaque modification (développement).

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\start.ps1

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\start.ps1 -BackendOnly -BackendPort 8010
#>
[CmdletBinding()]
param(
    [int]$BackendPort = 8000,
    [int]$FrontendPort = 3000,
    [switch]$BackendOnly,
    [switch]$Reload
)

$ErrorActionPreference = "Stop"

$RepoDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$VenvPython = Join-Path $RepoDir ".venv\Scripts\python.exe"
$BackendDir = Join-Path $RepoDir "backend"
$FrontendDir = Join-Path $RepoDir "frontend"
$ChildPids = @()

function Test-PortInUse([int]$port) {
    $conn = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    return [bool]$conn
}

function Stop-Tree([int]$procId) {
    if (-not $procId) { return }
    try {
        & taskkill /PID $procId /T /F *> $null
    } catch {
        try { Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue } catch { }
    }
}

if (-not (Test-Path $VenvPython)) {
    Write-Host "[X] .venv introuvable. Lancez d'abord : powershell -ExecutionPolicy Bypass -File .\install.ps1" -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "Démarrage de mi-saina..." -ForegroundColor Cyan

# ── Ollama ────────────────────────────────────────────────────────────────────
if (-not (Test-PortInUse 11434)) {
    $Ollama = Get-Command ollama -ErrorAction SilentlyContinue
    if ($Ollama) {
        Write-Host "[->] Démarrage d'Ollama..." -ForegroundColor Cyan
        $ollamaProc = Start-Process -FilePath $Ollama.Source -ArgumentList "serve" -WindowStyle Hidden -PassThru
        if ($ollamaProc) { $ChildPids += $ollamaProc.Id }
        Start-Sleep -Seconds 2
    } else {
        Write-Host "[!] Ollama ne répond pas sur le port 11434 (installez-le ou démarrez-le)." -ForegroundColor Yellow
    }
} else {
    Write-Host "[OK] Ollama écoute déjà sur 11434" -ForegroundColor Green
}

# ── Backend ───────────────────────────────────────────────────────────────────
if (Test-PortInUse $BackendPort) {
    Write-Host "[X] Le port $BackendPort est déjà utilisé. Choisissez-en un autre (-BackendPort)." -ForegroundColor Red
    exit 1
}

Write-Host "[->] Backend FastAPI sur le port $BackendPort..." -ForegroundColor Cyan
$backendArgs = @("-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "$BackendPort")
if ($Reload) { $backendArgs += "--reload" }
$backendProc = Start-Process -FilePath $VenvPython -ArgumentList $backendArgs `
    -WorkingDirectory $BackendDir -PassThru -NoNewWindow
$ChildPids += $backendProc.Id

# ── Frontend ──────────────────────────────────────────────────────────────────
if (-not $BackendOnly) {
    if (Test-PortInUse $FrontendPort) {
        Write-Host "[X] Le port $FrontendPort est déjà utilisé. Choisissez-en un autre (-FrontendPort)." -ForegroundColor Red
        Stop-Tree $backendProc.Id
        exit 1
    }

    Write-Host "[->] Frontend Next.js sur le port $FrontendPort..." -ForegroundColor Cyan
    $env:NEXT_PUBLIC_API_URL = "http://127.0.0.1:$BackendPort"
    $env:NEXT_PUBLIC_WS_URL = "ws://127.0.0.1:$BackendPort/chat/ws"
    $frontendProc = Start-Process -FilePath "npm.cmd" `
        -ArgumentList @("run", "dev", "--", "--port", "$FrontendPort") `
        -WorkingDirectory $FrontendDir -PassThru -NoNewWindow
    $ChildPids += $frontendProc.Id
}

# ── Attente du backend ────────────────────────────────────────────────────────
Write-Host "[->] Attente de disponibilité du backend..." -ForegroundColor Cyan
$ready = $false
$deadline = (Get-Date).AddSeconds(45)
while ((Get-Date) -lt $deadline) {
    try {
        $resp = Invoke-RestMethod "http://127.0.0.1:$BackendPort/health" -TimeoutSec 2
        if ($resp.status -eq "ok") { $ready = $true; break }
    } catch { }
    Start-Sleep -Milliseconds 700
}

Write-Host ""
if ($ready) {
    Write-Host "[OK] Backend prêt : http://127.0.0.1:$BackendPort" -ForegroundColor Green
} else {
    Write-Host "[!] Backend pas encore prêt (démarrage lent ou erreur)." -ForegroundColor Yellow
}
if (-not $BackendOnly) {
    Write-Host "     Frontend : http://127.0.0.1:$FrontendPort"
}
Write-Host "     API Docs : http://127.0.0.1:$BackendPort/docs"
Write-Host ""
Write-Host "Ctrl+C pour arrêter." -ForegroundColor DarkGray

# ── Nettoyage ─────────────────────────────────────────────────────────────────
try {
    if ($BackendOnly) {
        Wait-Process -Id $backendProc.Id
    } else {
        Wait-Process -Id $backendProc.Id, $frontendProc.Id
    }
} finally {
    Write-Host ""
    Write-Host "[->] Arrêt des processus..." -ForegroundColor Cyan
    foreach ($procId in $ChildPids) { Stop-Tree $procId }
}
