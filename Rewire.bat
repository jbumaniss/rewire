@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
  echo Run install.bat first to create the Python 3.12 environment.
  pause & exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" rewire.pyw
