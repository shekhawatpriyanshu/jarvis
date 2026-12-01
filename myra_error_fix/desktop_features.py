import ctypes
import winreg
from typing import Optional
from livekit.agents import function_tool
import pyautogui
import os
import socket
import platform
import time

def toggle_desktop_icons(visible: Optional[bool] = None) -> bool:
    """
    Toggles visibility of desktop icons.
    If visible is provided, sets to that state.
    """
    try:
        user32 = ctypes.windll.user32
        
        # Find the desktop ListView window
        # Method 1: Progman -> SHELLDLL_DefView -> SysListView32
        progman = user32.FindWindowW("Progman", None)
        def_view = user32.FindWindowExW(progman, 0, "SHELLDLL_DefView", None)
        
        if not def_view:
            # Method 2: WorkerW -> SHELLDLL_DefView -> SysListView32 (When wallpaper is set)
            # We need to iterate over WorkerW windows
            worker_w = 0
            while True:
                worker_w = user32.FindWindowExW(0, worker_w, "WorkerW", None)
                if not worker_w: break
                def_view = user32.FindWindowExW(worker_w, 0, "SHELLDLL_DefView", None)
                if def_view: break
        
        if not def_view:
            print("Could not find SHELLDLL_DefView")
            return False

        # Get the SysListView32 child
        sys_list_view = user32.FindWindowExW(def_view, 0, "SysListView32", None)
        
        if not sys_list_view:
             print("Could not find SysListView32")
             return False

        # Check current state
        # SW_HIDE = 0, SW_SHOW = 5
        # IsWindowVisible returns 0 if hidden
        is_visible = user32.IsWindowVisible(sys_list_view) != 0
        
        if visible is None:
            new_state = 0 if is_visible else 5 # Toggle
        else:
            new_state = 5 if visible else 0

        user32.ShowWindow(sys_list_view, new_state)
        return True

    except Exception as e:
        print(f"Error toggling desktop icons: {e}")
        return False

def empty_recycle_bin() -> bool:
    """
    Empties the recycle bin without confirmation sound or dialog.
    """
    try:
        # SHERB_NOCONFIRMATION = 0x00000001
        # SHERB_NOPROGRESS = 0x00000002
        # SHERB_NOSOUND = 0x00000004
        flags = 0x00000001 | 0x00000002 | 0x00000004
        result = ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, flags)
        return result == 0 # S_OK = 0
    except Exception as e:
        print(f"Error emptying recycle bin: {e}")
        return False

def toggle_taskbar(visible: Optional[bool] = None) -> bool:
    """
    Toggles taskbar visibility.
    """
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.FindWindowW("Shell_TrayWnd", None)
        if not hwnd:
            return False
            
        is_visible = user32.IsWindowVisible(hwnd) != 0
        
        if visible is None:
            new_state = 0 if is_visible else 5
        else:
            new_state = 5 if visible else 0
            
        user32.ShowWindow(hwnd, new_state)
        return True
    except Exception as e:
        print(f"Error setting taskbar visibility: {e}")
        return False

def set_system_theme(mode: str) -> bool:
    """
    Sets Windows system theme to 'dark' or 'light'.
    """
    try:
        mode = mode.lower()
        if mode not in ["dark", "light"]:
            return False
            
        value = 0 if mode == "dark" else 1
        
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
        
        # Open key
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE)
        
        # Set AppsUseLightTheme and SystemUsesLightTheme
        winreg.SetValueEx(key, "AppsUseLightTheme", 0, winreg.REG_DWORD, value)
        winreg.SetValueEx(key, "SystemUsesLightTheme", 0, winreg.REG_DWORD, value)
        
        key.Close()
        
        # Broadcast change to system
        # HWND_BROADCAST = 0xFFFF, WM_SETTINGCHANGE = 0x001A
        ctypes.windll.user32.SendMessageW(0xFFFF, 0x001A, 0, "ImmersiveColorSet")
        
        return True
    except Exception as e:
        print(f"Error setting system theme: {e}")
        return False

def open_system_folder(folder_name: str) -> bool:
    """
    Opens common system folders.
    folder_name: downloads, documents, pictures, videos, music, desktop, c_drive, recycle_bin
    """
    import os
    try:
        folder_name = folder_name.lower().strip()
        path = ""
        user_profile = os.environ.get('USERPROFILE')
        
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
            # Special shell folder for Recycle Bin
            os.startfile("shell:RecycleBinFolder")
            return True
        else:
            return False
            
        if os.path.exists(path):
            os.startfile(path)
            return True
        return False
    except Exception as e:
        print(f"Error opening folder {folder_name}: {e}")
        return False

def snap_active_window(direction: str) -> bool:
    """
    Snaps the active window to left, right, maximize, or minimize.
    direction: left, right, up (maximize), down (restore/minimize)
    """
    import pyautogui
    try:
        direction = direction.lower().strip()
        pyautogui.keyDown('win')
        if direction == "left":
            pyautogui.press('left')
        elif direction == "right":
            pyautogui.press('right')
        elif direction == "up":
            pyautogui.press('up')
        elif direction == "down":
            pyautogui.press('down')
        pyautogui.keyUp('win')
        return True
    except Exception as e:
        print(f"Error snapping window: {e}")
        return False

def control_media(action: str) -> bool:
    """
    Controls media playback.
    action: play_pause, next, previous, stop
    """
    import pyautogui
    try:
        action = action.lower().strip()
        if action in ["play", "pause", "play_pause", "toggle"]:
            pyautogui.press('playpause')
        elif action in ["next", "skip"]:
            pyautogui.press('nexttrack')
        elif action in ["previous", "prev", "back"]:
            pyautogui.press('prevtrack')
        elif action == "stop":
            pyautogui.press('stopmedia')
        return True
    except Exception as e:
        print(f"Error controlling media: {e}")
        return False

def execute_windows_shortcut(shortcut_name: str) -> bool:
    """
    Executes common Windows shortcuts.
    shortcut_name: start_menu, action_center, task_view, file_explorer, show_desktop, settings, run, screenshot
    """
    import pyautogui
    try:
        shortcut_name = shortcut_name.lower().strip()
        
        if shortcut_name == "start_menu":
            pyautogui.press('win')
        elif shortcut_name == "action_center":
            pyautogui.hotkey('win', 'a')
        elif shortcut_name == "task_view":
            pyautogui.hotkey('win', 'tab')
        elif shortcut_name == "file_explorer":
            pyautogui.hotkey('win', 'e')
        elif shortcut_name == "show_desktop":
            pyautogui.hotkey('win', 'd')
        elif shortcut_name == "settings":
            pyautogui.hotkey('win', 'i')
        elif shortcut_name == "run":
            pyautogui.hotkey('win', 'r')
        elif shortcut_name == "screenshot":
            pyautogui.hotkey('win', 'prtscr')
        elif shortcut_name == "clipboard":
            pyautogui.hotkey('win', 'v')
        elif shortcut_name == "emoji":
            pyautogui.hotkey('win', '.')
        elif shortcut_name == "project":
            pyautogui.hotkey('win', 'p')
        elif shortcut_name == "minimize_all":
            pyautogui.hotkey('win', 'm')
        else:
            return False
            
        return True
    except Exception as e:
        print(f"Error executing shortcut {shortcut_name}: {e}")
        return False

def manage_virtual_desktop(action: str) -> bool:
    """
    Manages virtual desktops.
    action: new, close, next, previous
    """
    import pyautogui
    try:
        action = action.lower().strip()
        if action == "new":
            pyautogui.hotkey('win', 'ctrl', 'd')
        elif action == "close":
            pyautogui.hotkey('win', 'ctrl', 'f4')
        elif action in ["next", "right"]:
            pyautogui.hotkey('win', 'ctrl', 'right')
        elif action in ["previous", "prev", "left"]:
            pyautogui.hotkey('win', 'ctrl', 'left')
        else:
            return False
        return True
    except Exception as e:
        print(f"Error managing virtual desktop: {e}")
        return False

def edit_text_selection(action: str) -> bool:
    """
    Performs text editing actions.
    action: copy, paste, cut, undo, redo, select_all
    """
    import pyautogui
    import time
    try:
        action = action.lower().strip().replace(" ", "_") # Convert "select all" to "select_all"
        
        # Give a tiny delay for focus to settle if needed, or for key release
        time.sleep(0.2)
        
        if action == "copy":
            pyautogui.hotkey('ctrl', 'c')
        elif action == "paste":
            pyautogui.hotkey('ctrl', 'v')
        elif action == "cut":
            pyautogui.hotkey('ctrl', 'x')
        elif action == "undo":
            pyautogui.hotkey('ctrl', 'z')
        elif action == "redo":
            pyautogui.hotkey('ctrl', 'y')
        elif action in ["select_all", "selectall", "all"]:
            pyautogui.hotkey('ctrl', 'a')
        else:
            print(f"Unknown edit text action: {action}")
            return False
        return True
    except Exception as e:
        print(f"Error editing text: {e}")
        return False

def zoom_screen(action: str) -> bool:
    """
    Zooms the screen using Windows Magnifier.
    action: in, out, reset
    """
    import pyautogui
    try:
        action = action.lower().strip()
        if action == "in":
            pyautogui.hotkey('win', '=') # Using = is safer than + on many layouts for Zoom In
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

@function_tool
async def switch_window(direction: str = "next") -> bool:
    """
    Switches focus to the next or previous window.
    """
    import pyautogui
    try:
        direction = direction.lower().strip()
        pyautogui.keyDown('alt')
        if direction == "next":
            pyautogui.press('tab')
        elif direction in ["previous", "prev"]:
            pyautogui.hotkey('shift', 'tab')
        pyautogui.keyUp('alt')
        return True
    except Exception as e:
        print(f"Error switching window: {e}")
        return False

@function_tool
async def get_system_uptime_seconds() -> float:
    """
    Returns the system uptime in seconds.
    """
    try:
        return ctypes.windll.kernel32.GetTickCount64() / 1000
    except Exception as e:
        print(f"Error getting system uptime: {e}")
        return 0.0

@function_tool
async def minimize_window() -> bool:
    """
    Minimizes the active window.
    """
    try:
        pyautogui.hotkey('win', 'down')
        pyautogui.hotkey('win', 'down') # Double press often needed to ensure minimize from maximized
        return True
    except Exception as e:
        print(f"Error minimizing window: {e}")
        return False

@function_tool
async def close_window() -> bool:
    """
    Closes the active window.
    """
    try:
        pyautogui.hotkey('alt', 'f4')
        return True
    except Exception as e:
        print(f"Error closing window: {e}")
        return False

@function_tool
async def show_desktop() -> bool:
    """
    Shows the desktop (minimizes all windows).
    """
    try:
        pyautogui.hotkey('win', 'd')
        return True
    except Exception as e:
        print(f"Error showing desktop: {e}")
        return False

@function_tool
async def sleep_system() -> bool:
    """
    Puts the system to sleep.
    """
    try:
        # Use ctypes directly to avoid 'rundll32 not found' errors
        # SetSuspendState(Hibernate, Force, WakeupEventsDisabled)
        # 0, 1, 0 -> Sleep, Force, No Wake Events
        ctypes.windll.powrprof.SetSuspendState(0, 1, 0)
        return True
    except Exception as e:
        print(f"Error sleeping system: {e}")
        return False

@function_tool
async def get_network_info() -> str:
    """
    Returns basic network information (Hostname, IP Address).
    """
    try:
        hostname = socket.gethostname()
        ip_address = socket.gethostbyname(hostname)
        return f"Hostname: {hostname}, IP Address: {ip_address}"
    except Exception as e:
        return f"Error getting network info: {e}"

