@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1

if exist ".venv\Scripts\python.exe" goto deps
echo [MouseIt] Creating virtual environment...
where py >nul 2>nul
if not errorlevel 1 (
  py -3 -m venv .venv
) else (
  python -m venv .venv
)
if not exist ".venv\Scripts\python.exe" (
  echo [MouseIt] Failed to create virtual environment. Please install Python 3.10+ first.
  pause
  exit /b 1
)

:deps
".venv\Scripts\python.exe" -c "import PySide6, PIL" >nul 2>nul
if errorlevel 1 (
  echo [MouseIt] Installing dependencies...
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 (
    echo [MouseIt] Dependency installation failed.
    pause
    exit /b 1
  )
)

start "" ".venv\Scripts\pythonw.exe" -m mouse_it
endlocal
