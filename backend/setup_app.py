"""Entry point for the standalone Windows installer (see build_exe.bat).

Frozen into Pushkar-Irrigation-Setup.exe by PyInstaller, with the
already-built PushkarIrrigation.exe and installer/pushkar.ico embedded
inside it as bundled data (--add-binary in build_exe.bat). Running it
copies both to a per-user install folder, creates Start Menu/Desktop
shortcuts, and registers a real uninstaller -- a normal Windows install
experience with no separate installer-building tool (NSIS, Inno Setup,
...) needed at all: this script IS the installer, the same way
desktop_app.py IS the app.

A small Tkinter wizard drives this (Welcome -> Terms -> Data Location ->
Install -> Finish), built --windowed (see build_exe.bat) so there's no
console at any point. Tkinter ships with the standard python.org Windows
build PyInstaller runs under, so this adds no new dependency.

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
from typing import Callable

APP_NAME = "Pushkar Irrigation"
APP_EXE_NAME = "PushkarIrrigation.exe"
ICON_NAME = "pushkar.ico"
DATA_LOCATION_CONFIG_NAME = "data_location.txt"
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\PushkarIrrigation"

# Visual theme -- the same teal used for the header banner on printed
# Quotations/Invoices/Delivery Challans (see GST_ACCENT in
# app/services/print_templates.py), so the installer and the documents it
# leads to read as one product instead of two.
ACCENT_COLOR = "#0a6e52"
ACCENT_HOVER = "#0d8463"
ACCENT_DISABLED = "#9fb8b2"
BG_COLOR = "#f4f7f6"
TEXT_COLOR = "#1c2b28"
MUTED_COLOR = "#5b6f6b"
BORDER_COLOR = "#d8e2df"

# Temporary: pinpointing exactly which step --silent installs are stuck
# on in CI (symptom: Setup.exe still running 45s+ later, no
# PushkarIrrigation.exe process, files already copied -- so it's stuck
# somewhere *after* the copy but the exact line is unknown). A fixed,
# predictable path (not inside the per-user data dir, which isn't
# created yet this early) so CI's diagnostics step can print it
# regardless of how far this got. Remove once the real cause is found.
_DEBUG_LOG_PATH = Path(tempfile.gettempdir()) / "pushkar_setup_debug.log"


def _debug_log(message: str) -> None:
    try:
        with _DEBUG_LOG_PATH.open("a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%H:%M:%S')} {message}\n")
    except OSError:
        pass

TERMS_TEXT = """PUSHKAR IRRIGATION - TERMS OF USE

Please read before installing.

1. All data you enter (farmers, quotations, invoices, stock, payments,
   scheme filings) is stored only on this computer, in the folder you
   choose on the next screen. Nothing is uploaded or sent to any
   external server.

2. You are responsible for keeping your own backups of that data.
   Uninstalling with "also delete my saved data" selected removes it
   permanently.

3. This software is provided "as is", without warranty of any kind.
   Pushkar Irrigation is not liable for any loss or damage arising
   from its use.

4. Government forms, GST calculations, and subsidy rates are provided
   as a convenience to speed up paperwork. Always verify figures
   against the current official rules before relying on them for a
   real filing or payment.

Click "I accept the terms above" and Next to continue, or Cancel to
exit Setup without installing anything.
"""


def _base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS"))
    return Path(__file__).resolve().parent


def _install_dir() -> Path:
    root = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
    return root / "Programs" / "PushkarIrrigation"


def _default_data_dir() -> Path:
    # Mirrors desktop_app.py's own _data_dir() default exactly -- this is
    # what the app would pick on its own if the wizard's data-location
    # page is just clicked through without changing anything.
    root = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
    return root / "PushkarIrrigation"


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
    # is the specific flag that excuses it from that job entirely.
    #
    # CREATE_BREAKAWAY_FROM_JOB itself can fail outright with
    # ERROR_ACCESS_DENIED (confirmed in CI: GitHub Actions' own runner
    # wraps every step's processes in a job that doesn't permit
    # breakaway at all, so Popen() never even launches the child) -- a
    # job can simply refuse to allow it, which is a real possibility on
    # some real end-user machines too (an EDR/antivirus sandboxing the
    # process tree the same way), not only in CI. Falling back to a
    # plain detached launch when that happens means the app still gets
    # launched either way -- it just stays tied to whatever job already
    # refused breakaway, the same as before this fix existed, rather
    # than never launching at all.
    base_flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    breakaway_flag = getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0)
    try:
        _debug_log(f"launch_detached: Popen({exe_path}) with breakaway")
        proc = subprocess.Popen([str(exe_path)], creationflags=base_flags | breakaway_flag, close_fds=True)
    except OSError as exc:
        _debug_log(f"launch_detached: breakaway launch failed ({exc!r}), retrying without it")
        proc = subprocess.Popen([str(exe_path)], creationflags=base_flags, close_fds=True)
    _debug_log(f"launch_detached: Popen returned, pid={proc.pid}")


def _copy_with_retry(src: Path, dest: Path, attempts: int = 5, delay_s: float = 1.0) -> None:
    # A re-run of Setup while the previously installed app (or a
    # just-killed copy of it, e.g. in a test) still has dest_exe's file
    # handle open can hit a transient sharing violation -- Windows
    # releases it a moment after the process actually exits, not
    # necessarily the instant it's asked to. Retrying a few times beats
    # failing the whole install over a lock that's already gone within a
    # second or two.
    last_error: OSError | None = None
    for attempt in range(attempts):
        try:
            shutil.copy2(src, dest)
            return
        except OSError as exc:
            last_error = exc
            if attempt < attempts - 1:
                time.sleep(delay_s)
    raise RuntimeError(
        f"Couldn't replace {dest.name} -- it may still be in use by a running copy of {APP_NAME}.\n"
        "Close Pushkar Irrigation completely and run Setup again.\n\n"
        f"({last_error})"
    )


def run_install(data_dir: Path, set_status: Callable[[str], None]) -> Path:
    """The actual install steps, reporting progress through set_status.
    data_dir is whatever the wizard's Data Location page settled on
    (the default, or a folder the shop picked) -- written into the
    install folder as a small config file so PushkarIrrigation.exe can
    read it back on every later launch (see desktop_app.py's own
    _configured_data_dir())."""
    _debug_log("run_install: start")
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
    _debug_log("run_install: copying exe")
    _copy_with_retry(bundled_exe, dest_exe)
    _debug_log("run_install: copying icon")
    _copy_with_retry(bundled_icon, dest_icon)
    _debug_log("run_install: files copied")

    set_status(f"Preparing your data folder:\n{data_dir}")
    data_dir.mkdir(parents=True, exist_ok=True)
    # Only written when it differs from the app's own built-in default --
    # an install that just accepted the default leaves no config file at
    # all, so a future app update can still change that default sensibly
    # instead of a stale file pinning every install to today's default
    # forever.
    if data_dir.resolve() != _default_data_dir().resolve():
        (install_dir / DATA_LOCATION_CONFIG_NAME).write_text(str(data_dir), encoding="utf-8")
    _debug_log("run_install: data dir prepared")

    set_status("Creating shortcuts...")
    _debug_log("run_install: creating start menu shortcut")
    _create_shortcut(_start_menu_dir() / f"{APP_NAME}.lnk", dest_exe, dest_icon, install_dir)
    _debug_log("run_install: creating desktop shortcut")
    _create_shortcut(_desktop_dir() / f"{APP_NAME}.lnk", dest_exe, dest_icon, install_dir)
    _debug_log("run_install: shortcuts created")

    set_status("Registering with Apps & Features...")
    try:
        _write_uninstall_registry(install_dir, dest_exe, dest_icon)
        _debug_log("run_install: registry written")
    except Exception as exc:
        _debug_log(f"run_install: registry write failed (non-fatal): {exc!r}")

    _debug_log("run_install: done")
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


class Wizard:
    """A small, linear Welcome -> Terms -> Data Location -> Install ->
    Finish flow -- one Tkinter Frame per page, swapped in and out of the
    same window instead of five separate windows. Deliberately not a
    generic reusable wizard framework: this installer only ever has
    these five pages in this order, so a straightforward page-index list
    is clearer than an abstraction nothing else will reuse."""

    def __init__(self) -> None:
        import tkinter as tk

        self.tk = tk
        self.root = tk.Tk()
        self.root.title(f"{APP_NAME} - Setup")
        self.root.resizable(False, False)
        self.root.geometry("520x420")
        self.root.configure(bg=BG_COLOR)
        try:
            self.root.iconbitmap(str(_base_dir() / ICON_NAME))
        except Exception:
            pass  # a missing/unreadable icon file is cosmetic only

        from tkinter import ttk

        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")  # the only ttk theme that honors custom Progressbar colors on Windows
        except Exception:
            pass
        style.configure(
            "Accent.Horizontal.TProgressbar",
            troughcolor=BG_COLOR,
            background=ACCENT_COLOR,
            bordercolor=BG_COLOR,
            lightcolor=ACCENT_COLOR,
            darkcolor=ACCENT_COLOR,
        )

        self.data_dir = _default_data_dir()
        self.accepted_terms = tk.BooleanVar(value=False)
        self.launch_after = tk.BooleanVar(value=True)
        self.installed_exe: Path | None = None

        header = tk.Frame(self.root, bg=ACCENT_COLOR)
        header.pack(fill="x", side="top")
        header_inner = tk.Frame(header, bg=ACCENT_COLOR, padx=24, pady=14)
        header_inner.pack(fill="x")
        title_row = tk.Frame(header_inner, bg=ACCENT_COLOR)
        title_row.pack(anchor="w")
        tk.Label(title_row, text="\U0001F4A7", font=("Segoe UI Emoji", 16), bg=ACCENT_COLOR, fg="white").pack(
            side="left", padx=(0, 8)
        )
        tk.Label(title_row, text=APP_NAME, font=("Segoe UI", 14, "bold"), bg=ACCENT_COLOR, fg="white").pack(
            side="left"
        )
        tk.Label(header_inner, text="Setup Wizard", font=("Segoe UI", 9), bg=ACCENT_COLOR, fg="#d6ece4").pack(
            anchor="w", pady=(2, 0)
        )

        # Pack the fixed-height bottom strip (nav) BEFORE the expanding
        # body. Tkinter's pack() hands each widget space out of what's
        # left at the moment it's packed -- body.pack(expand=True) first
        # claims the entire window for itself, leaving nothing for nav
        # packed after it, which is exactly how the Back/Next/Cancel
        # buttons ended up invisible (squeezed to zero height) on every
        # page. Packing nav first carves out its strip up front.
        self.nav = tk.Frame(self.root, padx=24, pady=14, bg=BG_COLOR)
        self.nav.pack(fill="x", side="bottom")
        tk.Frame(self.root, height=1, bg=BORDER_COLOR).pack(fill="x", side="bottom")
        self.body = tk.Frame(self.root, padx=28, pady=22, bg=BG_COLOR)
        self.body.pack(fill="both", expand=True)

        self.pages = [self._welcome_page, self._terms_page, self._data_location_page, self._install_page, self._finish_page]
        self.page_index = 0
        self._render()

    def run(self) -> None:
        self.root.mainloop()

    # -- navigation plumbing --------------------------------------------------
    def _clear(self, frame) -> None:
        for child in frame.winfo_children():
            child.destroy()

    def _render(self) -> None:
        self._clear(self.body)
        self._clear(self.nav)
        self.pages[self.page_index]()

    def _nav_buttons(self, back=False, next_label="Next", next_enabled=True, on_next=None, cancel=True) -> None:
        # Packed in this order deliberately: each side="right" widget lands
        # just to the left of the previous one, so Next/Finish (packed
        # first) ends up rightmost -- the standard Windows wizard layout --
        # with Back, when present, just to its left.
        tk = self.tk
        if cancel:
            tk.Button(
                self.nav,
                text="Cancel",
                width=10,
                relief="flat",
                bg=BG_COLOR,
                fg=MUTED_COLOR,
                activebackground="#e6ecea",
                cursor="hand2",
                command=self.root.destroy,
            ).pack(side="left")
        next_btn = tk.Button(
            self.nav,
            text=next_label,
            width=12,
            relief="flat",
            bd=0,
            pady=4,
            font=("Segoe UI", 10, "bold"),
            bg=(ACCENT_COLOR if next_enabled else ACCENT_DISABLED),
            fg="white",
            disabledforeground="white",
            activebackground=ACCENT_HOVER,
            activeforeground="white",
            cursor=("hand2" if next_enabled else "arrow"),
            state=("normal" if next_enabled else "disabled"),
            command=(on_next or self._go_next),
        )
        next_btn.pack(side="right")
        if back:
            tk.Button(
                self.nav,
                text="< Back",
                width=10,
                relief="flat",
                bg=BG_COLOR,
                fg=TEXT_COLOR,
                activebackground="#e6ecea",
                cursor="hand2",
                command=self._go_back,
            ).pack(side="right", padx=(0, 10))

    def _go_next(self) -> None:
        self.page_index += 1
        self._render()

    def _go_back(self) -> None:
        self.page_index -= 1
        self._render()

    def _heading(self, text: str) -> None:
        self.tk.Label(self.body, text=text, font=("Segoe UI", 13, "bold"), bg=BG_COLOR, fg=TEXT_COLOR).pack(
            anchor="w", pady=(0, 12)
        )

    # -- pages ------------------------------------------------------------------
    def _welcome_page(self) -> None:
        tk = self.tk
        self._heading(f"Welcome to {APP_NAME} Setup")
        tk.Label(
            self.body,
            justify="left",
            anchor="w",
            wraplength=440,
            bg=BG_COLOR,
            fg=TEXT_COLOR,
            font=("Segoe UI", 10),
            text=(
                "This will install Pushkar Irrigation on this computer -- "
                "billing, farmer records, drip designs and government scheme "
                "paperwork for your shop, all kept on this machine.\n\n"
                "Click Next to continue."
            ),
        ).pack(anchor="w", fill="both", expand=True)
        self._nav_buttons(back=False)

    def _terms_page(self) -> None:
        tk = self.tk
        self._heading("Terms of Use")
        text_frame = tk.Frame(self.body, relief="solid", borderwidth=1, bg=BORDER_COLOR)
        text_frame.pack(fill="both", expand=True)
        scrollbar = tk.Scrollbar(text_frame)
        scrollbar.pack(side="right", fill="y")
        text_widget = tk.Text(
            text_frame,
            wrap="word",
            height=10,
            yscrollcommand=scrollbar.set,
            padx=10,
            pady=8,
            bg="white",
            fg=TEXT_COLOR,
            font=("Segoe UI", 9),
            relief="flat",
            borderwidth=0,
        )
        text_widget.insert("1.0", TERMS_TEXT)
        text_widget.configure(state="disabled")
        text_widget.pack(side="left", fill="both", expand=True)
        scrollbar.configure(command=text_widget.yview)

        def on_toggle() -> None:
            self._render()

        tk.Checkbutton(
            self.body,
            text="I accept the terms above",
            variable=self.accepted_terms,
            command=on_toggle,
            bg=BG_COLOR,
            fg=TEXT_COLOR,
            activebackground=BG_COLOR,
            selectcolor="white",
            font=("Segoe UI", 10),
        ).pack(anchor="w", pady=(10, 0))
        self._nav_buttons(back=True, next_enabled=self.accepted_terms.get())

    def _data_location_page(self) -> None:
        tk = self.tk
        from tkinter import filedialog

        self._heading("Choose Where to Save Your Data")
        tk.Label(
            self.body,
            justify="left",
            anchor="w",
            wraplength=440,
            bg=BG_COLOR,
            fg=TEXT_COLOR,
            font=("Segoe UI", 10),
            text="Farmers, quotations, invoices, stock and all other records will be saved here:",
        ).pack(anchor="w")

        path_var = tk.StringVar(value=str(self.data_dir))
        path_row = tk.Frame(self.body, bg=BG_COLOR)
        path_row.pack(fill="x", pady=(10, 0))
        tk.Entry(
            path_row,
            textvariable=path_var,
            state="readonly",
            width=40,
            relief="solid",
            borderwidth=1,
            readonlybackground="white",
            fg=TEXT_COLOR,
            font=("Segoe UI", 9),
        ).pack(side="left", fill="x", expand=True, ipady=3)

        def browse() -> None:
            chosen = filedialog.askdirectory(
                initialdir=str(self.data_dir), title="Choose a folder for Pushkar Irrigation's data"
            )
            if chosen:
                self.data_dir = Path(chosen) / "PushkarIrrigation"
                path_var.set(str(self.data_dir))

        tk.Button(
            path_row,
            text="Browse...",
            command=browse,
            relief="flat",
            bg="white",
            fg=ACCENT_COLOR,
            activebackground="#e6f1ee",
            borderwidth=1,
            cursor="hand2",
            font=("Segoe UI", 9),
        ).pack(side="left", padx=(8, 0), ipady=2)
        tk.Label(
            self.body,
            justify="left",
            anchor="w",
            wraplength=440,
            bg=BG_COLOR,
            fg=MUTED_COLOR,
            font=("Segoe UI", 9),
            text="This can be an external or network drive if you want your data backed up elsewhere automatically.",
        ).pack(anchor="w", pady=(10, 0))
        self._nav_buttons(back=True)

    def _install_page(self) -> None:
        tk = self.tk
        from tkinter import ttk

        self._heading("Installing...")
        status_var = tk.StringVar(value="Preparing...")
        tk.Label(
            self.body,
            textvariable=status_var,
            justify="left",
            anchor="w",
            wraplength=440,
            bg=BG_COLOR,
            fg=TEXT_COLOR,
            font=("Segoe UI", 10),
        ).pack(fill="x", pady=(0, 12))
        progress = ttk.Progressbar(self.body, style="Accent.Horizontal.TProgressbar", mode="indeterminate", length=440)
        progress.pack(fill="x")
        progress.start(12)
        self._nav_buttons(back=False, cancel=False, next_enabled=False)

        def set_status(text: str) -> None:
            status_var.set(text)
            self.root.update_idletasks()

        def do_install() -> None:
            try:
                self.installed_exe = run_install(self.data_dir, set_status)
            except Exception as exc:
                progress.stop()
                from tkinter import messagebox

                messagebox.showerror(APP_NAME, str(exc))
                self.root.destroy()
                return
            progress.stop()
            self._go_next()

        # A short delay lets this page actually paint before the (very
        # fast) install work runs and immediately swaps to the next page.
        self.root.after(150, do_install)

    def _finish_page(self) -> None:
        tk = self.tk
        self._heading("✓ Setup Complete")
        tk.Label(
            self.body,
            justify="left",
            anchor="w",
            wraplength=440,
            bg=BG_COLOR,
            fg=TEXT_COLOR,
            font=("Segoe UI", 10),
            text=(
                f"{APP_NAME} has been installed.\n\n"
                f"Start Menu and Desktop shortcuts have been created, and it's "
                f"registered under Settings -> Apps for uninstalling later."
            ),
        ).pack(anchor="w")
        tk.Checkbutton(
            self.body,
            text=f"Launch {APP_NAME} now",
            variable=self.launch_after,
            bg=BG_COLOR,
            fg=TEXT_COLOR,
            activebackground=BG_COLOR,
            selectcolor="white",
            font=("Segoe UI", 10),
        ).pack(anchor="w", pady=(14, 0))

        def finish() -> None:
            if self.launch_after.get() and self.installed_exe is not None:
                try:
                    launch_detached(self.installed_exe)
                except OSError as exc:
                    from tkinter import messagebox

                    messagebox.showwarning(
                        APP_NAME,
                        f"Couldn't open it automatically ({exc}).\nUse the new Desktop or Start Menu shortcut instead.",
                    )
            self.root.destroy()

        self._nav_buttons(back=False, cancel=False, next_label="Finish", on_next=finish)


def _run_silent() -> None:
    # No GUI at all -- installs with no prompts and launches the app, then
    # returns immediately. This is what the interactive wizard above
    # always did before it existed (one automatic pass, no clicks
    # needed), so it's what CI's own smoke test now asks for explicitly
    # (see build-windows.yml) to keep testing "does the installed app
    # survive the installer exiting" without needing to drive a GUI
    # wizard from a script. Also a real, useful feature on its own for
    # anyone scripting a fleet rollout instead of clicking through Setup
    # on every machine by hand.
    #
    # --data-dir=<path> picks the data folder non-interactively (the
    # wizard's own Data Location page, without the prompt) -- defaults to
    # the same built-in default the wizard starts on. CI uses this to
    # verify the whole configured-data-dir round trip (installer writes
    # it, the app reads it back) without needing to click through the
    # wizard either.
    _debug_log(f"_run_silent: start, argv={sys.argv!r}")
    data_dir = _default_data_dir()
    for arg in sys.argv:
        if arg.startswith("--data-dir="):
            data_dir = Path(arg.split("=", 1)[1]) / "PushkarIrrigation"
    _debug_log(f"_run_silent: data_dir={data_dir}")
    dest_exe = run_install(data_dir, lambda _msg: None)
    _debug_log(f"_run_silent: run_install returned {dest_exe}, launching")
    launch_detached(dest_exe)
    _debug_log("_run_silent: done")


def main() -> None:
    _debug_log(f"main: start, argv={sys.argv!r}, frozen={getattr(sys, 'frozen', False)}")
    if sys.platform != "win32":
        print("This installer is for Windows only.")
        return

    if "--silent" in sys.argv:
        try:
            _run_silent()
        except Exception as exc:
            _debug_log(f"main: _run_silent raised: {exc!r}")
            _show_fatal_error(f"{APP_NAME} setup failed ({exc}).")
        return

    try:
        wizard = Wizard()
    except Exception as exc:
        _show_fatal_error(f"{APP_NAME} setup couldn't start ({exc}).")
        return
    wizard.run()


if __name__ == "__main__":
    main()
