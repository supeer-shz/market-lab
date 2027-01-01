@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv
  if errorlevel 1 goto fail
)
set "PY=.venv\Scripts\python.exe"
set "PIP_DISABLE_PIP_VERSION_CHECK=1"
if exist ".wheels" (
  "%PY%" -m pip install -q --no-index --find-links=.wheels -r requirements.txt
) else (
  "%PY%" -m pip install -q -r requirements.txt
)
if errorlevel 1 goto fail
"%PY%" launch.py
if errorlevel 1 goto fail
exit /b 0
:fail
echo Start failed. Check Python 3.11 x64, dependencies and port 8000.
pause
exit /b 1
