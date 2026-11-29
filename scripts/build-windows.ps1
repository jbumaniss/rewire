$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

$python = Join-Path $PWD ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) { throw "Create .venv with Python 3.12 first." }

# Build must not install or alter a system driver.
$env:VGAMEPAD_SKIP_VIGEMBUS_INSTALL = "true"
& $python -m pip install -r requirements.txt -r requirements-build.txt
if ($LASTEXITCODE -ne 0) { throw "Build dependencies failed." }

& $python -m PyInstaller --noconfirm --clean --onedir --windowed --name Rewire `
    --collect-binaries vgamepad --copy-metadata vgamepad `
    --hidden-import pygame._sdl2.controller rewire.pyw
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed." }

Copy-Item LICENSE, README.md -Destination "dist\Rewire"
Copy-Item unhide.bat -Destination "dist\Rewire"

$process = Start-Process -FilePath "dist\Rewire\Rewire.exe" -ArgumentList "--self-test" -Wait -PassThru
if ($process.ExitCode -ne 0) { throw "Packaged import/DLL smoke test failed: $($process.ExitCode)" }

Write-Host "Package ready: dist\Rewire\Rewire.exe"
