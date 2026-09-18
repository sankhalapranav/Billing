"""Entry point for the standalone desktop build (see build_exe.bat).

Not used by the normal dev workflow (run_windows.bat / run_desktop.bat,
`uvicorn app.main:app`) -- those already work without this. This exists
so PyInstaller has a single script that, once frozen into an .exe, needs
no Python or Node installed on the machine that runs it: it sets up the
per-user data directory, seeds/migrates the database, serves the (already
built and bundled) frontend + API on one local port, and opens it in its
own window.

Order matters here: PUSHKAR_DB_PATH / PUSHKAR_FRONTEND_DIST must be set
*before* `app.db` / `app.main` are imported, since both read them as
module-level constants at import time.
"""
from __future__ import annotations

import os
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path


def _base_dir() -> Path:
    # PyInstaller extracts a --onefile build's bundled data to a temp
    # directory and exposes it as sys._MEIPASS; unfrozen, this file's own
    # directory (backend/) plays the same role.
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS"))
    return Path(__file__).resolve().parent


def _data_dir() -> Path:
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


def _wait_until_up(port: int, timeout_s: float = 30.0) -> bool:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            if probe.connect_ex(("127.0.0.1", port)) == 0:
                return True
        time.sleep(0.25)
    return False


def _open_app_window(url: str) -> None:
    # A plain webbrowser.open() always works but opens a normal tab with
    # an address bar. Chromium's --app= flag opens a window with no
    # address bar/tabs instead, which is what makes this look and behave
    # like a real desktop app -- used when Edge or Chrome can be found at
    # their usual install locations, falling back to the default browser
    # otherwise.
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
                subprocess.Popen([str(exe), f"--app={url}", "--window-size=1400,900"])
                return
    webbrowser.open(url)


def main() -> None:
    print("Pushkar Irrigation - starting...")
    print(f"Data folder: {DATA_DIR}")

    seed_run()

    port = _free_port()
    url = f"http://127.0.0.1:{port}/"

    server_thread = threading.Thread(
        target=lambda: uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning"),
        daemon=True,
    )
    server_thread.start()

    if not _wait_until_up(port):
        print("[ERROR] The server did not start in time.")
        input("Press Enter to exit...")
        return

    _open_app_window(url)

    print(f"Pushkar Irrigation is running at {url}")
    print("Close this window to stop the app.")
    try:
        while server_thread.is_alive():
            time.sleep(1)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
