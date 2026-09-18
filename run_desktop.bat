@echo off
setlocal enabledelayedexpansion
title Pushkar Irrigation

echo ============================================
echo   PUSHKAR IRRIGATION - Desktop App
echo   ^|^| Arham ^|^|
echo ============================================
echo.

where python >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Python was not found on PATH. Install Python 3.11+ from
  echo https://www.python.org/downloads/ and check "Add python.exe to PATH"
  echo during setup, then run this file again.
  pause
  exit /b 1
)

where node >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Node.js was not found on PATH. Install the LTS release from
  echo https://nodejs.org/ then run this file again.
  pause
  exit /b 1
)

echo [1/7] Checking backend virtual environment...
if not exist backend\.venv (
  echo   Creating virtual environment...
  python -m venv backend\.venv
)
call backend\.venv\Scripts\activate.bat

echo [2/7] Installing backend dependencies...
python -m pip install -q --upgrade pip
pip install -q -r backend\requirements.txt
if errorlevel 1 (
  echo [ERROR] Failed to install backend dependencies. See the messages above.
  pause
  exit /b 1
)

echo [3/7] Initializing database (seed data is safe to re-run)...
rem Data lives under this Windows account's own AppData folder, not inside
rem this project folder -- so it is not lost/overwritten if the app itself
rem is later moved, reinstalled, or updated, and works even if the project
rem folder ends up somewhere read-only (e.g. under Program Files).
set "PUSHKAR_DATA_DIR=%LOCALAPPDATA%\PushkarIrrigation"
if not exist "%PUSHKAR_DATA_DIR%" mkdir "%PUSHKAR_DATA_DIR%"
set "PUSHKAR_DB_PATH=%PUSHKAR_DATA_DIR%\pushkar.db"
pushd backend
python -m app.seed
popd

echo [4/7] Building the app (installing dependencies is first run only;
echo       the build itself always runs, so updates always take effect)...
pushd frontend
if not exist node_modules (
  call npm install
)
call npm run build
if errorlevel 1 (
  echo [ERROR] Failed to build the app. See the messages above.
  popd
  pause
  exit /b 1
)
popd

echo [5/7] Checking whether the server is already running...
set "PUSHKAR_PORT=8000"
powershell -NoProfile -Command "try { (New-Object Net.Sockets.TcpClient).Connect('127.0.0.1', %PUSHKAR_PORT%); exit 0 } catch { exit 1 }" >nul 2>nul
if not errorlevel 1 (
  echo   Server already running on port %PUSHKAR_PORT% -- reusing it.
  goto :open_window
)

echo [6/7] Starting Pushkar Irrigation ...
start "Pushkar Irrigation - Server (closing this window stops the app)" /min cmd /c "call backend\.venv\Scripts\activate.bat && cd backend && set PUSHKAR_DB_PATH=%PUSHKAR_DB_PATH% && python -m uvicorn app.main:app --host 127.0.0.1 --port %PUSHKAR_PORT%"

echo   Waiting for the server to come up...
set "READY=0"
for /l %%i in (1,1,30) do (
  if "!READY!"=="0" (
    powershell -NoProfile -Command "try { (New-Object Net.Sockets.TcpClient).Connect('127.0.0.1', %PUSHKAR_PORT%); exit 0 } catch { exit 1 }" >nul 2>nul
    if not errorlevel 1 (
      set "READY=1"
    ) else (
      timeout /t 1 /nobreak >nul
    )
  )
)
if "%READY%"=="0" (
  echo [ERROR] The server did not start. Check the "Pushkar Irrigation - Server"
  echo window for the actual error message.
  pause
  exit /b 1
)

:open_window
echo [7/7] Opening Pushkar Irrigation ...
rem "--app=" opens a plain window with no address bar or tabs, so this
rem looks and feels like a real desktop app rather than a browser tab.
rem Falls back to the system default browser if neither Edge nor Chrome
rem is on PATH at their usual install locations.
set "APP_URL=http://127.0.0.1:%PUSHKAR_PORT%/"
set "EDGE=%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"
set "EDGE2=%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"
set "CHROME=%ProgramFiles%\Google\Chrome\Application\chrome.exe"
set "CHROME2=%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"
if exist "%EDGE%" (
  start "" "%EDGE%" --app=%APP_URL% --window-size=1400,900
) else if exist "%EDGE2%" (
  start "" "%EDGE2%" --app=%APP_URL% --window-size=1400,900
) else if exist "%CHROME%" (
  start "" "%CHROME%" --app=%APP_URL% --window-size=1400,900
) else if exist "%CHROME2%" (
  start "" "%CHROME2%" --app=%APP_URL% --window-size=1400,900
) else (
  start "" "%APP_URL%"
)

echo.
echo Pushkar Irrigation is open. Your data is saved on this computer at:
echo   %PUSHKAR_DATA_DIR%
echo.
echo To stop the app, close the minimized "Pushkar Irrigation - Server" window
echo (check the taskbar if you don't see it).
echo.
pause
