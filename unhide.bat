@echo off
setlocal
set "HIDHIDE=%ProgramFiles%\Nefarius Software Solutions\HidHide\x64\HidHideCLI.exe"
if not exist "%HIDHIDE%" (
  echo HidHide is not installed at the standard location.
  pause & exit /b 1
)
"%HIDHIDE%" --cloak-off
if errorlevel 1 (
  echo HidHide recovery failed.
  pause & exit /b 1
)
echo HidHide cloaking disabled.
pause
