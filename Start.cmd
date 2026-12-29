@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
set PYTHONDONTWRITEBYTECODE=1
set HF_HUB_OFFLINE=1
set HF_HUB_DISABLE_TELEMETRY=1
if not exist "%~dp0.venv\Scripts\python.exe" (
  echo Please follow the setup steps in README.md first.
  if /i not "%~1"=="--self-test" pause
  exit /b 1
)
"%~dp0.venv\Scripts\python.exe" "%~dp0start.py" %*
if errorlevel 1 (
  echo The demo stopped. Check the message above.
  if /i not "%~1"=="--self-test" pause
  exit /b 1
)
endlocal
