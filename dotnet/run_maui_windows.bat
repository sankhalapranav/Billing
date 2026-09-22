@echo off
setlocal enabledelayedexpansion
title Pushkar Irrigation - MAUI (Windows)

echo ============================================
echo   PUSHKAR IRRIGATION - MAUI app (Windows)
echo ============================================
echo.
echo This builds and runs a DEBUG build for development -- it shows
echo this console window the whole time it's running. To hand the app
echo to an end user instead, run build_installer.bat once to produce
echo installer\PushkarIrrigationSetup.exe -- a normal double-click
echo Windows installer with a Start Menu/Desktop shortcut and no
echo command prompt involved at all.
echo.

where dotnet >nul 2>nul
if errorlevel 1 (
  echo [ERROR] .NET SDK was not found on PATH. Install .NET 10 SDK from
  echo https://dotnet.microsoft.com/download/dotnet/10.0 then run this file again.
  pause
  exit /b 1
)

echo [1/3] Installing the MAUI workload (safe to re-run -- only installs
echo       what's missing; first run downloads several GB and can take
echo       a while, later runs are fast)...
dotnet workload install maui --skip-sign-check
if errorlevel 1 (
  echo [ERROR] Failed to install the MAUI workload. See the messages above.
  pause
  exit /b 1
)

echo [2/3] Cleaning previous build output (dotnet build -t:Run has been
echo       seen to silently skip a real rebuild and try to launch a
echo       stale/missing .exe -- exit code 9009 -- when this isn't done
echo       first; a plain clean avoids that every time)...
pushd "%~dp0src\PushkarIrrigation.Maui"
dotnet clean -f net10.0-windows10.0.19041.0
popd

echo [3/3] Building the app for Windows...
pushd "%~dp0src\PushkarIrrigation.Maui"
dotnet build -f net10.0-windows10.0.19041.0
set BUILD_RESULT=%errorlevel%
popd

if not %BUILD_RESULT%==0 (
  echo.
  echo [ERROR] Build failed. See the messages above.
  pause
  exit /b 1
)

echo Launching...
start "" "%~dp0src\PushkarIrrigation.Maui\bin\Debug\net10.0-windows10.0.19041.0\win-x64\PushkarIrrigation.Maui.exe"

pause
