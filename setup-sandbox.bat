@echo off
setlocal
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\sandbox.ps1"
if errorlevel 1 (
  echo Operation failed. See the message above.
  pause
  exit /b 1
)
pause
