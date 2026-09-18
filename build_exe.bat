@echo off
setlocal enabledelayedexpansion
title Pushkar Irrigation - Build .exe

echo ============================================
echo   PUSHKAR IRRIGATION - Build standalone .exe
echo ============================================
echo.
echo This is a one-time (or per-update) build step, run on a Windows PC
echo that has Python and Node installed. It produces a single
echo PushkarIrrigation.exe that needs neither on the machine that later
echo runs it -- that machine just double-clicks the .exe.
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

echo [1/5] Building the frontend...
pushd frontend
if not exist node_modules (
  call npm install
)
call npm run build
if errorlevel 1 (
  echo [ERROR] Frontend build failed. See the messages above.
  popd
  pause
  exit /b 1
)
popd

echo [2/5] Setting up the backend build environment...
if not exist backend\.venv (
  python -m venv backend\.venv
)
call backend\.venv\Scripts\activate.bat
python -m pip install -q --upgrade pip
pip install -q -r backend\requirements.txt
pip install -q pyinstaller pyinstaller-hooks-contrib
if errorlevel 1 (
  echo [ERROR] Failed to install build dependencies. See the messages above.
  pause
  exit /b 1
)

echo [3/5] Cleaning up any previous build...
if exist build\pyinstaller rmdir /s /q build\pyinstaller
if exist dist_exe rmdir /s /q dist_exe

echo [4/5] Building PushkarIrrigation.exe (this can take several minutes
echo       the first time)...
pyinstaller --noconfirm --onefile --name PushkarIrrigation ^
  --distpath dist_exe ^
  --workpath build\pyinstaller ^
  --specpath build ^
  --paths backend ^
  --add-data "frontend\dist;frontend_dist" ^
  --collect-all uvicorn ^
  --hidden-import app.main ^
  backend\desktop_app.py

if errorlevel 1 (
  echo.
  echo [ERROR] The build failed. See the messages above.
  echo.
  echo The most likely cause is shapely/pyproj: both ship native (compiled^)
  echo libraries and pyproj also needs its own data files, which PyInstaller
  echo doesn't always find automatically. "pyinstaller-hooks-contrib" ^(just
  echo installed above^) covers most of this, but if the .exe itself later
  echo fails with a pyproj/GEOS/PROJ error when opening the map, that's
  echo where to look next.
  pause
  exit /b 1
)

echo [5/5] Done.
echo.
echo Your standalone app is at:  dist_exe\PushkarIrrigation.exe
echo.
echo Copy that one file anywhere -- Desktop, a USB stick, another PC -- and
echo double-click it. No Python or Node install is needed on the machine
echo that runs it. Its data is saved at %%LOCALAPPDATA%%\PushkarIrrigation
echo on whichever PC it's run on.
echo.
pause
