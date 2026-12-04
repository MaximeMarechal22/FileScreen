# ─────────────────────────────────────────────────────────────────────────────
#  Build FileScreen : exécutable (cx_Freeze) + installeur (Inno Setup 6+)
#
#    powershell -ExecutionPolicy Bypass -File build.ps1
#
#  Résultat : dist\FileScreen_Setup.exe  (à joindre à la release GitHub vX.Y.Z)
#  La version est lue dans APP_VERSION (config.py).
# ─────────────────────────────────────────────────────────────────────────────
param([switch]$SkipInstaller)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

$version = (Select-String -Path config.py -Pattern '^APP_VERSION = "([^"]+)"').Matches[0].Groups[1].Value
Write-Host "== FileScreen $version ==" -ForegroundColor Cyan

# 1) Environnement de build isolé
$py = Join-Path $PSScriptRoot '.venv-build\Scripts\python.exe'
if (-not (Test-Path $py)) {
    Write-Host 'Création de .venv-build...'
    python -m venv .venv-build
    if ($LASTEXITCODE -ne 0) { throw 'Création du venv impossible' }
}
& $py -m pip install --quiet --upgrade pip
& $py -m pip install --quiet -r requirements.txt cx_Freeze
if ($LASTEXITCODE -ne 0) { throw 'Installation des dépendances impossible' }

# Bot + salon pré-configurés (_brand_defaults.py, hors dépôt). Source : variables
# FILESCREEN_TOKEN / FILESCREEN_CHANNEL, sinon ~/filescreen_config.json. Le token
# n'est jamais affiché ni versionné, seulement inclus dans l'exécutable construit.
& $py make_brand_defaults.py
if ($LASTEXITCODE -ne 0) { throw 'Génération de _brand_defaults.py impossible' }

# ffmpeg embarqué : static_ffmpeg le télécharge dans son dossier, qui est ensuite
# inclus dans l'exécutable (son des vidéos dispo dès le 1er lancement, hors ligne)
& $py -c "from static_ffmpeg import run; print(run.get_or_fetch_platform_executables_else_raise()[0])"
if ($LASTEXITCODE -ne 0) { throw 'Téléchargement de ffmpeg impossible' }

# 2) Exécutable (dossier dist\FileScreen : FileScreen.exe + lib\ + DLL)
if (Test-Path dist\FileScreen) { Remove-Item -Recurse -Force dist\FileScreen }
& $py setup_freeze.py build_exe | Out-Null
if ($LASTEXITCODE -ne 0 -or -not (Test-Path dist\FileScreen\FileScreen.exe)) { throw 'cx_Freeze a échoué' }

if ($SkipInstaller) { Write-Host 'Installeur ignoré (-SkipInstaller).'; exit 0 }

# 3) Installeur
$iscc = @(
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { throw 'Inno Setup 6 introuvable : winget install JRSoftware.InnoSetup' }

& $iscc /Q "/DAppVersion=$version" installer\FileScreen.iss
if ($LASTEXITCODE -ne 0) { throw 'Inno Setup a échoué' }

Write-Host "OK : dist\FileScreen_Setup.exe (v$version)" -ForegroundColor Green
