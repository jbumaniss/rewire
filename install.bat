@echo off
setlocal
cd /d "%~dp0"
py -3.12 --version >nul 2>nul
if errorlevel 1 (
  winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
  if errorlevel 1 goto failed
  echo Close this terminal and run install.bat again to use the new Python.
  pause & exit /b 0
)

echo Checking ViGEmBus...
winget list -e --id ViGEm.ViGEmBus --accept-source-agreements >nul 2>nul
if errorlevel 1 (
  winget install -e --id ViGEm.ViGEmBus --accept-package-agreements --accept-source-agreements
  if errorlevel 1 goto failed
)

py -3.12 -m venv .venv
if errorlevel 1 goto failed
set VGAMEPAD_SKIP_VIGEMBUS_INSTALL=true
".venv\Scripts\python.exe" -m pip install -r requirements-core.txt -r requirements-detection.txt
if errorlevel 1 goto failed

choice /c YN /m "Install optional physical controller support (PlayStation only)"
if errorlevel 2 goto shortcut
".venv\Scripts\python.exe" -m pip install -r requirements-physical.txt
if errorlevel 1 goto failed
echo Enable physical_controller in config.json to use this feature.
echo HidHide is optional and can be installed separately if required.

:shortcut
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Rewire.lnk'); $s.TargetPath=Join-Path (Get-Location) 'Rewire.bat'; $s.WorkingDirectory=(Get-Location).Path; $s.WindowStyle=7; $s.Save()"
if errorlevel 1 goto failed
echo Rewire setup completed.
pause & exit /b 0

:failed
echo Setup failed. Check the error above; existing settings have not been removed.
pause & exit /b 1
