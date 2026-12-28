@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
set "VENV_PY=.venv\Scripts\python.exe"

if exist "%VENV_PY%" (
  "%VENV_PY%" -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)" >nul 2>nul
  if errorlevel 1 (
    echo [MouseIt] Existing .venv uses an unsupported Python version. Rebuilding...
    rmdir /s /q ".venv"
  )
)

if exist "%VENV_PY%" goto deps

echo [MouseIt] Locating Python 3.10+...
set "PY_CMD="
call :find_python
if not defined PY_CMD (
  echo [MouseIt] No Python 3.10+ found. Please install Python 3.10+ first,
  echo [MouseIt] or set MOUSEIT_PYTHON to the full path of python.exe.
  pause
  exit /b 1
)
echo [MouseIt] Creating virtual environment with Python: %PY_CMD%
"%PY_CMD%" -m venv .venv
if not exist "%VENV_PY%" (
  echo [MouseIt] Failed to create virtual environment. Please install Python 3.10+ first.
  pause
  exit /b 1
)

:deps
"%VENV_PY%" -c "from PySide6 import QtCore, QtGui, QtWidgets; import PIL" >nul 2>nul
if errorlevel 1 (
  echo [MouseIt] Installing dependencies...
  "%VENV_PY%" -m pip install -r requirements.txt
  if errorlevel 1 (
    echo [MouseIt] Dependency installation failed.
    pause
    exit /b 1
  )
  "%VENV_PY%" -c "from PySide6 import QtCore, QtGui, QtWidgets; import PIL" >nul 2>nul
  if errorlevel 1 (
    echo [MouseIt] Dependencies installed but PySide6/PIL cannot be imported.
    pause
    exit /b 1
  )
)

start "" ".venv\Scripts\pythonw.exe" -m mouse_it
endlocal
exit /b 0

:find_python
if defined MOUSEIT_PYTHON call :check_python "%MOUSEIT_PYTHON%"
if defined PY_CMD goto :eof
where py >nul 2>nul
if errorlevel 1 goto :find_python_path
for /f "delims=" %%P in ('py -3 -c "import sys; print(sys.executable)" 2^>nul') do call :check_python "%%P"
:find_python_path
if defined PY_CMD goto :eof
for /f "delims=" %%P in ('where python 2^>nul') do call :maybe_check "%%P"
goto :eof

:maybe_check
if defined PY_CMD goto :eof
call :check_python "%~1"
goto :eof

:check_python
"%~1" -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)" >nul 2>nul
if not errorlevel 1 set "PY_CMD=%~1"
goto :eof
