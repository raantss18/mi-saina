<#
.SYNOPSIS
    mi-saina — Installation automatique sous Windows.

.DESCRIPTION
    Vérifie Python / Node.js / Ollama, crée le venv Python (.venv), installe les
    dépendances Python et Node.js, prépare .env et (optionnellement) télécharge le
    modèle Ollama par défaut.

    Compatible Windows PowerShell 5.1 et PowerShell 7.

.PARAMETER SkipModel
    Ne pas télécharger le modèle Ollama (utile si Ollama est absent ou hors-ligne).

.PARAMETER Model
    Modèle Ollama à récupérer. Par défaut qwen3.5:4b.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\install.ps1

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\install.ps1 -SkipModel
#>
[CmdletBinding()]
param(
    [switch]$SkipModel,
    [string]$Model = "qwen3.5:4b"
)

$ErrorActionPreference = "Stop"

$RepoDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$VenvDir = Join-Path $RepoDir ".venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
$BackendDir = Join-Path $RepoDir "backend"
$FrontendDir = Join-Path $RepoDir "frontend"
$EnvFile = Join-Path $RepoDir ".env"
$EnvExample = Join-Path $RepoDir ".env.example"

function Write-Ok($msg)   { Write-Host "[OK]   $msg" -ForegroundColor Green }
function Write-Info($msg) { Write-Host "[->]   $msg" -ForegroundColor Cyan }
function Write-Warn($msg) { Write-Host "[!]    $msg" -ForegroundColor Yellow }
function Write-Err($msg)  { Write-Host "[X]    $msg" -ForegroundColor Red; exit 1 }

Write-Host ""
Write-Host "============================================" -ForegroundColor Cyan
Write-Host "        mi-saina - Installation (Windows)" -ForegroundColor Cyan
Write-Host "============================================" -ForegroundColor Cyan
Write-Host ""

if (-not (Test-Path $BackendDir)) { Write-Err "Dossier backend introuvable : $BackendDir" }

# ── 1. Python ─────────────────────────────────────────────────────────────────
Write-Info "Recherche de Python..."
$Python = $null
foreach ($candidate in @("py -3.12", "py -3", "python")) {
    $parts = $candidate.Split(" ")
    $exe = Get-Command $parts[0] -ErrorAction SilentlyContinue
    if ($exe) {
        $testArgs = @()
        if ($parts.Length -gt 1) { $testArgs = $parts[1..($parts.Length - 1)] }
        try {
            & $exe.Source @testArgs --version *> $null
            if ($LASTEXITCODE -eq 0) { $Python = $candidate; break }
        } catch { }
    }
}
if (-not $Python) {
    Write-Err "Python introuvable. Installez Python 3.11+ : winget install Python.Python.3.12"
}
$PyParts = $Python.Split(" ")
$PyExe = (Get-Command $PyParts[0]).Source
$PyPre = @()
if ($PyParts.Length -gt 1) { $PyPre = $PyParts[1..($PyParts.Length - 1)] }
$pyVersion = (& $PyExe @PyPre --version 2>&1) -join " "
Write-Ok "Python : $pyVersion"

# ── 2. Node.js / npm ──────────────────────────────────────────────────────────
if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
    Write-Err "Node.js introuvable. Installez Node.js LTS : winget install OpenJS.NodeJS.LTS"
}
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    Write-Err "npm introuvable (il accompagne Node.js). Réinstallez Node.js LTS."
}
Write-Ok "Node.js $((node --version 2>&1) -join ' ')"
Write-Ok "npm $((npm --version 2>&1) -join ' ')"

# ── 3. Git (optionnel) ────────────────────────────────────────────────────────
if (Get-Command git -ErrorAction SilentlyContinue) {
    Write-Ok "Git $((git --version 2>&1) -join ' ')"
} else {
    Write-Warn "Git absent (optionnel) : winget install Git.Git"
}

# ── 4. Ollama ─────────────────────────────────────────────────────────────────
$Ollama = Get-Command ollama -ErrorAction SilentlyContinue
if ($Ollama) {
    Write-Ok "Ollama présent"
    if (-not (Get-Process ollama -ErrorAction SilentlyContinue)) {
        Write-Info "Démarrage du serveur Ollama..."
        try {
            Start-Process -FilePath $Ollama.Source -ArgumentList "serve" -WindowStyle Hidden
            Start-Sleep -Seconds 3
        } catch {
            Write-Warn "Impossible de démarrer Ollama automatiquement : $($_.Exception.Message)"
        }
    }
} else {
    Write-Warn "Ollama absent. Installez-le : winget install Ollama.Ollama"
    if (-not $SkipModel) {
        Write-Warn "Téléchargement du modèle ignoré (Ollama absent). Utilisez -SkipModel pour masquer ce message."
        $SkipModel = $true
    }
}

# ── 5. Environnement Python (.venv) ───────────────────────────────────────────
Write-Host ""
Write-Info "Création de l'environnement Python (.venv)..."
if (-not (Test-Path $VenvPython)) {
    & $PyExe @PyPre -m venv $VenvDir
    if ($LASTEXITCODE -ne 0) { Write-Err "Échec de la création du venv." }
    Write-Ok ".venv créé"
} else {
    Write-Ok ".venv déjà présent"
}

Write-Info "Mise à jour de pip..."
& $VenvPython -m pip install --upgrade pip --quiet
if ($LASTEXITCODE -ne 0) { Write-Err "Échec de la mise à jour de pip." }

Write-Info "Installation des dépendances Python..."
& $VenvPython -m pip install -r (Join-Path $BackendDir "requirements.txt")
if ($LASTEXITCODE -ne 0) { Write-Err "Échec de l'installation des dépendances Python." }
Write-Ok "Dépendances Python installées"

# ── 6. Dépendances Node.js ────────────────────────────────────────────────────
Write-Host ""
Write-Info "Installation des dépendances frontend..."
$LockFile = Join-Path $FrontendDir "package-lock.json"
Push-Location $FrontendDir
try {
    if (Test-Path $LockFile) {
        & npm ci --silent
        if ($LASTEXITCODE -ne 0) {
            Write-Warn "npm ci a échoué, tentative avec npm install..."
            & npm install --silent
        }
    } else {
        & npm install --silent
    }
    if ($LASTEXITCODE -ne 0) { Write-Err "Échec de npm install." }
} finally {
    Pop-Location
}
Write-Ok "node_modules installé"

# ── 7. Fichier .env ───────────────────────────────────────────────────────────
Write-Host ""
if (-not (Test-Path $EnvFile)) {
    if (Test-Path $EnvExample) {
        Copy-Item $EnvExample $EnvFile
        Write-Ok ".env créé depuis .env.example"
    } else {
        Write-Warn ".env et .env.example absents — configurez vos modèles manuellement."
    }
} else {
    Write-Ok ".env déjà présent (conservé)"
}

# ── 8. Modèle Ollama ──────────────────────────────────────────────────────────
if (-not $SkipModel) {
    Write-Host ""
    Write-Info "Vérification du modèle $Model..."
    $installed = @()
    try { $installed = (& ollama list 2>$null) -split "`r?`n" } catch { }
    $hasModel = $false
    foreach ($line in $installed) {
        if ($line -match ([regex]::Escape($Model) + "(\s|:|$)")) { $hasModel = $true; break }
    }
    if ($hasModel) {
        Write-Ok "Modèle déjà présent : $Model"
    } else {
        Write-Info "Téléchargement de $Model (peut prendre plusieurs minutes)..."
        & ollama pull $Model
        if ($LASTEXITCODE -eq 0) { Write-Ok "$Model téléchargé" }
        else { Write-Warn "Échec du téléchargement de $Model." }
    }
}

# ── 9. Résumé ─────────────────────────────────────────────────────────────────
Write-Host ""
Write-Host "============================================" -ForegroundColor Green
Write-Host "        Installation terminée" -ForegroundColor Green
Write-Host "============================================" -ForegroundColor Green
Write-Host ""
Write-Host "  Démarrage :  powershell -ExecutionPolicy Bypass -File .\start.ps1"
Write-Host "  Backend   :  http://127.0.0.1:8000"
Write-Host "  Frontend  :  http://127.0.0.1:3000"
Write-Host "  API Docs  :  http://127.0.0.1:8000/docs"
Write-Host ""
