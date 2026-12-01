# myra_main.py — MYRA 2.0 Master Entry Point
# ═══════════════════════════════════════════════════════════════════════════
# This is the SINGLE file that PyInstaller compiles into MYRA.exe
#
# Flow:
#   --run-agent flag?  → Load config → start GUI + Agent
#   No flag?           → Check if configured → show Setup UI OR run directly
#
# Config stored in: %APPDATA%\MYRA\config.env
# ═══════════════════════════════════════════════════════════════════════════

import sys
import os
import subprocess
import multiprocessing
from pathlib import Path


# ── Config paths ──────────────────────────────────────────────────────────────
APPDATA_DIR = Path(os.environ.get("APPDATA", Path.home())) / "MYRA"
CONFIG_FILE = APPDATA_DIR / "config.env"
FLAG_FILE   = APPDATA_DIR / "setup_done.flag"


def _load_config_to_env():
    """Read config.env and push all values into os.environ."""
    if not CONFIG_FILE.exists():
        return False
    for line in CONFIG_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, _, v = line.partition("=")
            os.environ.setdefault(k.strip(), v.strip().strip("'\""))
    return bool(os.environ.get("GOOGLE_API_KEY"))


def _is_configured() -> bool:
    return (FLAG_FILE.exists()
            and CONFIG_FILE.exists()
            and bool(_load_config_to_env()))


# ══════════════════════════════════════════════════════════════════════════════
# MODE A: Run Agent + GUI  (called with --run-agent)
# ══════════════════════════════════════════════════════════════════════════════

def run_agent_mode():
    """Start the actual MYRA agent and GUI after config is loaded."""
    print("[MYRA] Starting agent mode…")
    _load_config_to_env()

    # Tell agent not to re-launch GUI separately (we handle it)
    os.environ["MYRA_GUI_MANAGED"] = "1"

    # Start GUI process
    multiprocessing.freeze_support()

    import threading

    # Launch GUI in its own thread (non-blocking)
    def _gui_thread():
        try:
            import jarvis_gui
            jarvis_gui.main()
        except Exception as e:
            print(f"[GUI] Error: {e}")

    gui_t = threading.Thread(target=_gui_thread, daemon=True)
    gui_t.start()

    # Run agent (blocking — this is the main process)
    try:
        import agent as myra_agent
        myra_agent.run()
    except KeyboardInterrupt:
        print("[MYRA] Stopped by user.")
    except Exception as e:
        print(f"[MYRA] Agent error: {e}")
        import traceback
        traceback.print_exc()


# ══════════════════════════════════════════════════════════════════════════════
# MODE B: Setup UI  (first run or missing config)
# ══════════════════════════════════════════════════════════════════════════════

def run_setup_mode():
    """Show the setup/configuration UI."""
    print("[MYRA] Opening setup UI…")
    from myra_setup import run_setup
    run_setup()


# ══════════════════════════════════════════════════════════════════════════════
# MODE C: Quick re-launch (config exists, no --run-agent flag)
#         Show setup for review, then launch
# ══════════════════════════════════════════════════════════════════════════════

def run_review_mode():
    """Config exists — show UI for review/edit before launching."""
    from myra_setup import run_setup
    run_setup()


# ══════════════════════════════════════════════════════════════════════════════
# Main
# ══════════════════════════════════════════════════════════════════════════════

def main():
    multiprocessing.freeze_support()

    args = sys.argv[1:]

    if "--run-agent" in args:
        # Called by setup UI after config is saved
        run_agent_mode()

    elif "--setup" in args:
        # Force re-setup
        run_setup_mode()

    elif _is_configured():
        # Config exists — show quick review UI (user can edit or just launch)
        run_review_mode()

    else:
        # First run
        run_setup_mode()


if __name__ == "__main__":
    main()