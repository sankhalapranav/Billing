@echo off
setlocal enabledelayedexpansion
title Pushkar Irrigation

echo ============================================
echo   PUSHKAR IRRIGATION - Drip Design ^& Farmer Management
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

echo [1/6] Checking backend virtual environment...
if not exist backend\.venv (
  echo   Creating virtual environment...
  python -m venv backend\.venv
)
call backend\.venv\Scripts\activate.bat

echo [2/6] Installing backend dependencies...
python -m pip install -q --upgrade pip
pip install -q -r backend\requirements.txt
if errorlevel 1 (
  echo [ERROR] Failed to install backend dependencies. See the messages above.
  echo.
  echo If the error mentions "proj executable not found" or building pyproj
  echo from source: your Python version is likely newer than this project's
  echo pinned packages have prebuilt wheels for. Try:
  echo   backend\.venv\Scripts\activate
  echo   pip install --upgrade pyproj shapely
  echo   pip install -r backend\requirements.txt
  echo then run this file again.
  pause
  exit /b 1
)

echo [3/6] Initializing database (seed data is safe to re-run)...
pushd backend
python -m app.seed
popd

echo [4/6] Installing frontend dependencies (first run only, this can take a few minutes)...
pushd frontend
if not exist node_modules (
  call npm install
)
popd

echo [5/6] Starting backend on http://localhost:8000 ...
start "Pushkar Irrigation - Backend" cmd /k "call backend\.venv\Scripts\activate.bat && cd backend && python -m uvicorn app.main:app --host 0.0.0.0 --port 8000"

echo [6/6] Starting frontend on http://localhost:5173 ...
start "Pushkar Irrigation - Frontend" cmd /k "cd frontend && npm run dev -- --port 5173"

timeout /t 5 /nobreak >nul
start "" "http://localhost:5173"

echo.
echo Pushkar Irrigation is starting in two windows (backend + frontend).
echo Close both windows to stop the application.
echo.
pause
