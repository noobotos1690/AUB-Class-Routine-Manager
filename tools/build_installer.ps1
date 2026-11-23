# Builds the Windows installer: PyInstaller freeze -> Inno Setup compile.
# Usage:  powershell -ExecutionPolicy Bypass -File tools\build_installer.ps1
#         powershell -ExecutionPolicy Bypass -File tools\build_installer.ps1 -SkipAppBuild

param(
    [switch]$SkipAppBuild
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "Virtual environment not found. Run setup.bat first."
}

$pyinstaller = Join-Path $root ".venv\Scripts\pyinstaller.exe"
if (-not (Test-Path $pyinstaller)) {
    Write-Host "Installing PyInstaller..."
    & $python -m pip install pyinstaller
}

if (-not $SkipAppBuild) {
    Write-Host "Building the frozen application..."
    Remove-Item "$root\dist" -Recurse -Force -ErrorAction SilentlyContinue
    Remove-Item "$root\build\pyinstaller" -Recurse -Force -ErrorAction SilentlyContinue
    & $pyinstaller --noconfirm --clean --windowed `
        --name "AUB Class Routine Manager" `
        --icon "assets\icon.ico" `
        --add-data "assets;assets" `
        --distpath "dist" `
        --workpath "build\pyinstaller" `
        main.py
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed." }
}

$isccCandidates = @(
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
    "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    "C:\Program Files\Inno Setup 6\ISCC.exe"
)
$iscc = $isccCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) {
    $command = Get-Command "ISCC.exe" -ErrorAction SilentlyContinue
    if ($command) { $iscc = $command.Source }
}
if (-not $iscc) {
    throw "Inno Setup 6 not found. Install it with: winget install JRSoftware.InnoSetup --scope user"
}

Write-Host "Compiling the installer..."
& $iscc "installer\installer.iss"
if ($LASTEXITCODE -ne 0) { throw "Inno Setup compilation failed." }

$output = Join-Path $root "installer_output\AUB_Class_Routine_Manager_Setup.exe"
$size = [math]::Round((Get-Item $output).Length / 1MB, 1)
Write-Host ""
Write-Host "Installer ready: $output ($size MB)"
