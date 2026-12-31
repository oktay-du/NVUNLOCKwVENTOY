@echo off
setlocal
pwsh.exe -NoProfile -File "%~dp0Performance.ps1"
if errorlevel 1 pause
