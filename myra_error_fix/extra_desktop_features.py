import ctypes
import winreg
from typing import Optional
from livekit.agents import function_tool
import asyncio


@function_tool
async def toggle_desktop_icons(show: bool = True) -> bool:
    """Toggles visibility of desktop icons."""
    try:
        user32 = ctypes.windll.user32
        progman = user32.FindWindowW("Progman", None)
        def_view = user32.FindWindowExW(progman, 0, "SHELLDLL_DefView", None)

        if not def_view:
            worker_w = 0
            while True:
                worker_w = user32.FindWindowExW(0, worker_w, "WorkerW", None)
                if not worker_w:
                    break
                def_view = user32.FindWindowExW(worker_w, 0, "SHELLDLL_DefView", None)
                if def_view:
                    break

        if not def_view:
            return False

        sys_list_view = user32.FindWindowExW(def_view, 0, "SysListView32", None)
        if not sys_list_view:
            return False

        # FIX: was using undefined `visible` variable — use `show` param
        new_state = 5 if show else 0
        user32.ShowWindow(sys_list_view, new_state)
        return True
    except Exception as e:
        print(f"Error toggling desktop icons: {e}")
        return False


@function_tool
async def empty_recycle_bin() -> bool:
    """Empties the recycle bin silently."""
    try:
        flags = 0x00000001 | 0x00000002 | 0x00000004
        result = ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, flags)
        return result == 0
    except Exception as e:
        print(f"Error emptying recycle bin: {e}")
        return False


@function_tool
async def toggle_taskbar(show: bool = True) -> bool:
    """Toggles taskbar visibility."""
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.FindWindowW("Shell_TrayWnd", None)
        if not hwnd:
            return False
        new_state = 5 if show else 0
        user32.ShowWindow(hwnd, new_state)
        return True
    except Exception as e:
        print(f"Error setting taskbar visibility: {e}")
        return False


@function_tool
async def set_system_theme(mode: str) -> bool:
    """Sets Windows system theme: 'dark' or 'light'."""
    try:
        mode = mode.lower()
        if mode not in ["dark", "light"]:
            return False
        value = 0 if mode == "dark" else 1
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE)
        winreg.SetValueEx(key, "AppsUseLightTheme", 0, winreg.REG_DWORD, value)
        winreg.SetValueEx(key, "SystemUsesLightTheme", 0, winreg.REG_DWORD, value)
        key.Close()
        ctypes.windll.user32.SendMessageW(0xFFFF, 0x001A, 0, "ImmersiveColorSet")
        return True
    except Exception as e:
        print(f"Error setting system theme: {e}")
        return False


@function_tool
async def open_system_folder(folder_name: str) -> bool:
    """Opens common system folders: downloads, documents, pictures, videos, music, desktop, c_drive, recycle_bin"""
    import os
    try:
        folder_name = folder_name.lower().strip()
        user_profile = os.environ.get('USERPROFILE', os.path.expanduser("~"))
        path = ""
        if folder_name in ["downloads", "download"]:
            path = os.path.join(user_profile, "Downloads")
        elif folder_name in ["documents", "docs"]:
            path = os.path.join(user_profile, "Documents")
        elif folder_name in ["pictures", "photos"]:
            path = os.path.join(user_profile, "Pictures")
        elif folder_name in ["videos", "video"]:
            path = os.path.join(user_profile, "Videos")
        elif folder_name in ["music", "songs"]:
            path = os.path.join(user_profile, "Music")
        elif folder_name == "desktop":
            path = os.path.join(user_profile, "Desktop")
        elif folder_name in ["c drive", "root"]:
            path = "C:\\"
        elif folder_name in ["recycle bin", "trash"]:
            os.startfile("shell:RecycleBinFolder")
            return True
        else:
            return False
        if path and os.path.exists(path):
            os.startfile(path)
            return True
        return False
    except Exception as e:
        print(f"Error opening folder {folder_name}: {e}")
        return False


@function_tool
async def snap_active_window(direction: str) -> bool:
    """Snaps active window: left, right, up (maximize), down (minimize)."""
    import pyautogui
    try:
        direction = direction.lower().strip()
        pyautogui.keyDown('win')
        if direction in ("left", "right", "up", "down"):
            pyautogui.press(direction)
        pyautogui.keyUp('win')
        return True
    except Exception as e:
        print(f"Error snapping window: {e}")
        return False


@function_tool
async def control_media(action: str) -> bool:
    """Controls media: play_pause, next, previous, stop."""
    import pyautogui
    try:
        action = action.lower().strip()
        key_map = {
            "play": "playpause", "pause": "playpause",
            "play_pause": "playpause", "toggle": "playpause",
            "next": "nexttrack", "skip": "nexttrack",
            "previous": "prevtrack", "prev": "prevtrack", "back": "prevtrack",
            "stop": "stopmedia",
        }
        key = key_map.get(action)
        if key:
            pyautogui.press(key)
        return True
    except Exception as e:
        print(f"Error controlling media: {e}")
        return False


@function_tool
async def execute_windows_shortcut(shortcut_name: str) -> bool:
    """Executes Windows shortcuts: start_menu, action_center, task_view, file_explorer, show_desktop, settings, run, screenshot, clipboard, emoji, project, minimize_all."""
    import pyautogui
    try:
        shortcut_name = shortcut_name.lower().strip()
        shortcuts = {
            "start_menu":   lambda: pyautogui.press('win'),
            "action_center": lambda: pyautogui.hotkey('win', 'a'),
            "task_view":    lambda: pyautogui.hotkey('win', 'tab'),
            "file_explorer": lambda: pyautogui.hotkey('win', 'e'),
            "show_desktop": lambda: pyautogui.hotkey('win', 'd'),
            "settings":     lambda: pyautogui.hotkey('win', 'i'),
            "run":          lambda: pyautogui.hotkey('win', 'r'),
            "screenshot":   lambda: pyautogui.hotkey('win', 'prtscr'),
            "clipboard":    lambda: pyautogui.hotkey('win', 'v'),
            "emoji":        lambda: pyautogui.hotkey('win', '.'),
            "project":      lambda: pyautogui.hotkey('win', 'p'),
            "minimize_all": lambda: pyautogui.hotkey('win', 'm'),
        }
        if shortcut_name in shortcuts:
            shortcuts[shortcut_name]()
            return True
        return False
    except Exception as e:
        print(f"Error executing shortcut {shortcut_name}: {e}")
        return False


@function_tool
async def manage_virtual_desktop(action: str) -> bool:
    """Manages virtual desktops: new, close, next, previous."""
    import pyautogui
    try:
        action = action.lower().strip()
        actions = {
            "new":      lambda: pyautogui.hotkey('win', 'ctrl', 'd'),
            "close":    lambda: pyautogui.hotkey('win', 'ctrl', 'f4'),
            "next":     lambda: pyautogui.hotkey('win', 'ctrl', 'right'),
            "right":    lambda: pyautogui.hotkey('win', 'ctrl', 'right'),
            "previous": lambda: pyautogui.hotkey('win', 'ctrl', 'left'),
            "prev":     lambda: pyautogui.hotkey('win', 'ctrl', 'left'),
            "left":     lambda: pyautogui.hotkey('win', 'ctrl', 'left'),
        }
        if action in actions:
            actions[action]()
            return True
        return False
    except Exception as e:
        print(f"Error managing virtual desktop: {e}")
        return False


@function_tool
async def edit_text_selection(action: str) -> bool:
    """Text edit actions: copy, paste, cut, undo, redo, select_all."""
    import pyautogui
    try:
        action = action.lower().strip().replace(" ", "_")
        # FIX: blocking time.sleep replaced with await asyncio.sleep
        await asyncio.sleep(0.2)
        actions = {
            "copy":       lambda: pyautogui.hotkey('ctrl', 'c'),
            "paste":      lambda: pyautogui.hotkey('ctrl', 'v'),
            "cut":        lambda: pyautogui.hotkey('ctrl', 'x'),
            "undo":       lambda: pyautogui.hotkey('ctrl', 'z'),
            "redo":       lambda: pyautogui.hotkey('ctrl', 'y'),
            "select_all": lambda: pyautogui.hotkey('ctrl', 'a'),
            "selectall":  lambda: pyautogui.hotkey('ctrl', 'a'),
            "all":        lambda: pyautogui.hotkey('ctrl', 'a'),
        }
        if action in actions:
            actions[action]()
            return True
        return False
    except Exception as e:
        print(f"Error editing text: {e}")
        return False


@function_tool
async def zoom_screen(action: str) -> bool:
    """Zoom screen: in, out, reset."""
    import pyautogui
    try:
        action = action.lower().strip()
        if action == "in":
            pyautogui.hotkey('win', '=')
        elif action == "out":
            pyautogui.hotkey('win', '-')
        elif action == "reset":
            pyautogui.hotkey('win', 'esc')
        else:
            return False
        return True
    except Exception as e:
        print(f"Error zooming screen: {e}")
        return False