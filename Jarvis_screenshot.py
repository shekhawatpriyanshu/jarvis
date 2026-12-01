import os
import threading
import ctypes
from datetime import datetime

try:
    import pyautogui
except Exception:
    pyautogui = None

from livekit.agents import function_tool


def _show_popup_nonblocking(path: str):
    """Show a Windows notification popup in a daemon thread so it never blocks the agent."""
    def _popup():
        try:
            ctypes.windll.user32.MessageBoxW(
                0,
                f"Screenshot saved!\n\n{path}",
                "Jarvis Screenshot",
                0x40  # MB_ICONINFORMATION
            )
        except Exception:
            pass
    threading.Thread(target=_popup, daemon=True).start()


def _open_folder_nonblocking(folder: str):
    """Open the folder in Explorer without blocking."""
    def _open():
        try:
            os.startfile(folder)
        except Exception:
            pass
    threading.Thread(target=_open, daemon=True).start()


@function_tool
async def screenshot_tool(save_dir: str = None) -> dict:
    """Take a screenshot and save it. Returns {'success': bool, 'path': str}."""
    if pyautogui is None:
        return {"success": False, "error": "pyautogui not installed. Run: pip install pyautogui pillow"}

    # ── Determine save directory ────────────────────────────────────────
    if not save_dir:
        user_profile = os.environ.get("USERPROFILE", os.path.expanduser("~"))
        onedrive_ss  = os.path.join(user_profile, "OneDrive", "Pictures", "Screenshots")
        default_ss   = os.path.join(user_profile, "Pictures", "Screenshots")
        # Prefer OneDrive if it already exists
        save_dir = onedrive_ss if os.path.exists(onedrive_ss) else default_ss

    fallback_dir = os.path.join(os.path.expanduser("~"), "Desktop", "Jarvis_Screenshots")
    timestamp    = datetime.now().strftime('%Y%m%d_%H%M%S')
    filename     = f"screenshot_{timestamp}.png"

    try:
        img = pyautogui.screenshot()
    except Exception as e:
        return {"success": False, "error": f"Screenshot capture failed: {e}"}

    # ── Save — primary then fallback ────────────────────────────────────
    final_path  = ""
    error_msg   = ""

    for directory in [save_dir, fallback_dir]:
        try:
            os.makedirs(directory, exist_ok=True)
            path = os.path.join(directory, filename)
            img.save(path)
            final_path = path
            break
        except Exception as e:
            error_msg += f"Failed at {directory}: {e}. "

    if not final_path:
        return {"success": False, "error": f"Could not save screenshot anywhere. {error_msg}"}

    # ── Write latest path hint for GUI ──────────────────────────────────
    try:
        with open(os.path.join(os.path.dirname(final_path), "latest_screenshot.txt"), "w", encoding="utf-8") as f:
            f.write(final_path)
    except Exception:
        pass

    # FIX: Both folder open and popup are non-blocking daemon threads
    _open_folder_nonblocking(os.path.dirname(final_path))
    _show_popup_nonblocking(final_path)

    print(f"[Screenshot] Saved to: {final_path}")
    return {"success": True, "path": final_path, "message": f"Screenshot saved to {final_path}"}