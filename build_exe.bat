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

echo [1/7] Building the frontend...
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

echo [2/7] Setting up the backend build environment...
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

echo [3/7] Cleaning up any previous build...
if exist build\pyinstaller rmdir /s /q build\pyinstaller
if exist dist_exe rmdir /s /q dist_exe

echo [4/7] Building PushkarIrrigation.exe (this can take several minutes
echo       the first time)...
rem --add-data's source is resolved relative to --specpath (build\), not
rem to this script's own working directory -- "frontend\dist" alone
rem would make PyInstaller look for build\frontend\dist and fail with
rem "Unable to find ...". %CD% is captured here, before --specpath build
rem changes what "relative" means, so this always points at the real
rem frontend\dist next to this script, regardless of where it's run from.
rem
rem --collect-submodules (not --collect-all) for uvicorn: uvicorn picks
rem its HTTP/websocket implementation at runtime, so PyInstaller's static
rem analysis needs telling to include every submodule explicitly or some
rem of them go missing from the frozen build -- but --collect-all also
rem pulls in uvicorn's own .py source as loose, readable files alongside
rem the compiled app, not just its compiled bytecode. --collect-submodules
rem gets the same "nothing missing at runtime" result while still
rem compiling everything into the archive like the rest of the app.
rem --exclude-module pytest/_pytest: numpy (pulled in for shapely/pyproj)
rem has an internal, guarded self-test helper that references pytest;
rem since this project's own requirements.txt lists pytest too (for its
rem own test suite), PyInstaller sees it as importable and would otherwise
rem bundle a slice of it into a customer-facing build for no reason.
pyinstaller --noconfirm --onefile --name PushkarIrrigation ^
  --distpath dist_exe ^
  --workpath build\pyinstaller ^
  --specpath build ^
  --paths backend ^
  --add-data "%CD%\frontend\dist;frontend_dist" ^
  --collect-submodules uvicorn ^
  --exclude-module pytest ^
  --exclude-module _pytest ^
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

echo [5/7] Portable .exe built:  dist_exe\PushkarIrrigation.exe
echo.

rem The installer needs NSIS's compiler (makensis) to package it -- rather
rem than making that a separate manual install step, use it if it's
rem already on PATH, otherwise fetch NSIS's own portable .zip build
rem (~2 MB, no installer of its own to run, official sourceforge.net
rem release) straight into tools\nsis and use that instead. Cached after
rem the first run, so this only happens once per machine.
set "NSIS_VERSION=3.09"
set "MAKENSIS=makensis"
where makensis >nul 2>nul
if errorlevel 1 (
  if exist "tools\nsis\nsis-%NSIS_VERSION%\makensis.exe" (
    set "MAKENSIS=%CD%\tools\nsis\nsis-%NSIS_VERSION%\makensis.exe"
  ) else (
    echo [6/7] NSIS not found -- fetching a portable copy automatically
    echo       ^(one-time, ~2 MB, no install needed^)...
    if not exist tools mkdir tools
    powershell -NoProfile -ExecutionPolicy Bypass -Command ^
      "try { [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -UseBasicParsing -Uri 'https://sourceforge.net/projects/nsis/files/NSIS%%203/%NSIS_VERSION%/nsis-%NSIS_VERSION%.zip/download' -OutFile 'tools\nsis.zip' } catch { exit 1 }"
    if errorlevel 1 (
      echo   Couldn't download NSIS automatically ^(no internet, or it's
      echo   blocked^). Skipping the installer -- the portable .exe above
      echo   already works fine on its own, nothing else needed for that.
      echo   Fix your internet connection and run this file again for the
      echo   installer too, or install NSIS yourself from
      echo   https://nsis.sourceforge.io/Download and put makensis.exe on
      echo   PATH.
      echo.
      pause
      exit /b 0
    )
    powershell -NoProfile -ExecutionPolicy Bypass -Command ^
      "Expand-Archive -Path 'tools\nsis.zip' -DestinationPath 'tools\nsis' -Force"
    del /q tools\nsis.zip 2>nul
    if not exist "tools\nsis\nsis-%NSIS_VERSION%\makensis.exe" (
      echo   Downloaded NSIS but makensis.exe wasn't where expected
      echo   afterwards. Skipping the installer -- the portable .exe above
      echo   still works fine on its own.
      pause
      exit /b 0
    )
    set "MAKENSIS=%CD%\tools\nsis\nsis-%NSIS_VERSION%\makensis.exe"
  )
)

echo [7/7] Building the installer ^(Pushkar-Irrigation-Setup.exe^)...
pushd installer
"%MAKENSIS%" pushkar.nsi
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
echo   dist_exe\PushkarIrrigation.exe         -- portable, no install needed
echo   dist_exe\Pushkar-Irrigation-Setup.exe  -- a real installer: Start Menu
echo                                             entry, Desktop shortcut, and
echo                                             an uninstaller listed in
echo                                             "Apps ^& Features", same as
echo                                             any other Windows program
echo.
echo Either one saves its data at %%LOCALAPPDATA%%\PushkarIrrigation on
echo whichever PC it's run on -- share Pushkar-Irrigation-Setup.exe with the
echo shop's PC for a normal install experience.
echo.
pause
