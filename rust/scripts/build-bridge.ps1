# Use a manually obtained official release DLL. No downloading or installing drivers.
param(
    [Parameter(Mandatory=$true)][string]$SdkDll,
    [ValidateSet('debug','release')][string]$Profile = 'release'
)
$ErrorActionPreference = 'Stop'
$sdk = (Resolve-Path $SdkDll).Path
$version = [System.Diagnostics.FileVersionInfo]::GetVersionInfo($sdk).ProductVersion
if ($version -notmatch '^2\.4\.1(?:[.+-]|$)') {
    throw "Expected official HIDMaestro SDK 2.4.1, found $version"
}
$root = Split-Path -Parent $PSScriptRoot
$target = Join-Path $root "target\$Profile"
New-Item -ItemType Directory -Force $target | Out-Null
dotnet publish "$root\bridge\Vgt.HidMaestro\Vgt.HidMaestro.csproj" -c Release -o $target "-p:HidMaestroSdk=$sdk"
if ($LASTEXITCODE -ne 0) { throw 'HIDMaestro bridge build failed' }
Write-Host "Built $target\vgt-hidmaestro.exe. Build does not install the driver."
