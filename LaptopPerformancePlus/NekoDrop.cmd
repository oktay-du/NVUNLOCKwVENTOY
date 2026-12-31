@echo off
setlocal
set "ps=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
"%ps%" -NoProfile -File "%~dp0NekoDrop-Fix.ps1" -Action Check
if errorlevel 1 goto end
echo Local PC only. Repair and restore can briefly interrupt Bluetooth.
choice /c FTRQ /m "F Repair and test, T BLE test, R restore, Q quit"
if errorlevel 4 exit /b 0
if errorlevel 3 goto undo
if errorlevel 2 goto test
if not errorlevel 1 exit /b 1
"%ps%" -NoProfile -File "%~dp0NekoDrop-Fix.ps1" -Action Fix
if errorlevel 1 goto end
:test
"%ps%" -NoProfile -File "%~dp0BLE-Test.ps1"
goto end
:undo
"%ps%" -NoProfile -File "%~dp0NekoDrop-Fix.ps1" -Action Restore
:end
pause
