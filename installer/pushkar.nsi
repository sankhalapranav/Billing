; Pushkar Irrigation - Windows installer
;
; Wraps the already-built dist_exe\PushkarIrrigation.exe (produced by
; build_exe.bat, which must run first) into a real Windows installer:
; a Start Menu entry, a Desktop shortcut, and a proper "Apps & Features"
; uninstall entry -- the same install experience as any other Windows
; application, not just a portable .exe copied around by hand.
;
; Installs per-user (no administrator prompt) under
; %LOCALAPPDATA%\Programs\PushkarIrrigation, matching how the app itself
; already stores its data under %LOCALAPPDATA%\PushkarIrrigation.
;
; Built with makensis (NSIS) -- see build_exe.bat, which runs this
; automatically when NSIS is installed and on PATH.

!define APP_NAME "Pushkar Irrigation"
!define APP_EXE "PushkarIrrigation.exe"
!define COMPANY "Pushkar Irrigation"
!define UNINST_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\PushkarIrrigation"

Name "${APP_NAME}"
OutFile "..\dist_exe\Pushkar-Irrigation-Setup.exe"
InstallDir "$LOCALAPPDATA\Programs\PushkarIrrigation"
RequestExecutionLevel user
Icon "pushkar.ico"
UninstallIcon "pushkar.ico"

!include "MUI2.nsh"

!define MUI_ICON "pushkar.ico"
!define MUI_UNICON "pushkar.ico"
!define MUI_ABORTWARNING

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\${APP_EXE}"
!define MUI_FINISHPAGE_RUN_TEXT "Launch Pushkar Irrigation now"
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "English"

Section "Install"
  SetOutPath "$INSTDIR"
  File "..\dist_exe\PushkarIrrigation.exe"
  File "pushkar.ico"

  CreateDirectory "$SMPROGRAMS\Pushkar Irrigation"
  CreateShortCut "$SMPROGRAMS\Pushkar Irrigation\Pushkar Irrigation.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\pushkar.ico"
  CreateShortCut "$SMPROGRAMS\Pushkar Irrigation\Uninstall Pushkar Irrigation.lnk" "$INSTDIR\uninstall.exe"
  CreateShortCut "$DESKTOP\Pushkar Irrigation.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\pushkar.ico"

  WriteUninstaller "$INSTDIR\uninstall.exe"

  WriteRegStr HKCU "${UNINST_KEY}" "DisplayName" "${APP_NAME}"
  WriteRegStr HKCU "${UNINST_KEY}" "UninstallString" "$INSTDIR\uninstall.exe"
  WriteRegStr HKCU "${UNINST_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayIcon" "$INSTDIR\pushkar.ico"
  WriteRegStr HKCU "${UNINST_KEY}" "Publisher" "${COMPANY}"
  WriteRegDWORD HKCU "${UNINST_KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINST_KEY}" "NoRepair" 1
SectionEnd

Section "Uninstall"
  Delete "$INSTDIR\${APP_EXE}"
  Delete "$INSTDIR\pushkar.ico"
  Delete "$INSTDIR\uninstall.exe"
  RMDir "$INSTDIR"

  Delete "$SMPROGRAMS\Pushkar Irrigation\Pushkar Irrigation.lnk"
  Delete "$SMPROGRAMS\Pushkar Irrigation\Uninstall Pushkar Irrigation.lnk"
  RMDir "$SMPROGRAMS\Pushkar Irrigation"
  Delete "$DESKTOP\Pushkar Irrigation.lnk"

  DeleteRegKey HKCU "${UNINST_KEY}"

  MessageBox MB_YESNO "Also delete your saved data (farmers, quotations, invoices, registers) at $LOCALAPPDATA\PushkarIrrigation? This cannot be undone." IDNO skip_data
    RMDir /r "$LOCALAPPDATA\PushkarIrrigation"
  skip_data:
SectionEnd
