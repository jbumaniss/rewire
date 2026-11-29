# Build local executables; never install drivers or change system configuration.
param([switch]$Desktop)
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    if (-not (Test-Path Cargo.lock)) {
        cargo generate-lockfile
        if ($LASTEXITCODE -ne 0) { throw 'Cargo dependency resolution failed' }
    }
    cargo build --release --locked -p rewire-probe -p rewire-runtime
    if ($LASTEXITCODE -ne 0) { throw 'Native build failed' }
    Write-Host 'Native mapper: target\release\rewire-runtime.exe'
    if ($Desktop) {
        Push-Location desktop
        try {
            if (Test-Path package-lock.json) { npm ci } else { npm install }
            if ($LASTEXITCODE -ne 0) { throw 'Frontend dependency installation failed' }
            npm run native:build
            if ($LASTEXITCODE -ne 0) { throw 'Desktop build failed' }
            Write-Host 'Desktop: src-tauri\target\release\rewire-desktop.exe'
        } finally { Pop-Location }
    }
} finally { Pop-Location }
