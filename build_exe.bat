@echo off
setlocal enabledelayedexpansion
title Pushkar Irrigation - Build .exe

echo ============================================
echo   PUSHKAR IRRIGATION - Build standalone .exe
echo ============================================
echo.
echo This is a one-time (or per-update) build step, run on a Windows PC
echo that has Python installed. It produces a single PushkarIrrigation.exe
echo that needs nothing else on the machine that later runs it -- that
echo machine just double-clicks the .exe, which opens the cloud-hosted
echo app in its own window (see desktop_app.py's CLOUD_URL). Node/npm
echo isn't needed here any more either: this launcher has no frontend of
echo its own to build, the cloud deployment already serves one.
echo.

where python >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Python was not found on PATH. Install Python 3.11+ from
  echo https://www.python.org/downloads/ and check "Add python.exe to PATH"
  echo during setup, then run this file again.
  pause
  exit /b 1
)

echo [1/4] Setting up the build environment...
if not exist backend\.venv (
  python -m venv backend\.venv
)
call backend\.venv\Scripts\activate.bat
python -m pip install -q --upgrade pip
pip install -q pyinstaller
if errorlevel 1 (
  echo [ERROR] Failed to install build dependencies. See the messages above.
  pause
  exit /b 1
)

echo [2/4] Cleaning up any previous build...
if exist build\pyinstaller rmdir /s /q build\pyinstaller
if exist dist_exe rmdir /s /q dist_exe

echo [3/4] Building PushkarIrrigation.exe...
rem This launcher has no dependencies beyond the Python standard library
rem any more (it just opens a browser window at a fixed cloud URL -- see
rem desktop_app.py) -- no backend/frontend bundling, no shapely/pyproj
rem native-library packaging concerns, nothing from requirements.txt at
rem all. --icon's source is resolved relative to --specpath (build\), not
rem to this script's own working directory, so an absolute path via %CD%
rem is needed here, or PyInstaller looks for it under build\ instead of
rem the real installer\pushkar.ico and fails outright.
pyinstaller --noconfirm --onefile --name PushkarIrrigation ^
  --distpath dist_exe ^
  --workpath build\pyinstaller ^
  --specpath build ^
  --icon "%CD%\installer\pushkar.ico" ^
  backend\desktop_app.py

if errorlevel 1 (
  echo.
  echo [ERROR] The build failed. See the messages above.
  pause
  exit /b 1
)

echo [4/4] Portable .exe built:  dist_exe\PushkarIrrigation.exe
echo.

echo Building the installer (Pushkar-Irrigation-Setup.exe)...
rem No NSIS, Inno Setup, or any other separate installer-building tool --
rem setup_app.py IS the installer, built by the same PyInstaller already
rem used above. --add-binary embeds the .exe just built (and its icon)
rem as data inside this second .exe; setup_app.py copies them out to
rem %LOCALAPPDATA%\Programs\PushkarIrrigation, creates Start Menu/Desktop
rem shortcuts (via the Windows Script Host, cscript -- no extra Python
rem package needed for that either), and registers a real uninstaller.
rem --icon (like --add-binary above) is resolved relative to --specpath,
rem not this script's own directory -- an absolute path via %CD% is
rem needed here too, or PyInstaller looks for the icon under build\
rem instead of the real installer\pushkar.ico and fails outright.
rem --windowed: setup_app.py drives the whole install through a small
rem Tkinter window, not console print()s, so this never allocates (or
rem has to hide) a console at all -- unlike PushkarIrrigation.exe above,
rem which deliberately keeps a console to hide for its own stdout/crash
rem reasons, this one has no console output left to need one for.
pyinstaller --noconfirm --onefile --windowed --name Pushkar-Irrigation-Setup ^
  --distpath dist_exe ^
  --workpath build\pyinstaller_setup ^
  --specpath build ^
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
echo Farmers, quotations, invoices and stock all live in the cloud now, the
echo same data whether opened from this PC or the Android app -- nothing
echo meaningful is stored on this computer any more.
echo.
pause
