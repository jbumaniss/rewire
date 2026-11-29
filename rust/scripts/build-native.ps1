# Build local executables; never install drivers or change system configuration.
param([switch]$Desktop, [string]$SdkDll)
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    if (-not (Test-Path Cargo.lock)) {
        cargo generate-lockfile
        if ($LASTEXITCODE -ne 0) { throw 'Cargo dependency resolution failed' }
    }
    cargo build --release --locked -p rewire-probe -p rewire-runtime
    if ($LASTEXITCODE -ne 0) { throw 'Native build failed' }
    if ($SdkDll) { & "$PSScriptRoot\build-bridge.ps1" -SdkDll $SdkDll -Profile release }
    else { Write-Warning 'Native mapper built without SDK bridge. Supply -SdkDll to build the bridge.' }
    Write-Host 'Native mapper: target\release\rewire-runtime.exe'
    if ($Desktop) {
        Push-Location desktop
        try {
            if (Test-Path package-lock.json) { npm ci } else { npm install }
            if ($LASTEXITCODE -ne 0) { throw 'Frontend dependency installation failed' }
            npm run native:build
            if ($LASTEXITCODE -ne 0) { throw 'Desktop build failed' }
            $desktopOutput = 'src-tauri\target\release'
            Copy-Item '..\target\release\rewire-runtime.exe' $desktopOutput -Force
            if (Test-Path '..\target\release\vgt-hidmaestro.exe') {
                Copy-Item '..\target\release\vgt-hidmaestro.exe' $desktopOutput -Force
            }
            Write-Host 'Desktop: src-tauri\target\release\rewire-desktop.exe'
        } finally { Pop-Location }
    }
} finally { Pop-Location }
