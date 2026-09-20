@echo off
setlocal enabledelayedexpansion
title Pushkar Irrigation - MAUI (Windows)

echo ============================================
echo   PUSHKAR IRRIGATION - MAUI app (Windows)
echo ============================================
echo.

where dotnet >nul 2>nul
if errorlevel 1 (
  echo [ERROR] .NET SDK was not found on PATH. Install .NET 10 SDK from
  echo https://dotnet.microsoft.com/download/dotnet/10.0 then run this file again.
  pause
  exit /b 1
)

echo [1/2] Installing the MAUI workload (safe to re-run -- only installs
echo       what's missing; first run downloads several GB and can take
echo       a while, later runs are fast)...
dotnet workload install maui --skip-sign-check
if errorlevel 1 (
  echo [ERROR] Failed to install the MAUI workload. See the messages above.
  pause
  exit /b 1
)

echo [2/2] Building and launching the app for Windows...
pushd "%~dp0src\PushkarIrrigation.Maui"
dotnet build -t:Run -f net10.0-windows10.0.19041.0
set BUILD_RESULT=%errorlevel%
popd

if not %BUILD_RESULT%==0 (
  echo.
  echo [ERROR] Build or run failed. See the messages above.
  pause
  exit /b 1
)

pause
