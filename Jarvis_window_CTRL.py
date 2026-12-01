import os
import asyncio
import ctypes
import json
import pygetwindow as gw
import pyautogui
import win32gui
from livekit.agents import function_tool

# -------------------------
# Calibration Storage
# -------------------------
CALIBRATION_FILE = os.path.join(os.getenv('LOCALAPPDATA') or os.path.expanduser('~'), 'MYRA', 'data', 'whatsapp_calibration.json')

def load_calibration():
    try:
        if os.path.exists(CALIBRATION_FILE):
            with open(CALIBRATION_FILE, 'r') as f:
                return json.load(f)
    except:
        pass
    return {}

def save_calibration(data):
    try:
        os.makedirs(os.path.dirname(CALIBRATION_FILE), exist_ok=True)
        with open(CALIBRATION_FILE, 'w') as f:
            json.dump(data, f)
    except:
        pass

@function_tool
async def calibrate_whatsapp_call() -> str:
    """
    Starts a calibration for WhatsApp call icons.
    Captures TWO points:
    1. The Dropdown Arrow (to open the menu)
    2. The Voice Call Button (inside the menu)
    """
    try:
        wins = [w for w in gw.getAllWindows() if "whatsapp" in w.title.lower()]
        if not wins: return "❌ WhatsApp window not found."
        
        w = wins[0]
        w.activate()
        await asyncio.sleep(1.0)

        data = load_calibration()

        # Step 1: Capture Dropdown Arrow
        print("\n[CALIBRATION] Step 1: Move mouse over the DROPDOWN ARROW (top right).")
        for i in range(5, 0, -1):
            print(f"Capturing in {i}...")
            await asyncio.sleep(1.0)
        
        pos1 = pyautogui.position()
        data['arrow_rel_x'] = int(w.right - pos1.x)
        data['arrow_rel_y'] = int(pos1.y - w.top)
        pyautogui.click() # Open menu for next step
        await asyncio.sleep(1.0)

        # Step 2: Capture Voice Button
        print("\n[CALIBRATION] Step 2: Move mouse over the green VOICE button.")
        for i in range(5, 0, -1):
            print(f"Capturing in {i}...")
            await asyncio.sleep(1.0)
        
        pos2 = pyautogui.position()
        data['voice_rel_x'] = int(w.right - pos2.x)
        data['voice_rel_y'] = int(pos2.y - w.top)
        
        save_calibration(data)
        return "✅ Calibrated both points! Now I can open the menu and click Voice call."
    except Exception as e:
        return f"❌ Calibration failed: {e}"

# -------------------------
# Window Management Tools
# -------------------------

@function_tool
async def minimize_window(window_title: str) -> str:
    """Minimizes a window by its title."""
    if not gw: return "pygetwindow missing"
    
    window_title = window_title.lower().strip()
    target_window = None
    
    for window in gw.getAllWindows():
        if window_title in window.title.lower():
            target_window = window
            break
            
    if target_window:
        try:
            target_window.minimize()
            return f"✅ Minimized {target_window.title}"
        except Exception as e:
            return f"❌ Error minimizing window: {e}"
    
    return f"❌ Window not found: {window_title}"

@function_tool
async def snap_window(window_title: str, direction: str) -> str:
    """
    Snaps a window to the left or right half of the screen.
    direction: 'left' or 'right'
    """
    if not gw: return "pygetwindow missing"
    
    window_title = window_title.lower().strip()
    direction = direction.lower().strip()
    
    target_window = None
    for window in gw.getAllWindows():
        if window_title in window.title.lower():
            target_window = window
            break
    
    if not target_window:
        return f"❌ Window not found: {window_title}"
        
    try:
        if target_window.isMinimized:
            target_window.restore()
        target_window.activate()
        await asyncio.sleep(0.5)
        
        if pyautogui:
            if direction == "left":
                pyautogui.hotkey('win', 'left')
            elif direction == "right":
                pyautogui.hotkey('win', 'right')
            elif direction == "up":
                pyautogui.hotkey('win', 'up') # Maximize usually
            elif direction == "down":
                 pyautogui.hotkey('win', 'down') # Restore/Minimize
            else:
                return "❌ Invalid direction. Use 'left' or 'right'."
            
            return f"✅ Snapped {window_title} to {direction}"
        else:
            return "❌ pyautogui missing for snapping."
            
    except Exception as e:
        return f"❌ Error snapping window: {e}"

@function_tool
async def list_all_windows() -> str:
    """Lists all currently visible windows."""
    if not gw: return "pygetwindow missing"
    
    windows = [w.title for w in gw.getAllWindows() if w.title and w.visible]
    if not windows:
        return "No visible windows found."
        
    return "🪟 Active Windows:\n" + "\n".join(f"- {w}" for w in windows)

@function_tool
async def close_all_windows() -> str:
    """
    Closes ALL visible application windows. 
    Use with caution!
    """
    if not gw: return "pygetwindow missing"
    
    closed_count = 0
    skipped = []
    
    for window in gw.getAllWindows():
        if window.title and window.visible:
            # Skip system/critical windows if possible (hard to detect perfectly)
            # Basic filter: Skip empty titles or specific system apps if known
            if window.title in ["Program Manager", "Windows Input Experience"]: 
                continue
                
            try:
                window.close()
                closed_count += 1
                await asyncio.sleep(0.1)
            except:
                skipped.append(window.title)
                
    return f"✅ Closed {closed_count} windows." + (f" (Skipped: {len(skipped)})" if skipped else "")

# -------------------------
# Desktop Customization Tools
# -------------------------

@function_tool
async def change_wallpaper(image_path: str) -> str:
    """
    Changes the desktop wallpaper.
    image_path: Absolute path to the image.
    """
    if not os.path.exists(image_path):
        return f"❌ Image not found: {image_path}"
        
    try:
        # SPI_SETDESKWALLPAPER = 20
        ctypes.windll.user32.SystemParametersInfoW(20, 0, image_path, 3)
        return "✅ Wallpaper changed successfully."
    except Exception as e:
        return f"❌ Error changing wallpaper: {e}"

@function_tool
async def toggle_desktop_icons(show: bool) -> str:
    """
    Hides or Shows desktop icons.
    show: True to show, False to hide.
    """
    try:
        # Find the Shell_TrayWnd
        # This is complex in pure Python without specific handles.
        # A common trick is finding the "WorkerW" or "Progman" window and sending a message.
        
        # Simplified approach using win32gui to find "SHELLDLL_DefView"
        progman = win32gui.FindWindow("Progman", None)
        
        # Send a message to spawn a WorkerW
        # win32gui.SendMessageTimeout(progman, 0x052C, 0, 0, 0, 1000)
        
        # This is tricky and version dependent (Win 10/11).
        # A safer way for users might be just minimizing all windows to show desktop, 
        # but hiding icons specifically requires hacking the listview.
        
        # Alternative: Return a message that this requires manual action or specialized tool
        # But let's try the standard way if possible.
        
        # Find the handle of the window hosting the icons
        shell_dll_defview = win32gui.FindWindowEx(0, 0, "Progman", "Program Manager")
        # If not found, try WorkerW
        if not shell_dll_defview:
             # This loop finds the correct WorkerW
             def enum_windows(hwnd, _):
                 p = win32gui.FindWindowEx(hwnd, 0, "SHELLDLL_DefView", None)
                 if p:
                     global workerw
                     workerw = hwnd
                     
             workerw = None
             win32gui.EnumWindows(enum_windows, None)
             
             if workerw:
                 shell_dll_defview = win32gui.FindWindowEx(workerw, 0, "SHELLDLL_DefView", None)

        if not shell_dll_defview:
             # Try standard Progman again just in case
             shell_dll_defview = win32gui.FindWindowEx(win32gui.FindWindow("Progman", "Program Manager"), 0, "SHELLDLL_DefView", None)

        if shell_dll_defview:
             # SW_HIDE = 0, SW_SHOW = 5
             cmd = 5 if show else 0
             win32gui.ShowWindow(shell_dll_defview, cmd)
             state = "Visible" if show else "Hidden"
             return f"✅ Desktop Icons are now {state}."
        else:
             return "❌ Could not find Desktop Icon window handle."
             
    except Exception as e:
        return f"❌ Error toggling icons: {e}"

@function_tool
async def toggle_taskbar(show: bool) -> str:
    """
    Hides or Shows the Windows Taskbar.
    """
    try:
        hwnd = win32gui.FindWindow("Shell_TrayWnd", None)
        if hwnd:
            # SW_HIDE = 0, SW_SHOW = 5
            cmd = 5 if show else 0
            win32gui.ShowWindow(hwnd, cmd)
            state = "Visible" if show else "Hidden"
            return f"✅ Taskbar is now {state}."
        else:
            return "❌ Taskbar not found."
    except Exception as e:
        return f"❌ Error toggling taskbar: {e}"

@function_tool
async def change_system_theme(mode: str) -> str:
    """
    Changes system theme to 'dark' or 'light'.
    Requires registry modification.
    """
    import winreg
    
    mode = mode.lower().strip()
    if mode not in ["dark", "light"]:
        return "❌ Invalid mode. Use 'dark' or 'light'."
    
    value = 0 if mode == "dark" else 1
    
    try:
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
        
        # Open the key
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE)
        
        # Set AppsUseLightTheme
        winreg.SetValueEx(key, "AppsUseLightTheme", 0, winreg.REG_DWORD, value)
        
        # Set SystemUsesLightTheme
        winreg.SetValueEx(key, "SystemUsesLightTheme", 0, winreg.REG_DWORD, value)
        
        winreg.CloseKey(key)
        
        return f"✅ System theme changed to {mode} (Apps & System)."
    except Exception as e:
        return f"❌ Error changing theme: {e}"

# -------------------------
# App & System Control Tools
# -------------------------

@function_tool
async def open_app(app_name: str) -> str:
    """Opens an application by name."""
    try:
        pyautogui.press('win')
        await asyncio.sleep(0.5)
        pyautogui.typewrite(app_name)
        await asyncio.sleep(0.5)
        pyautogui.press('enter')
        return f"✅ Opening {app_name}..."
    except Exception as e:
        return f"❌ Error opening app: {e}"

@function_tool
async def close_app(app_name: str) -> str:
    """Closes an application by name."""
    if not gw: return "pygetwindow missing"
    closed = False
    for window in gw.getAllWindows():
        if app_name.lower() in window.title.lower():
            try:
                window.close()
                closed = True
            except:
                pass
    if closed:
        return f"✅ Closed {app_name}"
    else:
        return f"❌ Could not find open window for {app_name}"

@function_tool
async def folder_file(path: str) -> str:
    """Opens a file or folder."""
    if not os.path.exists(path):
        return f"❌ Path not found: {path}"
    try:
        os.startfile(path)
        return f"✅ Opened {path}"
    except Exception as e:
        return f"❌ Error opening path: {e}"

@function_tool
async def shutdown_pc() -> str:
    """Shuts down the PC."""
    try:
        # Use full path to ensure command is found
        os.system("C:\\Windows\\System32\\shutdown.exe /s /t 10")
        return "✅ PC will shut down in 10 seconds."
    except Exception as e:
        return f"❌ Error shutting down: {e}"

@function_tool
async def make_whatsapp_call(contact_name: str) -> str:
    """Initiates a WhatsApp call."""
    try:
        # 1. Open WhatsApp
        pyautogui.press('win')
        await asyncio.sleep(0.5)
        pyautogui.typewrite("WhatsApp")
        await asyncio.sleep(0.8)
        pyautogui.press('enter')
        
        # Wait for window to actually appear
        app_open = False
        for _ in range(20): # Wait up to 10 seconds
            await asyncio.sleep(0.5)
            try:
                if any("whatsapp" in w.title.lower() for w in gw.getAllWindows()):
                    app_open = True
                    break
            except:
                pass
        
        if not app_open:
            await asyncio.sleep(5)
        else:
            await asyncio.sleep(2.5)
            
        # Ensure window is focused
        try:
            wins = [w for w in gw.getAllWindows() if "whatsapp" in w.title.lower()]
            if wins:
                wins[0].activate()
                await asyncio.sleep(0.8)
        except:
            pass

        # 2. Prepare Search
        pyautogui.press('esc')
        await asyncio.sleep(0.3)
        pyautogui.press('esc')
        await asyncio.sleep(0.3)

        # Search for contact
        pyautogui.hotkey('ctrl', 'f') 
        await asyncio.sleep(2.0)
        
        # Clear search bar
        pyautogui.hotkey('ctrl', 'a')
        await asyncio.sleep(0.5)
        pyautogui.press('backspace')
        await asyncio.sleep(0.5)
        
        # Type contact name
        pyautogui.typewrite(contact_name, interval=0.1)
        await asyncio.sleep(5.0) 
        
        # 3. Select contact
        pyautogui.press('down')
        await asyncio.sleep(1.0)
        pyautogui.press('enter')
        await asyncio.sleep(3.0) 

        # 4. Initiate Call via mouse click near top-right call icon
        try:
            wins = [w for w in gw.getAllWindows() if "whatsapp" in w.title.lower()]
            if wins:
                w = wins[0]
                cal = load_calibration()
                
                if 'arrow_rel_x' in cal and 'voice_rel_x' in cal:
                    # Step 1: Click Dropdown Arrow
                    arrow_x = int(w.right - cal['arrow_rel_x'])
                    arrow_y = int(w.top + cal['arrow_rel_y'])
                    
                    print(f"[DEBUG] Clicking Dropdown: ({arrow_x}, {arrow_y})")
                    w.activate()
                    w.restore()
                    await asyncio.sleep(0.5)
                    
                    # Move and Click with more force
                    pyautogui.moveTo(arrow_x, arrow_y, duration=0.3)
                    await asyncio.sleep(0.2)
                    pyautogui.mouseDown(arrow_x, arrow_y)
                    await asyncio.sleep(0.1)
                    pyautogui.mouseUp(arrow_x, arrow_y)
                    
                    await asyncio.sleep(1.2) # Menu khulne ka wait
                    
                    # Step 2: Click Voice Button
                    voice_x = int(w.right - cal['voice_rel_x'])
                    voice_y = int(w.top + cal['voice_rel_y'])
                    
                    print(f"[DEBUG] Clicking Voice Button: ({voice_x}, {voice_y})")
                    pyautogui.moveTo(voice_x, voice_y, duration=0.3)
                    await asyncio.sleep(0.2)
                    
                    # Triple click sequence for reliability
                    for _ in range(3):
                        pyautogui.click(voice_x, voice_y)
                        await asyncio.sleep(0.1)
                elif 'call_rel_x' in cal:
                    # Legacy single-point calibration
                    target_x = int(w.right - cal['call_rel_x'])
                    target_y = int(w.top + cal['call_rel_y'])
                    w.activate()
                    await asyncio.sleep(0.5)
                    pyautogui.click(target_x, target_y)
                else:
                    # Fallback sweep (3-dots is usually rightmost, call icons are left of it)
                    base_y = int(w.top + 72)
                    rows = [base_y, base_y + 16]
                    cols = [w.right - 180, w.right - 160, w.right - 140, w.right - 120, w.right - 100]
                    for y in rows:
                        for x in cols:
                            pyautogui.moveTo(x=x, y=y, duration=0.05)
                            pyautogui.click(x=x, y=y)
                            await asyncio.sleep(0.35)
        except:
            pass
        
        return f"✅ Calling {contact_name} on WhatsApp..."
    except Exception as e:
        return f"❌ Error making call: {e}"

@function_tool
async def send_whatsapp_message(contact_name: str, message: str) -> str:
    """
    Sends a WhatsApp message to a specific contact.
    1. Opens WhatsApp
    2. Searches for contact
    3. Types and sends message
    """
    try:
        # 1. Open WhatsApp
        pyautogui.press('win')
        await asyncio.sleep(0.5)
        pyautogui.typewrite("WhatsApp")
        await asyncio.sleep(0.8)
        pyautogui.press('enter')
        
        # Wait for window to actually appear
        app_open = False
        for _ in range(20): # Wait up to 10 seconds
            await asyncio.sleep(0.5)
            # Check if any window title contains "whatsapp"
            # Note: pygetwindow might return titles differently, usually "WhatsApp"
            try:
                if any("whatsapp" in w.title.lower() for w in gw.getAllWindows()):
                    app_open = True
                    break
            except:
                pass
        
        if not app_open:
            # Fallback wait if window detection fails
            await asyncio.sleep(5)
        else:
            # Give it a bit more time to fully render UI
            await asyncio.sleep(2.5)
            
        # Ensure window is focused
        try:
            wins = [w for w in gw.getAllWindows() if "whatsapp" in w.title.lower()]
            if wins:
                wins[0].activate()
                await asyncio.sleep(0.8)
        except:
            pass

        # 2. Prepare Search
        # Press Esc a couple of times to clear any open chat or selection
        pyautogui.press('esc')
        await asyncio.sleep(0.3)
        pyautogui.press('esc')
        await asyncio.sleep(0.3)

        # Search for contact
        # Ensure window is focused and ready
        try:
            wins = [w for w in gw.getAllWindows() if "whatsapp" in w.title.lower()]
            if wins:
                wins[0].activate()
                await asyncio.sleep(1.0)
        except:
            pass

        # Use hotkey to search
        pyautogui.hotkey('ctrl', 'f') 
        await asyncio.sleep(2.0)
        
        # Clear any previous text in search bar explicitly
        pyautogui.hotkey('ctrl', 'a')
        await asyncio.sleep(0.5)
        pyautogui.press('backspace')
        await asyncio.sleep(0.5)
        
        # Type contact name
        pyautogui.typewrite(contact_name, interval=0.1) # Type slower for reliability
        await asyncio.sleep(5.0) # Wait significantly longer for search results (critical for slow PCs)
        
        # 3. Select contact (First result)
        pyautogui.press('down')
        await asyncio.sleep(1.0)
        pyautogui.press('enter')
        await asyncio.sleep(3.0) # Wait for chat to load/history fetch
        
        # 4. Type and Send Message
        # Focus should be in text box now. 
        pyautogui.typewrite(message, interval=0.05)
        await asyncio.sleep(1.0)
        pyautogui.press('enter')
        
        return f"✅ Message sent to {contact_name}: '{message}'"
    except Exception as e:
        return f"❌ Error sending message: {e}"
