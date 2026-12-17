"""Entry point for the standalone desktop build (see build_exe.bat).

Pushkar Irrigation's data now lives in one shared cloud database (see
Dockerfile/render.yaml) so the desktop app and the Android app both stay
in sync -- this script is no longer a local server at all, just a thin,
branded launcher: it opens the system browser pointed straight at the
deployed app (CLOUD_URL below), in its own window with no address bar,
the same "looks like a real desktop app" experience as before. The
backend being hit over the internet rather than on 127.0.0.1 is
invisible to it: the browser just loads a normal web page there, with
its own ordinary session cookie, exactly like any other website.

Not used by the normal dev workflow (run_windows.bat / run_desktop.bat,
`uvicorn app.main:app`) -- those run the backend locally against a local
SQLite file for working on the app's own code, unrelated to this.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

# The one shared cloud backend both this app and the Android app talk to
# (see render.yaml / app/api/serverConfig.ts's own copy of this URL for
# the Android side). If this project is ever redeployed to a different
# Render URL, update this constant and ship a new build -- there's no
# per-install configuration for it, deliberately: a single shop's own
# install has no reason to ever ask "which server", only "is there one".
CLOUD_URL = "https://pushkar-irrigation-5cgv.onrender.com/"

# This launcher's own version -- NOT the app's version (app/version.py's
# APP_VERSION, shown inside the web app itself once it loads, since that's
# cloud-served and always current). This one only changes when
# desktop_app.py's own code changes, which should be rare: it has nothing
# left to do but open a browser window at CLOUD_URL, so most future
# improvements belong in the cloud-served app, not here. Passed through as
# a query param so the already-cloud-served About panel (Settings.tsx) can
# show which generation of launcher is running without this file needing
# any UI of its own.
LAUNCHER_VERSION = "2.0.0"


def _base_dir() -> Path:
    # PyInstaller extracts a --onefile build's bundled data to a temp
    # directory and exposes it as sys._MEIPASS; unfrozen, this file's own
    # directory (backend/) plays the same role. Only used below for the
    # bundled icon's own path (installer/pushkar.ico, see build_exe.bat).
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS"))
    return Path(__file__).resolve().parent


def _data_dir() -> Path:
    # Nothing but this launcher's own log file and the throwaway browser
    # profile (--user-data-dir below) live here now -- no application
    # data at all, that's all in the cloud database. Not user-configurable
    # (the installer's old "choose where to save your data" page is gone
    # along with it) since there's nothing meaningful left to relocate.
    if sys.platform == "win32":
        root = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
    elif sys.platform == "darwin":
        root = Path.home() / "Library" / "Application Support"
    else:
        root = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share"))
    data_dir = root / "PushkarIrrigation"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


BASE_DIR = _base_dir()
DATA_DIR = _data_dir()


def _hide_console() -> None:
    # Built with a console subsystem (not --windowed -- see build_exe.bat's
    # comment on why), so there's always somewhere for stdout to go and no
    # risk of the "windowed mode + print() crashes on some setups" gotcha
    # that PyInstaller GUI apps can hit -- but a visible black command-
    # prompt window is exactly the "not user-friendly, looks like a dev
    # tool" complaint this exists to fix, so hide that window immediately
    # once it's no longer needed for visible startup errors. Everything
    # printed after this still exists (log file, below), just not on
    # screen. Windows-only; silently does nothing elsewhere.
    if sys.platform != "win32":
        return
    try:
        import ctypes

        hwnd = ctypes.windll.kernel32.GetConsoleWindow()
        if hwnd:
            ctypes.windll.user32.ShowWindow(hwnd, 0)  # SW_HIDE
    except Exception:
        pass


def _open_app_window(url: str) -> subprocess.Popen | None:
    # A plain webbrowser.open() always works but opens a normal tab with
    # an address bar. Chromium's --app= flag opens a window with no
    # address bar/tabs instead, which is what makes this look and behave
    # like a real desktop app -- used when Edge or Chrome can be found at
    # their usual install locations, falling back to the default browser
    # otherwise. Returns the launched process (so the caller can treat
    # closing that specific window as "quit the app") when one exists.
    if sys.platform == "win32":
        program_files = os.environ.get("PROGRAMFILES", r"C:\Program Files")
        program_files_x86 = os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")
        candidates = [
            Path(program_files_x86) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
            Path(program_files) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
            Path(program_files) / "Google" / "Chrome" / "Application" / "chrome.exe",
            Path(program_files_x86) / "Google" / "Chrome" / "Application" / "chrome.exe",
        ]
        for exe in candidates:
            if exe.is_file():
                # --user-data-dir isolates this into its own dedicated
                # browser process tree. Without it, if the user already
                # has Edge/Chrome open for normal browsing, --app= can
                # just hand the new window to that already-running
                # process and our own Popen exits almost immediately --
                # which would make the "wait for this process, then quit"
                # logic below quit the whole app right after opening it,
                # while the window the user actually sees stays open
                # under a different, untracked process.
                profile_dir = DATA_DIR / "browser-profile"
                return subprocess.Popen(
                    [str(exe), f"--app={url}", "--window-size=1400,900", f"--user-data-dir={profile_dir}"]
                )
    webbrowser.open(url)
    return None


def _shell_folder(name: str, fallback: Path) -> Path:
    # See setup_app.py's own copy of this (duplicated rather than shared,
    # since each is frozen as its own independent PyInstaller --onefile
    # .exe) for the full story: %USERPROFILE%\Desktop is wrong whenever
    # OneDrive's "Known Folder Move" has redirected it elsewhere (the
    # default on most Windows 11 PCs set up with a Microsoft account) --
    # this registry value is what Explorer itself actually uses, so
    # uninstall removes the shortcut from wherever it really is.
    try:
        import importlib

        winreg = importlib.import_module("winreg")
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders",
        ) as key:
            raw, _ = winreg.QueryValueEx(key, name)
        # ntpath specifically -- see setup_app.py's own copy of this for why
        # (os.path.expandvars silently no-ops on Windows' %VAR% syntax when
        # run on a non-Windows host).
        import ntpath

        expanded = ntpath.expandvars(raw)
        if expanded:
            return Path(expanded)
    except Exception:
        pass
    return fallback


def _cloud_is_awake(url: str) -> bool:
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/api/health", timeout=4) as resp:
            return resp.status == 200
    except Exception:
        return False


def _wait_for_cloud_to_wake(url: str, timeout: float = 90.0) -> bool:
    # Render's free plan spins the backend down after a period with no
    # traffic -- the first open of the day commonly needs 30-60s to cold-
    # start it back up, during which Render itself serves its own
    # branded "waking up" page for any request, ours included. Opening
    # the browser window straight at CLOUD_URL during that window means
    # the shop owner's first sight of "their app" is someone else's
    # splash screen instead of the login page. Polling here first, with
    # a small branded window of our own to wait in, means the window
    # that finally opens always lands straight on the real login screen.
    # Skipped near-instantly on every other open, since only the one
    # that actually wakes the instance ever needs this.
    if _cloud_is_awake(url):
        return True

    try:
        import tkinter as tk
        from tkinter import ttk
    except Exception:
        return True  # no Tkinter available for some reason -- fail open, not closed

    awake = False
    try:
        root = tk.Tk()
        root.title("Pushkar Irrigation")
        root.resizable(False, False)
        root.attributes("-topmost", True)
        width, height = 360, 160
        root.update_idletasks()
        screen_w, screen_h = root.winfo_screenwidth(), root.winfo_screenheight()
        root.geometry(f"{width}x{height}+{(screen_w - width) // 2}+{(screen_h - height) // 2}")

        tk.Label(root, text="Pushkar Irrigation", font=("Segoe UI", 13, "bold")).pack(pady=(24, 6))
        tk.Label(
            root,
            text="Starting up ... this can take under a\nminute the first time today.",
            font=("Segoe UI", 9),
            justify="center",
        ).pack()
        bar = ttk.Progressbar(root, mode="indeterminate", length=240)
        bar.pack(pady=18)
        bar.start(12)

        ready = threading.Event()
        result: list[bool] = []

        def _poll() -> None:
            deadline = time.time() + timeout
            woke = False
            while time.time() < deadline and not ready.is_set():
                if _cloud_is_awake(url):
                    woke = True
                    break
                time.sleep(2)
            result.append(woke)
            ready.set()

        threading.Thread(target=_poll, daemon=True).start()

        def _check() -> None:
            if ready.is_set():
                bar.stop()  # cancels its internal after()-driven animation first, or it fires once post-destroy
                root.destroy()
            else:
                root.after(200, _check)

        root.after(200, _check)
        root.mainloop()
        awake = bool(result and result[0])
    except Exception as exc:
        print(f"[WARN] Startup splash failed, continuing without it: {exc!r}")
        awake = True  # fail open: don't block opening the app over a UI glitch
    return awake


def _show_fatal_error(message: str) -> None:
    # The console is hidden and stdout/stderr already redirected to the
    # log file by the time this can fire, so printing the error gets it
    # nowhere visible -- a real dialog box is the only way the shop owner
    # ever finds out something failed, instead of double-clicking the
    # icon and seeing nothing happen. MB_OK | MB_ICONERROR = 0x10.
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.user32.MessageBoxW(None, message, "Pushkar Irrigation", 0x10)
            return
        except Exception:
            pass
    print(message)


def _redirect_output_to_log_file() -> None:
    # Console is hidden right after this (see _hide_console) -- nothing
    # printed would be visible anyway, so send it somewhere a shop owner
    # (or support) can actually open later if something goes wrong,
    # instead of just discarding it.
    log_path = DATA_DIR / "app.log"
    try:
        log_file = open(log_path, "a", buffering=1, encoding="utf-8")
        sys.stdout = log_file
        sys.stderr = log_file
    except OSError:
        pass


def _kill_running_app_and_browser() -> None:
    # If the app (or the Edge/Chrome window it opened) is still running
    # when the user uninstalls, the deferred rmdir below can silently
    # leave files behind: Windows keeps the exe and the browser-profile
    # cache files locked by those processes, and `rmdir /s /q` doesn't
    # surface that as an error. Clear both out of the way first. Excludes
    # this process's own PID, since it's a PushkarIrrigation.exe too
    # (running with --uninstall).
    this_pid = os.getpid()
    try:
        result = subprocess.run(
            ["tasklist", "/fi", "imagename eq PushkarIrrigation.exe", "/fo", "csv", "/nh"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        for line in result.stdout.splitlines():
            parts = [p.strip('"') for p in line.split(",")]
            if len(parts) >= 2 and parts[1].isdigit() and int(parts[1]) != this_pid:
                subprocess.run(["taskkill", "/F", "/PID", parts[1]], capture_output=True, timeout=5)
    except Exception:
        pass

    # Only the Edge/Chrome instance opened with --user-data-dir pointing
    # at our own profile folder -- never a blanket kill of msedge.exe,
    # which would also close the user's unrelated, ordinary browsing.
    profile_dir = str(DATA_DIR / "browser-profile")
    try:
        ps_cmd = (
            "Get-CimInstance Win32_Process | "
            f"Where-Object {{ $_.CommandLine -like '*{profile_dir}*' }} | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
        )
        subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], capture_output=True, timeout=10)
    except Exception:
        pass

    time.sleep(1)  # give Windows a moment to actually release the file handles


def _uninstall() -> None:
    # Called as `PushkarIrrigation.exe --uninstall`, the UninstallString
    # setup_app.py wrote to the registry -- this .exe is its own
    # uninstaller, rather than shipping a second binary just for that.
    #
    # This .exe is still built as a console-subsystem app (see
    # _hide_console()'s own comment on the daily-use path above), so
    # Windows briefly allocates a console for it regardless -- hidden
    # immediately here too, before anything is shown, so this path never
    # flashes a bare black terminal box. A small Tkinter dialog drives
    # this instead of a console y/n prompt.
    _hide_console()

    if sys.platform != "win32":
        print("Uninstall is only meaningful on Windows.")
        return

    import tkinter as tk
    from tkinter import messagebox

    root = tk.Tk()
    root.withdraw()  # only the message boxes below are shown, no main window of our own

    # No "also delete your data?" choice any more -- there's no real data
    # here to decide about, just this launcher and its disposable browser
    # cache. Your actual farmers/quotations/stock live in the cloud and
    # are entirely unaffected by uninstalling this.
    proceed = messagebox.askyesno(
        "Pushkar Irrigation - Uninstall",
        "Remove Pushkar Irrigation from this computer?\n\n"
        "Your farmers, quotations, invoices and stock are stored online, "
        "not on this computer, so they're unaffected -- you can keep using "
        "them from any other device, or reinstall here later.",
        icon="warning",
    )
    if not proceed:
        root.destroy()
        return

    _kill_running_app_and_browser()

    try:
        import importlib

        winreg = importlib.import_module("winreg")
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\PushkarIrrigation"
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key_path)
    except Exception:
        pass

    start_menu_dir = _shell_folder(
        "Programs",
        Path(os.environ.get("APPDATA", str(Path.home()))) / "Microsoft" / "Windows" / "Start Menu" / "Programs",
    ) / "Pushkar Irrigation"
    shutil.rmtree(start_menu_dir, ignore_errors=True)

    desktop_dir = _shell_folder("Desktop", Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop")
    (desktop_dir / "Pushkar Irrigation.lnk").unlink(missing_ok=True)

    # This very .exe is running from inside the install directory, so it
    # can't delete that directory (or itself) while still executing. Hand
    # the actual deletion to a short-lived detached cmd that waits for
    # this process to exit first, the standard workaround for a
    # self-deleting Windows program. Always also removes the local data
    # dir (just the log + disposable browser cache now, never real data).
    install_dir = Path(sys.executable).resolve().parent
    deferred = f'timeout /t 2 /nobreak >nul & rmdir /s /q "{install_dir}" & rmdir /s /q "{DATA_DIR}"'
    no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.Popen(["cmd", "/c", deferred], creationflags=no_window)

    messagebox.showinfo("Pushkar Irrigation - Uninstall", "Done. Pushkar Irrigation has been removed.")
    root.destroy()


def main() -> None:
    if "--uninstall" in sys.argv:
        _uninstall()
        return

    _redirect_output_to_log_file()
    _hide_console()

    print(f"\n--- Pushkar Irrigation starting: {time.strftime('%Y-%m-%d %H:%M:%S')} (launcher v{LAUNCHER_VERSION}) ---")

    if not _wait_for_cloud_to_wake(CLOUD_URL):
        # Distinct from the generic "couldn't open a browser window" error
        # below -- this is "the browser itself would have opened fine, but
        # there's nothing reachable to point it at", which used to open a
        # dead window anyway (whatever Render/the OS's own network-error
        # page looks like) instead of telling the shop owner what's
        # actually wrong and what to do about it.
        print(f"[ERROR] Cloud backend at {CLOUD_URL} never responded within the startup timeout.")
        _show_fatal_error(
            "Pushkar Irrigation couldn't reach the cloud server.\n\n"
            "Check this computer's internet connection and try again. "
            "If it keeps happening, contact support.\n\n"
            f"Details were written to:\n{DATA_DIR / 'app.log'}"
        )
        return

    # Carries this launcher's own version to the already-cloud-served About
    # panel (Settings.tsx) -- see LAUNCHER_VERSION's own comment above for
    # why that's a distinct number from the app version shown there too.
    open_url = f"{CLOUD_URL}?launcherVersion={LAUNCHER_VERSION}"
    print(f"Opening {open_url}")

    try:
        browser_proc = _open_app_window(open_url)
    except Exception as exc:
        print(f"[ERROR] Couldn't open a browser window: {exc!r}")
        _show_fatal_error(
            f"Pushkar Irrigation couldn't open.\n\nDetails were written to:\n{DATA_DIR / 'app.log'}"
        )
        return

    if browser_proc is not None:
        # The common case on a real Windows install (Edge is always
        # present on Windows 10/11): block until the app's own window is
        # closed, then quit the whole app with it -- closing the window
        # is the entire "how do I stop this" story, same as any other
        # desktop app, no console or tray icon needed.
        print("Waiting for the app window to close...")
        browser_proc.wait()
        print("App window closed -- exiting.")
        os._exit(0)

    # Fallback only: neither Edge nor Chrome was found at their usual
    # install locations, so webbrowser.open() was used instead, which
    # opens a normal tab in whatever the default browser is and hands
    # back no process to wait on. Nothing else for this launcher to do --
    # unlike the old local-server build, there's no background server to
    # keep alive, so it can just exit once the tab is open.
    print("No trackable browser window (Edge/Chrome not found at the usual")
    print("install locations) -- opened in your default browser instead.")


if __name__ == "__main__":
    main()
