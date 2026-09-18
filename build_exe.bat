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

echo [1/6] Building the frontend...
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

echo [2/6] Setting up the backend build environment...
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

echo [3/6] Cleaning up any previous build...
if exist build\pyinstaller rmdir /s /q build\pyinstaller
if exist dist_exe rmdir /s /q dist_exe

echo [4/6] Building PushkarIrrigation.exe (this can take several minutes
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

echo [5/6] Portable .exe built:  dist_exe\PushkarIrrigation.exe
echo.

where makensis >nul 2>nul
if errorlevel 1 (
  echo [6/6] Skipping installer -- NSIS ^(makensis^) was not found on PATH.
  echo.
  echo The portable .exe above already works on its own: copy it anywhere
  echo and double-click it, no install needed. For a real Windows
  echo installer instead ^(Start Menu entry, Desktop shortcut, an
  echo uninstaller listed in "Apps ^& Features"^), install NSIS ^(free^)
  echo from https://nsis.sourceforge.io/Download, make sure makensis.exe
  echo ends up on PATH, then run this file again.
  echo.
  pause
  exit /b 0
)

echo [6/6] Building the installer ^(PushkarIrrigationSetup.exe^)...
pushd installer
makensis pushkar.nsi
if errorlevel 1 (
  echo [ERROR] Installer build failed. See the messages above.
  popd
  pause
  exit /b 1
)
popd

echo.
echo Done. Two things were built:
echo.
echo   dist_exe\PushkarIrrigation.exe        -- portable, no install needed
echo   dist_exe\PushkarIrrigationSetup.exe   -- a real installer: Start Menu
echo                                            entry, Desktop shortcut, and
echo                                            an uninstaller listed in
echo                                            "Apps ^& Features", same as
echo                                            any other Windows program
echo.
echo Either one saves its data at %%LOCALAPPDATA%%\PushkarIrrigation on
echo whichever PC it's run on -- share PushkarIrrigationSetup.exe with the
echo shop's PC for a normal install experience.
echo.
pause
