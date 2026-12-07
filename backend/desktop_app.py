"""Entry point for the standalone desktop build (see build_exe.bat).

Not used by the normal dev workflow (run_windows.bat / run_desktop.bat,
`uvicorn app.main:app`) -- those already work without this. This exists
so PyInstaller has a single script that, once frozen into an .exe, needs
no Python or Node installed on the machine that runs it: it sets up the
per-user data directory, seeds/migrates the database, serves the (already
built and bundled) frontend + API on one local port, and opens it in its
own window.

Order matters here: PUSHKAR_DB_PATH / PUSHKAR_FRONTEND_DIST /
PUSHKAR_UPLOAD_DIR must be set *before* `app.db` / `app.main` are
imported, since all three are read as module-level constants at import
time.
"""
from __future__ import annotations

import importlib
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path


def _base_dir() -> Path:
    # PyInstaller extracts a --onefile build's bundled data to a temp
    # directory and exposes it as sys._MEIPASS; unfrozen, this file's own
    # directory (backend/) plays the same role.
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS"))
    return Path(__file__).resolve().parent


DATA_LOCATION_CONFIG_NAME = "data_location.txt"


def _configured_data_dir() -> Path | None:
    # The installer's "where should data be saved" page (setup_app.py)
    # writes this file next to the installed .exe when the shop picks
    # somewhere other than the default -- read here so a custom choice
    # actually takes effect on every later launch, not just the first
    # one. Not present for a portable/unfrozen run, or an install that
    # kept the default location (nothing to override in that case).
    if not getattr(sys, "frozen", False):
        return None
    config_path = Path(sys.executable).resolve().parent / DATA_LOCATION_CONFIG_NAME
    if not config_path.is_file():
        return None
    try:
        chosen = config_path.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return Path(chosen) if chosen else None


def _data_dir() -> Path:
    configured = _configured_data_dir()
    if configured:
        configured.mkdir(parents=True, exist_ok=True)
        return configured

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

os.environ.setdefault("PUSHKAR_DB_PATH", str(DATA_DIR / "pushkar.db"))
os.environ.setdefault("PUSHKAR_FRONTEND_DIST", str(BASE_DIR / "frontend_dist"))
# Without this, every router that saves an upload (farmer documents,
# 7/12 PDFs, presanction letters, the shop logo) falls back to a
# Path(__file__)-relative default that resolves inside PyInstaller's
# per-launch temp extraction folder in this frozen build -- wiped on
# every restart, silently losing every uploaded file while the DB row
# pointing at it survives. See app/db.py's own UPLOAD_DIR comment.
os.environ.setdefault("PUSHKAR_UPLOAD_DIR", str(DATA_DIR / "uploads"))

sys.path.insert(0, str(BASE_DIR))

import uvicorn  # noqa: E402

from app.main import app  # noqa: E402
from app.seed import run as seed_run  # noqa: E402


def _free_port(preferred: int = 8000) -> int:
    for port in (preferred, *range(8001, 8021)):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            if probe.connect_ex(("127.0.0.1", port)) != 0:
                return port
    raise RuntimeError("No free local port found in 8000-8020")


def _wait_until_up(port: int, timeout_s: float = 60.0) -> bool:
    # A raw TCP connect (the previous check here) only proves uvicorn's
    # listening socket is bound -- which happens *before* FastAPI's own
    # lifespan startup (app/main.py's `create_all` + migrations) has run.
    # If that startup work raises for any reason (a locked/still-being-
    # scanned database file, a slow first-run migration, anything),
    # uvicorn tears the whole server down and closes that socket again --
    # but a plain TCP check can already have returned True in the window
    # before that happens, so the app opens a browser window pointing at
    # a port that's *about* to stop accepting connections, landing on the
    # browser's own "refused to connect" page with nothing in between to
    # explain why. Hitting the real /api/health endpoint instead only
    # succeeds once a request has actually been served end to end,
    # closing that whole race -- if startup fails, this keeps retrying
    # (getting connection-refused/reset itself) until it correctly times
    # out instead of falsely reporting "up".
    deadline = time.monotonic() + timeout_s
    url = f"http://127.0.0.1:{port}/api/health"
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                if resp.status == 200:
                    return True
        except (urllib.error.URLError, OSError, TimeoutError):
            pass
        time.sleep(0.25)
    return False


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


def _show_fatal_error(message: str) -> None:
    # The console is hidden and stdout/stderr already redirected to the
    # log file by the time this can fire, so printing the error gets it
    # nowhere visible -- a real dialog box is the only way the shop owner
    # ever finds out startup failed at all, instead of double-clicking
    # the icon and seeing nothing happen (or a bare browser "refused to
    # connect" page with no explanation). MB_OK | MB_ICONERROR = 0x10.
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
    # surface that as an error -- "Also delete your saved data" would
    # just quietly not fully happen. Clear both out of the way first.
    # Excludes this process's own PID, since it's a PushkarIrrigation.exe
    # too (running with --uninstall).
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
    # flashes the same bare black terminal box the installer itself used
    # to. A small Tkinter dialog drives the one real decision (delete
    # saved data or not) instead of a console y/n prompt.
    _hide_console()

    if sys.platform != "win32":
        print("Uninstall is only meaningful on Windows.")
        return

    import tkinter as tk
    from tkinter import messagebox

    root = tk.Tk()
    root.withdraw()  # only the message boxes below are shown, no main window of our own

    delete_data = messagebox.askyesno(
        "Pushkar Irrigation - Uninstall",
        "Also delete your saved data (farmers, quotations, invoices, registers)?\n\n"
        "Choose No to keep it -- it stays at:\n"
        f"{DATA_DIR}",
        icon="warning",
    )

    _kill_running_app_and_browser()

    try:
        winreg = importlib.import_module("winreg")
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\PushkarIrrigation"
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key_path)
    except Exception:
        pass

    start_menu_dir = (
        Path(os.environ.get("APPDATA", str(Path.home())))
        / "Microsoft"
        / "Windows"
        / "Start Menu"
        / "Programs"
        / "Pushkar Irrigation"
    )
    shutil.rmtree(start_menu_dir, ignore_errors=True)

    desktop_link = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop" / "Pushkar Irrigation.lnk"
    desktop_link.unlink(missing_ok=True)

    # This very .exe is running from inside the install directory, so it
    # can't delete that directory (or itself) while still executing. Hand
    # the actual deletion to a short-lived detached cmd that waits for
    # this process to exit first, the standard workaround for a
    # self-deleting Windows program.
    install_dir = Path(sys.executable).resolve().parent
    deferred = f'timeout /t 2 /nobreak >nul & rmdir /s /q "{install_dir}"'
    if delete_data:
        deferred += f' & rmdir /s /q "{DATA_DIR}"'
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

    print(f"\n--- Pushkar Irrigation starting: {time.strftime('%Y-%m-%d %H:%M:%S')} ---")
    print(f"Data folder: {DATA_DIR}")

    seed_run()

    port = _free_port()
    url = f"http://127.0.0.1:{port}/"
    # Read back by GET /api/settings/connection-info -- the app itself has
    # no other way to know which port _free_port() actually landed on.
    os.environ["PUSHKAR_ACTIVE_PORT"] = str(port)

    server_thread = threading.Thread(
        # 0.0.0.0, not 127.0.0.1: this is also what the Android companion
        # app connects to over the shop's WiFi (see app/routers/settings.py
        # connection_info and README "Phone app" section) -- every /api/
        # request still requires a valid login/session regardless of which
        # address it arrived on, so this doesn't weaken that, it just lets
        # a request from elsewhere on the LAN reach the login check at all.
        target=lambda: uvicorn.run(app, host="0.0.0.0", port=port, log_level="warning"),
        daemon=True,
    )
    server_thread.start()

    if not _wait_until_up(port):
        print("[ERROR] The server did not start in time.")
        _show_fatal_error(
            "Pushkar Irrigation couldn't start.\n\n"
            f"Details were written to:\n{DATA_DIR / 'app.log'}\n\n"
            "Common causes: another security program blocking the app the "
            "first time it runs, or a previous copy of Pushkar Irrigation "
            "still running in the background (check Task Manager)."
        )
        return

    browser_proc = _open_app_window(url)
    print(f"Pushkar Irrigation is running at {url}")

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
    # doesn't hand back a process to wait on. There's no window-close
    # signal to quit on in this case -- keep running (server threads are
    # daemons) until the process is ended some other way (Task Manager).
    print("No trackable browser window (Edge/Chrome not found at the usual")
    print("install locations) -- can't auto-quit when a window closes.")
    print("End this from Task Manager (PushkarIrrigation.exe) if needed.")
    try:
        while server_thread.is_alive():
            time.sleep(1)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
