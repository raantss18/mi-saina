<#
.SYNOPSIS
    Importe les modèles GGUF de LM Studio vers Ollama (Windows).

.DESCRIPTION
    Détecte les GGUF déjà téléchargés par LM Studio et les enregistre dans Ollama
    sans les re-télécharger. Les modèles déjà présents dans Ollama sont ignorés.

.PARAMETER Base
    Dossier des modèles LM Studio.
    Par défaut : %USERPROFILE%\.lmstudio\models (ou $env:LMSTUDIO_DIR).

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\import_lmstudio.ps1

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\import_lmstudio.ps1 -Base "D:\LMStudio\models"
#>
[CmdletBinding()]
param(
    [string]$Base = $(if ($env:LMSTUDIO_DIR) { $env:LMSTUDIO_DIR } else { Join-Path $env:USERPROFILE ".lmstudio\models" })
)

$ErrorActionPreference = "Stop"

if (-not (Get-Command ollama -ErrorAction SilentlyContinue)) {
    Write-Host "[X] Ollama introuvable. Installez-le : winget install Ollama.Ollama" -ForegroundColor Red
    exit 1
}

if (-not (Test-Path $Base)) {
    Write-Host "[!] Dossier LM Studio introuvable : $Base" -ForegroundColor Yellow
    Write-Host "    Utilisez -Base pour indiquer le bon chemin." -ForegroundColor Yellow
    exit 1
}

# Modèles à importer : nom Ollama → chemin relatif dans le dossier LM Studio.
$Models = [ordered]@{
    "deepseek-r1:8b"        = "lmstudio-community\DeepSeek-R1-0528-Qwen3-8B-GGUF\DeepSeek-R1-0528-Qwen3-8B-Q3_K_L.gguf"
    "gemma3:12b"            = "lmstudio-community\gemma-3-12b-it-GGUF\gemma-3-12b-it-Q4_K_M.gguf"
    "phi4-reasoning:latest" = "lmstudio-community\Phi-4-reasoning-plus-GGUF\Phi-4-reasoning-plus-Q4_K_M.gguf"
    "gpt-oss:20b"           = "lmstudio-community\gpt-oss-20b-GGUF\gpt-oss-20b-MXFP4.gguf"
    "magistral:small"       = "lmstudio-community\Magistral-Small-2506-GGUF\Magistral-Small-2506-Q4_K_M.gguf"
    "gemma4:26b"            = "lmstudio-community\gemma-4-26B-A4B-it-GGUF\gemma-4-26B-A4B-it-Q4_K_M.gguf"
    "qwen3.6:35b"           = "lmstudio-community\Qwen3.6-35B-A3B-GGUF\Qwen3.6-35B-A3B-Q4_K_M.gguf"
    # Ajoutez ici vos propres modèles :
    # "nom:tag"             = "editeur\Dossier\fichier.gguf"
}

# Liste des modèles déjà présents dans Ollama.
$existing = @()
try {
    $existing = (& ollama list 2>$null) -split "`r?`n" | Select-Object -Skip 1 | ForEach-Object {
        ($_ -split "\s+")[0]
    } | Where-Object { $_ }
} catch { }

$tempModelFile = Join-Path $env:TEMP "mi-saina-Modelfile.txt"

Write-Host ""
Write-Host "=== Import LM Studio -> Ollama ===" -ForegroundColor Cyan
Write-Host "Source : $Base"
Write-Host ""

foreach ($name in $Models.Keys) {
    $path = Join-Path $Base $Models[$name]

    if ($existing -contains $name) {
        Write-Host "[skip] $name déjà importé" -ForegroundColor DarkGray
        continue
    }
    if (-not (Test-Path $path)) {
        Write-Host "[--]   $name : fichier introuvable" -ForegroundColor Yellow
        continue
    }

    $sizeGb = [math]::Round((Get-Item $path).Length / 1GB, 2)
    Write-Host "[->]   Importation de $name ($sizeGb Go)..." -ForegroundColor Cyan

    try {
        "FROM `"$($path -replace '\\', '/')`"" | Set-Content -Path $tempModelFile -Encoding ASCII
        & ollama create $name -f $tempModelFile
        if ($LASTEXITCODE -eq 0) {
            Write-Host "[OK]   $name importé" -ForegroundColor Green
        } else {
            Write-Host "[!]    Échec de l'import de $name" -ForegroundColor Yellow
        }
    } finally {
        Remove-Item $tempModelFile -Force -ErrorAction SilentlyContinue
    }
}

Write-Host ""
Write-Host "=== Modèles Ollama disponibles ===" -ForegroundColor Cyan
ollama list
Write-Host ""
Write-Host "Import terminé." -ForegroundColor Green
