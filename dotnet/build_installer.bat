@echo off
setlocal enabledelayedexpansion
title Pushkar Irrigation - Build Windows Installer

echo ============================================
echo   PUSHKAR IRRIGATION - Build Windows Setup.exe
echo ============================================
echo.
echo This is a BUILD-MACHINE step, run once per release by a developer.
echo It produces installer\PushkarIrrigationSetup.exe -- that single
echo file is what you hand to an end user. They just double-click it
echo and click through a normal Windows install wizard (Start Menu
echo shortcut, optional Desktop icon, a real uninstaller); they never
echo see this window, or any command prompt, at all.
echo.
echo Prerequisites on THIS machine only:
echo   - .NET 10 SDK with the MAUI workload (run run_maui_windows.bat
echo     once first if you haven't already -- it installs the workload)
echo   - Inno Setup 6 (free): https://jrsoftware.org/isdl.php
echo.

where dotnet >nul 2>nul
if errorlevel 1 (
  echo [ERROR] .NET SDK was not found on PATH. Install .NET 10 SDK from
  echo https://dotnet.microsoft.com/download/dotnet/10.0 then run this file again.
  pause
  exit /b 1
)

set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" (
  echo [ERROR] Inno Setup 6 was not found at the usual install path.
  echo Install it ^(free^) from https://jrsoftware.org/isdl.php then run
  echo this file again.
  pause
  exit /b 1
)

echo [1/2] Publishing a self-contained Release build for Windows x64
echo       ^(this bundles its own .NET/Windows App SDK runtime, so the
echo       installed app has no separate runtime prerequisite^)...
pushd "%~dp0src\PushkarIrrigation.Maui"
dotnet publish PushkarIrrigation.Maui.csproj -f net10.0-windows10.0.19041.0 -c Release -r win-x64 --self-contained true -p:WindowsPackageType=None
set PUBLISH_RESULT=%errorlevel%
popd

if not %PUBLISH_RESULT%==0 (
  echo.
  echo [ERROR] Publish failed. See the messages above.
  pause
  exit /b 1
)

echo [2/2] Building the installer...
"%ISCC%" "%~dp0installer\PushkarIrrigation.iss"
set ISCC_RESULT=%errorlevel%

if not %ISCC_RESULT%==0 (
  echo.
  echo [ERROR] Installer build failed. See the messages above.
  pause
  exit /b 1
)

echo.
echo ============================================
echo   Done: installer\PushkarIrrigationSetup.exe
echo ============================================
echo Share that one file. Running it installs Pushkar Irrigation like
echo any other Windows application -- no command prompt, on either end.
echo.
pause
