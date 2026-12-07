"""Entry point for the standalone Windows installer (see build_exe.bat).

Frozen into Pushkar-Irrigation-Setup.exe by PyInstaller, with the
already-built PushkarIrrigation.exe and installer/pushkar.ico embedded
inside it as bundled data (--add-binary in build_exe.bat). Running it
copies both to a per-user install folder, creates Start Menu/Desktop
shortcuts, and registers a real uninstaller -- a normal Windows install
experience with no separate installer-building tool (NSIS, Inno Setup,
...) needed at all: this script IS the installer, the same way
desktop_app.py IS the app.

A small Tkinter window drives this instead of console print()s -- built
with --windowed (see build_exe.bat), so there's no black terminal box at
any point, which is what a shop owner expects from "run the installer"
on Windows. Tkinter ships with the standard python.org Windows build
PyInstaller runs under, so this adds no new dependency.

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
from pathlib import Path
from typing import Callable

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


def launch_detached(exe_path: Path) -> None:
    # This installer is itself a PyInstaller --onefile bootloader process,
    # which Windows can place in its own job object for temp-extraction
    # cleanup. A plain Popen() leaves the launched app in that same job by
    # default, so the instant this installer exits, Windows tears the app
    # down right along with it. DETACHED_PROCESS + CREATE_NEW_PROCESS_GROUP
    # give it its own console/process group, and CREATE_BREAKAWAY_FROM_JOB
    # is the specific flag that excuses it from the installer's job
    # entirely -- without all three, the app's lifetime stays wrongly tied
    # to this installer's own, instead of running independently like any
    # other launched desktop app.
    creationflags = (
        getattr(subprocess, "DETACHED_PROCESS", 0)
        | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        | getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0)
    )
    subprocess.Popen([str(exe_path)], creationflags=creationflags, close_fds=True)


def run_install(set_status: Callable[[str], None]) -> Path:
    """The actual install steps, reporting progress through set_status --
    exactly what the old console version printed, just routed to a
    callback instead of stdout so the GUI below can show it. What
    installing means never changed, only how it's narrated."""
    base = _base_dir()
    bundled_exe = base / APP_EXE_NAME
    bundled_icon = base / ICON_NAME
    if not bundled_exe.is_file():
        raise RuntimeError(f"The app payload wasn't found inside this installer.\n\nExpected: {bundled_exe}")

    install_dir = _install_dir()
    set_status(f"Installing to:\n{install_dir}")
    install_dir.mkdir(parents=True, exist_ok=True)

    dest_exe = install_dir / APP_EXE_NAME
    dest_icon = install_dir / ICON_NAME
    set_status("Copying files...")
    shutil.copy2(bundled_exe, dest_exe)
    shutil.copy2(bundled_icon, dest_icon)

    set_status("Creating shortcuts...")
    _create_shortcut(_start_menu_dir() / f"{APP_NAME}.lnk", dest_exe, dest_icon, install_dir)
    _create_shortcut(_desktop_dir() / f"{APP_NAME}.lnk", dest_exe, dest_icon, install_dir)

    set_status("Registering with Apps & Features...")
    try:
        _write_uninstall_registry(install_dir, dest_exe, dest_icon)
    except Exception:
        pass  # registry access can fail under odd policies -- the app itself still works fine

    return dest_exe


def _show_fatal_error(message: str) -> None:
    # Built --windowed with no console at all, so if Tkinter itself can't
    # even start (a bundled Tcl/Tk DLL missing or failing to load is the
    # realistic way that happens), there's otherwise nowhere for the error
    # to go -- a real Win32 message box is the only way the shop owner
    # ever learns setup failed, instead of double-clicking the installer
    # and watching nothing happen. MB_OK | MB_ICONERROR = 0x10.
    try:
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, message, APP_NAME, 0x10)
    except Exception:
        pass


def main() -> None:
    if sys.platform != "win32":
        print("This installer is for Windows only.")
        return

    try:
        import tkinter as tk
        from tkinter import messagebox, ttk

        root = tk.Tk()
    except Exception as exc:
        _show_fatal_error(f"{APP_NAME} setup couldn't start ({exc}).")
        return
    root.title(f"{APP_NAME} - Setup")
    root.resizable(False, False)
    root.geometry("420x190")
    try:
        root.iconbitmap(str(_base_dir() / ICON_NAME))
    except Exception:
        pass  # a missing/unreadable icon file is cosmetic only -- never worth failing setup over

    frame = tk.Frame(root, padx=24, pady=20)
    frame.pack(fill="both", expand=True)
    tk.Label(frame, text=f"{APP_NAME} - Setup", font=("Segoe UI", 13, "bold")).pack(anchor="w")

    status_var = tk.StringVar(value="Preparing...")
    tk.Label(frame, textvariable=status_var, justify="left", anchor="w", wraplength=370).pack(
        fill="x", pady=(14, 10)
    )

    progress = ttk.Progressbar(frame, mode="indeterminate", length=370)
    progress.pack(fill="x")
    progress.start(12)

    def set_status(text: str) -> None:
        status_var.set(text)
        root.update_idletasks()

    def do_install() -> None:
        try:
            dest_exe = run_install(set_status)
        except Exception as exc:
            progress.stop()
            messagebox.showerror(APP_NAME, str(exc))
            root.destroy()
            return

        progress.stop()
        progress.pack_forget()
        set_status("Done. Pushkar Irrigation has been installed.\n\nOpening it now...")
        try:
            launch_detached(dest_exe)
        except OSError as exc:
            messagebox.showwarning(
                APP_NAME,
                f"Installed, but couldn't open it automatically ({exc}).\n"
                "Use the new Desktop or Start Menu shortcut instead.",
            )
        # No "Finish" button to click: installation is already fully done
        # by this point regardless, and a button sitting unclicked looks
        # identical to a frozen/stuck install to anyone who doesn't know
        # to click it -- auto-closing is the same philosophy the old
        # console version used its own fixed delay for.
        root.after(1800, root.destroy)

    # A short delay before starting lets the window actually paint itself
    # first -- without it, the (very fast) install work can finish and
    # start tearing the window down before Windows has drawn it even once.
    root.after(150, do_install)
    root.mainloop()


if __name__ == "__main__":
    main()
