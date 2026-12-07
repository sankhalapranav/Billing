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
rem app/data holds CSV reference tables read at runtime via a plain
rem Path(__file__)-relative lookup (app/services/pipe_lookup.py,
rem app/seed.py) -- PyInstaller's static analysis only follows Python
rem imports, so a package's own non-.py data files need their own
rem --add-data too, or they're simply missing from the frozen build and
rem that lookup fails with FileNotFoundError the first time it's used.
pyinstaller --noconfirm --onefile --name PushkarIrrigation ^
  --distpath dist_exe ^
  --workpath build\pyinstaller ^
  --specpath build ^
  --paths backend ^
  --icon "%CD%\installer\pushkar.ico" ^
  --add-data "%CD%\frontend\dist;frontend_dist" ^
  --add-data "%CD%\backend\app\data;app\data" ^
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

echo [5/6] Portable .exe built:  dist_exe\PushkarIrrigation.exe
echo.

echo [6/6] Building the installer ^(Pushkar-Irrigation-Setup.exe^)...
rem No NSIS, Inno Setup, or any other separate installer-building tool --
rem setup_app.py IS the installer, built by the same PyInstaller already
rem used above. --add-binary embeds the .exe just built (and its icon)
rem as data inside this second .exe; setup_app.py copies them out to
rem %LOCALAPPDATA%\Programs\PushkarIrrigation, creates Start Menu/Desktop
rem shortcuts (via the Windows Script Host, cscript -- no extra Python
rem package needed for that either), and registers a real uninstaller.
rem --icon (like --add-data/--add-binary above) is resolved relative to
rem --specpath, not this script's own directory -- an absolute path via
rem %CD% is needed here too, or PyInstaller looks for the icon under
rem build\ instead of the real installer\pushkar.ico and fails outright.
rem --windowed: setup_app.py drives the whole install through a small
rem Tkinter window, not console print()s, so this never allocates (or
rem has to hide) a console at all -- unlike PushkarIrrigation.exe above,
rem which deliberately keeps a console to hide for its own stdout/crash
rem reasons, this one has no console output left to need one for.
pyinstaller --noconfirm --onefile --windowed --name Pushkar-Irrigation-Setup ^
  --distpath dist_exe ^
  --workpath build\pyinstaller_setup ^
  --specpath build ^
  --paths backend ^
  --icon "%CD%\installer\pushkar.ico" ^
  --add-binary "%CD%\dist_exe\PushkarIrrigation.exe;." ^
  --add-binary "%CD%\installer\pushkar.ico;." ^
  backend\setup_app.py

if errorlevel 1 (
  echo [ERROR] Installer build failed. See the messages above.
  pause
  exit /b 1
)

echo.
echo Done. Two things were built, but only one is for the customer:
echo.
echo   dist_exe\Pushkar-Irrigation-Setup.exe  -- give this one to the shop.
echo                                             A real installer: Start Menu
echo                                             entry, Desktop shortcut, and
echo                                             an uninstaller listed in
echo                                             "Apps ^& Features", same as
echo                                             any other Windows program.
echo   dist_exe\PushkarIrrigation.exe         -- portable build used only to
echo                                             test the app itself before
echo                                             building the installer above
echo                                             (it's already embedded inside
echo                                             the installer) -- don't hand
echo                                             this one out too, or whoever
echo                                             gets both won't know which
echo                                             to run.
echo.
echo The app's data lives at %%LOCALAPPDATA%%\PushkarIrrigation on whichever
echo PC it's run on.
echo.
pause
