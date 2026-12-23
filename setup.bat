@echo off
setlocal EnableExtensions EnableDelayedExpansion
title CarePath Patiala - Setup
set "ROOT=%~dp0"
set "PYTHONUTF8=1"

echo.
echo ===== CarePath Patiala - first-time setup =====
echo This installs the project's dependencies inside this folder.
echo An internet connection is needed. It usually takes 3 to 5 minutes.
echo.

rem --- 1. Find Python 3.11 or newer ------------------------------------------
rem Each candidate must actually run Python and print 701 (= version 3.11+).
rem Exit codes alone are not trusted: the newer "py" install manager can
rem report success even when the requested version is not installed.
set "PY="
for %%V in (3.13 3.12 3.11 3.14) do if not defined PY call :trypy "py -%%V"
if not defined PY call :trypy "py"
if not defined PY call :trypy "python"
if not defined PY (
    echo [ERROR] Python 3.11 or newer was not found.
    echo Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH".
    goto :fail
)
for /f "delims=" %%A in ('%PY% --version') do echo [OK] %%A using: %PY%

rem --- 2. Find Node.js 20.19+ or 22.12+ --------------------------------------
where node >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Node.js was not found.
    echo Install the LTS version from https://nodejs.org/ and open this file again.
    goto :fail
)
node -e "const [a,b]=process.versions.node.split('.').map(Number);process.exit((a===20&&b>=19)||(a===22&&b>=12)||a>=24||a===23?0:1)"
if errorlevel 1 (
    echo [ERROR] This Node.js version is too old. Install the LTS version from https://nodejs.org/
    goto :fail
)
for /f "delims=" %%A in ('node --version') do echo [OK] Node.js %%A

rem --- 3. Backend ------------------------------------------------------------
echo.
echo [1/5] Creating the Python environment...
cd /d "%ROOT%backend" || goto :fail
if not exist ".venv\Scripts\python.exe" (
    %PY% -m venv .venv || goto :fail
)

echo [2/5] Installing backend packages...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements-dev.txt || goto :fail

echo [3/5] Creating the database and importing the hospitals...
".venv\Scripts\python.exe" -m alembic upgrade head || goto :fail
".venv\Scripts\python.exe" -m app.scripts.import_hospitals || goto :fail

echo [4/5] Adding demo accounts and demo slots...
".venv\Scripts\python.exe" -m app.scripts.seed_demo || goto :fail

rem --- 4. Frontend -----------------------------------------------------------
echo [5/5] Installing frontend packages...
cd /d "%ROOT%frontend" || goto :fail
call npm ci --no-audit --no-fund || goto :fail

echo.
echo ===== Setup complete =====
echo Now double-click start.bat to run the app.
echo.
pause
exit /b 0

:fail
echo.
echo Setup did not finish. Read the message above, fix it and run setup.bat again.
echo.
pause
exit /b 1

:trypy
set "CAND=%~1"
for /f "delims=" %%O in ('%CAND% -c "import sys; print(700 + (sys.version_info >= (3, 11)))" 2^>nul') do (
    if "%%O"=="701" set "PY=%CAND%"
)
exit /b 0
