# myra_main.py — MYRA 2.0 Master Entry Point
# ═══════════════════════════════════════════════════════════════
# FIXES vs previous:
#   1. EXE band hone ka fix — GUI main thread pe chalta hai, agent background pe
#   2. Crash log — %APPDATA%\MYRA\crash.log mein errors save hoti hain
#   3. Agent failure pe GUI phir bhi chalta rehta hai
#   4. LiveKit agent ko subprocess mein chalaya (isolated, crash-safe)
#   5. sys.path fix for frozen EXE — all modules found correctly
#   6. multiprocessing spawn fix for Windows frozen EXE
# ═══════════════════════════════════════════════════════════════

import sys
import os
import multiprocessing
import traceback
import subprocess
import threading
import time
from pathlib import Path

# ── Must be FIRST for PyInstaller frozen EXE ─────────────────────────────────
multiprocessing.freeze_support()

# ── Paths ─────────────────────────────────────────────────────────────────────
APPDATA_DIR = Path(os.environ.get("APPDATA", Path.home())) / "MYRA"
CONFIG_FILE = APPDATA_DIR / "config.env"
LOG_FILE    = APPDATA_DIR / "myra.log"
CRASH_FILE  = APPDATA_DIR / "crash.log"


# ── Logging to file (since --windowed has no console) ─────────────────────────
def _setup_logging():
    APPDATA_DIR.mkdir(parents=True, exist_ok=True)
    import logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(str(LOG_FILE), encoding="utf-8", mode="a"),
        ]
    )
    # Also redirect print → log
    sys.stdout = open(str(LOG_FILE), "a", encoding="utf-8", buffering=1)
    sys.stderr = open(str(CRASH_FILE), "a", encoding="utf-8", buffering=1)


def _log_crash(exc: Exception):
    try:
        APPDATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(str(CRASH_FILE), "a", encoding="utf-8") as f:
            f.write(f"\n{'='*60}\n")
            f.write(f"CRASH at {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"{'='*60}\n")
            traceback.print_exc(file=f)
    except Exception:
        pass


# ── Config loader ──────────────────────────────────────────────────────────────
def _load_config() -> bool:
    if not CONFIG_FILE.exists():
        return False
    for line in CONFIG_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, _, v = line.partition("=")
            key = k.strip()
            val = v.strip().strip("'\"")
            os.environ[key] = val   # always overwrite — use saved config
    return bool(os.environ.get("GOOGLE_API_KEY", "").strip())


# ── Fix sys.path for frozen EXE ───────────────────────────────────────────────
def _fix_syspath():
    if getattr(sys, "frozen", False):
        base = Path(sys.executable).parent
        # _MEIPASS = temp extracted folder
        meipass = getattr(sys, "_MEIPASS", None)
        for p in [str(base), str(meipass) if meipass else None]:
            if p and p not in sys.path:
                sys.path.insert(0, p)


# ══════════════════════════════════════════════════════════════════════════════
# Agent runner — runs in a background THREAD (not subprocess)
# Using thread keeps it in same process → easier to share state
# But we wrap it in try/except so GUI survives agent crash
# ══════════════════════════════════════════════════════════════════════════════

class AgentThread(threading.Thread):
    """Runs the LiveKit agent in background. GUI stays on main thread."""

    def __init__(self):
        super().__init__(name="MYRA-Agent", daemon=True)
        self._error = None

    def run(self):
        try:
            print(f"[Agent] Starting at {time.strftime('%H:%M:%S')}")
            # Small delay — let GUI fully initialize first
            time.sleep(2.0)

            import agent as myra_agent
            print("[Agent] Module loaded. Running…")
            myra_agent.run()
            print("[Agent] Exited normally.")

        except Exception as e:
            self._error = e
            print(f"[Agent] CRASHED: {e}")
            traceback.print_exc()
            _log_crash(e)
            # Show error in a Qt dialog if possible
            self._show_error_dialog(str(e))

    def _show_error_dialog(self, msg: str):
        try:
            from PySide6.QtWidgets import QApplication, QMessageBox
            app = QApplication.instance()
            if app:
                QMessageBox.critical(
                    None,
                    "MYRA Agent Error",
                    f"Voice agent crash ho gaya:\n\n{msg}\n\n"
                    f"Crash log dekho:\n{CRASH_FILE}"
                )
        except Exception:
            pass


# ══════════════════════════════════════════════════════════════════════════════
# MODE: Run Agent + GUI  (called with --run-agent after setup)
# GUI runs on MAIN THREAD (required by Qt)
# Agent runs on BACKGROUND THREAD
# ══════════════════════════════════════════════════════════════════════════════

def run_agent_mode():
    print(f"[MYRA] Agent mode starting — {time.strftime('%H:%M:%S')}")
    _fix_syspath()

    if not _load_config():
        _show_missing_config_error()
        return

    print(f"[MYRA] Config loaded. User={os.environ.get('USER_NAME','?')}")

    # Mark that GUI is managed by us — agent.py won't re-launch it
    os.environ["MYRA_GUI_MANAGED"] = "1"

    # Start agent in background thread
    agent_thread = AgentThread()
    agent_thread.start()
    print("[MYRA] Agent thread started.")

    # Start GUI on main thread (BLOCKS until GUI closes)
    try:
        print("[MYRA] Starting GUI on main thread…")
        import jarvis_gui
        jarvis_gui.main()  # ← This blocks. App exits when GUI closes.
    except Exception as e:
        print(f"[GUI] Error: {e}")
        _log_crash(e)
        _show_gui_error(str(e))


def _show_missing_config_error():
    try:
        from PySide6.QtWidgets import QApplication, QMessageBox
        app = QApplication.instance() or QApplication(sys.argv)
        QMessageBox.warning(
            None, "MYRA — Config Missing",
            f"Config file nahi mila!\n{CONFIG_FILE}\n\nMYRA.exe --setup chalao."
        )
    except Exception:
        pass


def _show_gui_error(msg: str):
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(
            0,
            f"GUI start nahi hua:\n{msg}\n\nLog file:\n{LOG_FILE}",
            "MYRA — GUI Error",
            0x10  # MB_ICONERROR
        )
    except Exception:
        pass


# ══════════════════════════════════════════════════════════════════════════════
# MODE: Setup UI (first run / --setup flag)
# ══════════════════════════════════════════════════════════════════════════════

def run_setup_mode():
    print("[MYRA] Setup mode.")
    _fix_syspath()
    try:
        from myra_setup import run_setup
        run_setup()
    except Exception as e:
        _log_crash(e)
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(
                0,
                f"Setup UI error:\n{str(e)}\n\nLog: {CRASH_FILE}",
                "MYRA Setup Error", 0x10
            )
        except Exception:
            pass


# ══════════════════════════════════════════════════════════════════════════════
# Main
# ══════════════════════════════════════════════════════════════════════════════

def main():
    try:
        _setup_logging()
        print(f"\n{'='*50}")
        print(f"MYRA 2.0 starting — {time.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"Args: {sys.argv}")
        print(f"Frozen: {getattr(sys,'frozen',False)}")
        print(f"{'='*50}\n")

        args = sys.argv[1:]

        if "--run-agent" in args:
            run_agent_mode()
        else:
            run_setup_mode()

    except Exception as e:
        _log_crash(e)
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(
                0,
                f"Critical startup error:\n{str(e)}\n\n"
                f"Crash log:\n{CRASH_FILE}",
                "MYRA — Fatal Error",
                0x10
            )
        except Exception:
            pass


if __name__ == "__main__":
    main()