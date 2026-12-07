"""Entry point for the standalone Windows installer (see build_exe.bat).

Frozen into Pushkar-Irrigation-Setup.exe by PyInstaller, with the
already-built PushkarIrrigation.exe and installer/pushkar.ico embedded
inside it as bundled data (--add-binary in build_exe.bat). Running it
copies both to a per-user install folder, creates Start Menu/Desktop
shortcuts, and registers a real uninstaller -- a normal Windows install
experience with no separate installer-building tool (NSIS, Inno Setup,
...) needed at all: this script IS the installer, the same way
desktop_app.py IS the app.

Windows-only. `winreg` is imported dynamically (importlib), not with a
plain `import winreg` at module level, specifically so this file can
still be parsed and frozen by PyInstaller on a non-Windows machine for
smoke-testing the rest of this script's logic -- winreg itself doesn't
exist outside Windows, so a literal top-level import would make
PyInstaller's static analysis fail trying to locate it when building
anywhere else. The actual production build only ever runs on Windows
(see build_exe.bat), where winreg is a normal part of the standard
library and this works exactly like a plain `import winreg` would.
"""
from __future__ import annotations

import importlib
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

APP_NAME = "Pushkar Irrigation"
APP_EXE_NAME = "PushkarIrrigation.exe"
ICON_NAME = "pushkar.ico"
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\PushkarIrrigation"


def _base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS"))
    return Path(__file__).resolve().parent


def _install_dir() -> Path:
    root = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
    return root / "Programs" / "PushkarIrrigation"


def _start_menu_dir() -> Path:
    return Path(os.environ.get("APPDATA", str(Path.home()))) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / APP_NAME


def _desktop_dir() -> Path:
    return Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop"


def _create_shortcut(link_path: Path, target: Path, icon: Path, workdir: Path) -> None:
    # The classic, dependency-free way to make a .lnk from Python: hand a
    # tiny VBScript to the Windows Script Host (cscript.exe, built into
    # every Windows install) rather than pulling in pywin32 just for
    # this. WScript.Shell's CreateShortcut/Save do the actual .lnk work.
    link_path.parent.mkdir(parents=True, exist_ok=True)
    vbs = (
        'Set oWS = WScript.CreateObject("WScript.Shell")\n'
        f'Set oLink = oWS.CreateShortcut("{link_path}")\n'
        f'oLink.TargetPath = "{target}"\n'
        f'oLink.WorkingDirectory = "{workdir}"\n'
        f'oLink.IconLocation = "{icon}"\n'
        "oLink.Save\n"
    )
    fd, vbs_path = tempfile.mkstemp(suffix=".vbs")
    try:
        with os.fdopen(fd, "w") as f:
            f.write(vbs)
        subprocess.run(["cscript", "//nologo", vbs_path], check=True)
    finally:
        os.unlink(vbs_path)


def _write_uninstall_registry(install_dir: Path, exe_path: Path, icon_path: Path) -> None:
    winreg = importlib.import_module("winreg")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as key:
        winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, APP_NAME)
        winreg.SetValueEx(key, "UninstallString", 0, winreg.REG_SZ, f'"{exe_path}" --uninstall')
        winreg.SetValueEx(key, "InstallLocation", 0, winreg.REG_SZ, str(install_dir))
        winreg.SetValueEx(key, "DisplayIcon", 0, winreg.REG_SZ, str(icon_path))
        winreg.SetValueEx(key, "Publisher", 0, winreg.REG_SZ, APP_NAME)
        winreg.SetValueEx(key, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(key, "NoRepair", 0, winreg.REG_DWORD, 1)


def main() -> None:
    if sys.platform != "win32":
        print("This installer is for Windows only.")
        return

    print(f"{APP_NAME} - Setup")
    print("=" * 44)
    print()

    base = _base_dir()
    bundled_exe = base / APP_EXE_NAME
    bundled_icon = base / ICON_NAME
    if not bundled_exe.is_file():
        print("[ERROR] The app payload wasn't found inside this installer.")
        print(f"        Expected: {bundled_exe}")
        print()
        print("This window will close in 15 seconds.")
        time.sleep(15)
        return

    install_dir = _install_dir()
    print(f"Installing to: {install_dir}")
    install_dir.mkdir(parents=True, exist_ok=True)

    dest_exe = install_dir / APP_EXE_NAME
    dest_icon = install_dir / ICON_NAME
    print("Copying files...")
    shutil.copy2(bundled_exe, dest_exe)
    shutil.copy2(bundled_icon, dest_icon)

    print("Creating shortcuts...")
    start_menu_link = _start_menu_dir() / f"{APP_NAME}.lnk"
    desktop_link = _desktop_dir() / f"{APP_NAME}.lnk"
    _create_shortcut(start_menu_link, dest_exe, dest_icon, install_dir)
    _create_shortcut(desktop_link, dest_exe, dest_icon, install_dir)

    print("Registering with Apps & Features...")
    try:
        _write_uninstall_registry(install_dir, dest_exe, dest_icon)
    except Exception as exc:  # registry access can fail under odd policies
        print(f"  (skipped -- {exc}; the app itself still works fine)")

    print()
    print("Done. Pushkar Irrigation has been installed.")
    print(f"  Start Menu: {start_menu_link}")
    print(f"  Desktop:    {desktop_link}")
    print()
    print("To uninstall later: Settings -> Apps -> Pushkar Irrigation -> Uninstall.")
    print()
    print("Opening Pushkar Irrigation now...")

    # No "Launch it now? [Y/n]" prompt: a console window silently waiting
    # for a keypress looks identical to a frozen/stuck install to anyone
    # who doesn't know to type into it -- installation is already fully
    # done by this point regardless, so just launch it and let the window
    # close on its own a moment later instead of blocking on input.
    #
    # This installer is itself a PyInstaller --onefile bootloader process,
    # which Windows can place in its own job object for temp-extraction
    # cleanup. A plain Popen() leaves the launched app in that same job by
    # default, so the instant this installer exits (a few lines below),
    # Windows tears down the app right along with it -- it gets far enough
    # to pass its own health check and open the browser window, then dies
    # under it a moment later. DETACHED_PROCESS + CREATE_NEW_PROCESS_GROUP
    # give it its own console/process group, and CREATE_BREAKAWAY_FROM_JOB
    # is the specific flag that excuses it from the installer's job entirely
    # -- without all three, the app's lifetime stays wrongly tied to this
    # installer's few remaining seconds of life instead of running
    # independently, same as any other launched desktop app.
    creationflags = (
        getattr(subprocess, "DETACHED_PROCESS", 0)
        | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        | getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0)
    )
    try:
        subprocess.Popen([str(dest_exe)], creationflags=creationflags, close_fds=True)
    except OSError as exc:
        print(f"  (couldn't auto-launch -- {exc}; use the new Desktop/Start Menu shortcut instead)")
    time.sleep(4)


if __name__ == "__main__":
    main()
