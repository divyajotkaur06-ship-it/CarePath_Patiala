@echo off
setlocal EnableExtensions
title CarePath Patiala - Start
set "ROOT=%~dp0"
set "PYTHONUTF8=1"

if not exist "%ROOT%backend\.venv\Scripts\python.exe" goto :nosetup
if not exist "%ROOT%frontend\node_modules" goto :nosetup

netstat -ano | findstr /r /c:":8000 .*LISTENING" >nul
if not errorlevel 1 (
    echo Port 8000 is already in use. Close the other program or an old CarePath window, then try again.
    pause
    exit /b 1
)
netstat -ano | findstr /r /c:":5173 .*LISTENING" >nul
if not errorlevel 1 (
    echo Port 5173 is already in use. Close the other program or an old CarePath window, then try again.
    pause
    exit /b 1
)

echo Refreshing demo slots for today and the next 5 days...
cd /d "%ROOT%backend" || exit /b 1
".venv\Scripts\python.exe" -m app.scripts.seed_demo >nul
if errorlevel 1 (
    echo Could not refresh the demo slots.
    pause
    exit /b 1
)

echo Starting the backend and the frontend...
start "CarePath Backend - keep this window open" /d "%ROOT%backend" cmd /k ".venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
start "CarePath Frontend - keep this window open" /d "%ROOT%frontend" cmd /k "npm run dev"

echo Waiting for the app to be ready...
for /l %%I in (1,1,60) do (
    powershell -NoProfile -Command "try { $null = Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 http://localhost:5173/api/v1/health; exit 0 } catch { exit 1 }" >nul 2>&1
    if not errorlevel 1 goto :ready
    ping -n 2 127.0.0.1 >nul
)
echo The app did not start in time. Check the two new windows for an error.
pause
exit /b 1

:ready
echo App is ready: http://localhost:5173
start "" "http://localhost:5173"
echo.
echo To stop the app, close the two CarePath windows.
ping -n 6 127.0.0.1 >nul
exit /b 0

:nosetup
echo Setup has not been done yet. Double-click setup.bat first.
pause
exit /b 1
