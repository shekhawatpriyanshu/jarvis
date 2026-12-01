import pyautogui
import time
import sys
import webbrowser
import subprocess
import pygetwindow as gw
import cv2
import numpy as np
try:
    import pywhatkit
except ImportError:
    pywhatkit = None

def log(text):
    """Just log without TTS"""
    print(f"🎯 Automation: {text}")

class JarvisAutomation:
    def __init__(self):
        self.supported_apps = ["youtube", "spotify", "instagram", "facebook", "telegram", "x", "twitter", "discord", "snapchat"]
        # Common search shortcuts for desktop apps
        self.search_shortcuts = {
            "spotify": ["ctrl", "l"],
            "telegram": ["ctrl", "f"],
            "discord": ["ctrl", "k"],
            "youtube": ["/"],  # If using the PWA/Desktop app
            "default": ["ctrl", "f"]
        }
        # Window title aliases to help detect already-open apps
        self.window_title_aliases = {
            "spotify": ["spotify"],
            "youtube": ["youtube"],
            "telegram": ["telegram"],
            "discord": ["discord"],
            "instagram": ["instagram"],
            "facebook": ["facebook"],
            "twitter": ["twitter", "x"],
            "snapchat": ["snapchat"]
        }

    def process_command(self, command):
        """
        Step 1: Command Analysis
        Example command: "Open Spotify and search for Starboy"
        """
        command = command.lower()
        
        # Security Check: WhatsApp Exclusion
        # if "whatsapp" in command:
        #     log("WhatsApp automation is disabled for security and privacy reasons.")
        #     return

        # Extract App and Query
        target_app = None
        for app in self.supported_apps:
            if app in command:
                target_app = app
                break
        
        if not target_app:
            log("Could not identify a supported application.")
            return

        # Extract search query (content after 'search for' or 'play')
        query = ""
        if "search for" in command:
            query = command.split("search for")[-1].strip()
        elif "play" in command:
            query = command.split("play")[-1].strip()
        elif "open" in command:
            query = ""  # Just open the app
        
        self.execute_automation(target_app, query)

    def execute_automation(self, app_name, query):
        # Special handling for YouTube via pywhatkit (Browser/URL based)
        if app_name == "youtube" and pywhatkit:
            log(f"🚀 Opening YouTube via URL/Chrome: '{query}'")
            try:
                if query:
                    pywhatkit.playonyt(query) # type: ignore
                    log(f"✅ YouTube video '{query}' playing in browser")
                else:
                    webbrowser.open("https://www.youtube.com")
                    log("✅ YouTube opened in browser")
                return
            except Exception as e:
                log(f"⚠️ PyWhatKit failed: {e}. Falling back to Desktop App control.")

        log(f"🚀 Step 1: Opening {app_name} from Windows Start Menu...")

        try:
            # First: check whether the app already has an open window. If so, activate it
            existing_win = None
            try:
                for w in gw.getAllWindows():
                    try:
                        if w.title and app_name.lower() in w.title.lower():
                            existing_win = w
                            break
                    except Exception:
                        continue
            except Exception:
                existing_win = None

            if existing_win:
                log(f"📌 Found existing window: '{existing_win.title}' - activating it")
                try:
                    existing_win.activate()
                except Exception:
                    try:
                        existing_win.minimize(); time.sleep(0.1); existing_win.maximize()
                    except Exception:
                        pass
                # Try to focus the window by clicking its center (helps ensure shortcuts go to the app)
                try:
                    cx = existing_win.left + int(existing_win.width/2)
                    cy = existing_win.top + int(existing_win.height/2)
                    pyautogui.click(cx, cy)
                except Exception:
                    pass
                time.sleep(1.2)
                opened_now = False
                log(f"✅ Activated existing {app_name} window")
            else:
                # Not already open — open from Start Menu
                opened_now = True
                log(f"💻 Searching for {app_name} in Start Menu")
                pyautogui.press('win')
                time.sleep(0.8)

                # Use clipboard paste for reliability
                try:
                    import pyperclip
                    pyperclip.copy(app_name)
                    pyautogui.hotkey('ctrl', 'v')
                except Exception:
                    # Fallback to typing
                    pyautogui.typewrite(app_name, interval=0.05)
                time.sleep(1.5)

                pyautogui.press('enter')
                time.sleep(5)  # Wait for app to fully load
                log(f"✅ Step 1 Complete: {app_name} is now open")

            # If there is a query, perform in-app search (works whether we opened just now or activated existing window)
            if query:
                log(f"🔍 Step 2: Searching for '{query}' in {app_name}")

                # Trigger app-specific search shortcut
                shortcut = self.search_shortcuts.get(app_name, self.search_shortcuts["default"])
                try:
                    if len(shortcut) > 1:
                        pyautogui.hotkey(*shortcut)
                    else:
                        pyautogui.press(shortcut[0])
                except Exception:
                    # If shortcut fails, try common ones
                    try:
                        pyautogui.hotkey('ctrl', 'f')
                    except Exception:
                        pass

                time.sleep(0.5)

                # Paste the query into the search field (or type if clipboard unavailable)
                try:
                    import pyperclip
                    pyperclip.copy(query)
                    pyautogui.hotkey('ctrl', 'v')
                except Exception:
                    pyautogui.typewrite(query, interval=0.02)

                time.sleep(0.3)
                # Press Enter to run the search (many apps behave on Enter)
                pyautogui.press('enter')
                time.sleep(2.0)

                log(f"🎵 Step 3: Navigating to first result")
                # Navigate to first result and select it
                if app_name == "spotify":
                    # For Spotify: try to activate their window specifically
                    try:
                        wins = gw.getWindowsWithTitle('Spotify') or gw.getWindowsWithTitle('spotify')
                        if wins:
                            win = wins[0]
                            try:
                                win.activate()
                            except Exception:
                                try:
                                    win.minimize(); time.sleep(0.1); win.maximize()
                                except Exception:
                                    pass
                            time.sleep(0.8)
                    except Exception:
                        pass
                    
                    # Wait for results to load
                    time.sleep(2.0)
                    
                    # Navigate to Top Result (Reduced to 1 Tab based on feedback)
                    # 0 Tabs = Search Input
                    # 1 Tab  = Top Result Card (usually)
                    pyautogui.press('tab')
                    time.sleep(0.5)
                    pyautogui.press('enter')
                    
                    # Wait for potential page load
                    time.sleep(2.0)

                    # Hybrid Strategy: Mouse Click for Play Button
                    # Keyboard focus (Tab) is unreliable on the new page (jumps to sidebar).
                    # We will click the "Green Play Button" which is usually at a fixed relative position.
                    
                    try:
                        # Refresh window coordinates
                        wins = gw.getWindowsWithTitle('Spotify') or gw.getWindowsWithTitle('spotify')
                        if wins:
                            win = wins[0]
                            if win.isMinimized:
                                win.restore()
                            try:
                                win.activate()
                            except:
                                pass
                            
                            # 🟢 Visual Detection Strategy (Smart Click)
                            # Instead of blind coordinates, we scan for the "Spotify Green" button.
                            log("👀 Analyzing screen for Play Button...")
                            found_target = self.find_spotify_green_button(win)
                            
                            if found_target:
                                log(f"✅ Visual Detection Success: Play Button found at {found_target}")
                                pyautogui.moveTo(found_target[0], found_target[1], duration=0.3)
                                pyautogui.click()
                                time.sleep(0.3)
                            else:
                                log("⚠️ Visual detection failed. Using fallback coordinates.")
                                # Fallback: Coordinates for Big Green Play Button
                                # User Feedback: Previous click (0.19) hit the "second picture" (Shuffle/Icon) to the right.
                                # We need to shift LEFT.
                                # 0.19 -> ~365px. Shuffle is there.
                                # Green Button is likely around ~290-310px (0.15 - 0.16).
                                
                                play_targets = [
                                    (0.155, 0.44), # Shifted Left and Center-ish
                                    (0.160, 0.44)  # Slightly right of that
                                ]
                                
                                for px, py in play_targets:
                                    target_x = win.left + int(win.width * px)
                                    target_y = win.top + int(win.height * py)
                                    pyautogui.moveTo(target_x, target_y, duration=0.3)
                                    pyautogui.click()
                                    time.sleep(0.3)
                    except Exception as e:
                        log(f"⚠️ Spotify Mouse Click Failed: {e}")

                    # Fallback: Spacebar (sometimes toggles play)
                    pyautogui.press('space')

                elif app_name == "discord":
                    # For Discord: try to activate their window specifically
                    try:
                        wins = gw.getWindowsWithTitle('Discord') or gw.getWindowsWithTitle('discord')
                        if wins:
                            win = wins[0]
                            try:
                                win.activate()
                            except Exception:
                                try:
                                    win.minimize(); time.sleep(0.1); win.maximize()
                                except Exception:
                                    pass
                            time.sleep(0.8)
                    except Exception:
                        pass
                    # After search, try to focus results and play first match
                    time.sleep(0.6)
                    # After search, try to click the first result (more reliable than tabs)
                    clicked = False
                    try:
                        wins = gw.getWindowsWithTitle('Discord') or gw.getWindowsWithTitle('discord')
                        win = wins[0] if wins else existing_win if 'existing_win' in locals() else None
                    except Exception:
                        win = existing_win if 'existing_win' in locals() else None

                    try:
                        clicked = self._click_first_result(app_name, win)
                    except Exception:
                        clicked = False

                    if not clicked:
                        # Fallback to keyboard navigation if click fails
                        try:
                            pyautogui.press('tab')
                            time.sleep(0.15)
                            pyautogui.press('tab')
                            time.sleep(0.15)
                        except Exception:
                            pass
                        pyautogui.press('down')
                        time.sleep(0.2)
                        pyautogui.press('enter')
                        time.sleep(0.6)
                        # Ensure playback (space toggles play/pause)
                        pyautogui.press('space')
                    else:
                        # click helper already attempted Enter+Space; small wait
                        time.sleep(0.3)
                elif app_name in ["youtube", "instagram", "facebook", "twitter", "x"]:
                    time.sleep(1)
                    # For YouTube: try clicking the first result thumbnail
                    if app_name == "youtube":
                        try:
                            wins = gw.getWindowsWithTitle('YouTube') or gw.getWindowsWithTitle('youtube')
                            win = wins[0] if wins else existing_win if 'existing_win' in locals() else None
                        except Exception:
                            win = existing_win if 'existing_win' in locals() else None
                        
                        clicked = False
                        try:
                            clicked = self._click_first_result(app_name, win)
                        except Exception:
                            clicked = False
                        
                        if clicked:
                            # After clicking result and waiting for video to load, use Space to play
                            time.sleep(1.5)
                            pyautogui.press('space')
                        else:
                            # Fallback to keyboard
                            pyautogui.press('tab')
                            time.sleep(0.5)
                            pyautogui.press('enter')
                            time.sleep(1.5)
                            pyautogui.press('space')
                    else:
                        # For other web apps, use keyboard navigation
                        pyautogui.press('tab')
                        time.sleep(0.5)
                        pyautogui.press('enter')
                else:
                    time.sleep(1)
                    pyautogui.press('down')
                    time.sleep(0.5)
                    pyautogui.press('enter')

                time.sleep(2)
                log(f"✅ Task Complete: '{query}' is now playing on {app_name}")
            else:
                log(f"✅ {app_name} opened successfully")
                
        except Exception as e:
            log(f"❌ Error: {str(e)}")
            # Try fallback method once
            try:
                self._execute_automation_fallback(app_name, query)
            except Exception as e2:
                log(f"❌ Fallback also failed: {e2}")

    def find_spotify_green_button(self, win):
        """
        Uses Computer Vision (OpenCV) to find the 'Green Play Button' on the Spotify window.
        Returns (x, y) coordinates of the center of the button, or None if not found.
        """
        try:
            # Capture screenshot of the window region
            # PyAutoGUI screenshot returns an RGB Pillow Image
            region = (win.left, win.top, win.width, win.height)
            screenshot = pyautogui.screenshot(region=region)
            
            # Convert to numpy array (RGB)
            img = np.array(screenshot)
            
            # Convert RGB to BGR (OpenCV expects BGR)
            img_bgr = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
            
            # Convert to HSV for better color segmentation
            hsv = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV)
            
            # Define Spotify Green Range in HSV
            # Spotify Green RGB: (30, 215, 96)
            # HSV approx: H=70 (out of 180), S=219, V=215
            # Range: H[50-90], S[100-255], V[100-255]
            # We want to be strict on Hue to avoid other greens, but flexible on S/V
            lower_green = np.array([40, 100, 100])
            upper_green = np.array([90, 255, 255])
            
            # Create mask
            mask = cv2.inRange(hsv, lower_green, upper_green)
            
            # Find contours
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            best_target = None
            max_area = 0
            
            for cnt in contours:
                area = cv2.contourArea(cnt)
                # Filter noise (too small) and huge backgrounds (too big)
                # Play button is usually a medium sized circle.
                # In 1080p, it's roughly 50x50 pixels -> Area ~2500
                if area > 400 and area < 6000:
                    x, y, w, h = cv2.boundingRect(cnt)
                    # Aspect ratio check (should be roughly square/circle)
                    aspect_ratio = float(w)/h
                    if 0.7 < aspect_ratio < 1.3:
                        if area > max_area:
                            max_area = area
                            # Calculate center relative to window
                            center_x = win.left + x + w//2
                            center_y = win.top + y + h//2
                            best_target = (center_x, center_y)
            
            return best_target
        except Exception as e:
            log(f"Error in visual detection: {e}")
            return None
    
    def _execute_automation_fallback(self, app_name, query):
        """Fallback method without clipboard"""
        log(f"🚀 Opening {app_name} (fallback mode)...")
        
        try:
            pyautogui.press('win')
            time.sleep(0.8)
            
            # Type slowly for better compatibility
            for char in app_name:
                pyautogui.typewrite(char, interval=0.05)
            
            time.sleep(1)
            pyautogui.press('enter')
            time.sleep(5)
            
            if query:
                log(f"🔍 Searching for: {query}")
                shortcut = self.search_shortcuts.get(app_name, self.search_shortcuts["default"])
                
                if len(shortcut) > 1:
                    pyautogui.hotkey(*shortcut)
                else:
                    pyautogui.press(shortcut[0])
                
                time.sleep(1)
                
                # Type query slowly
                for char in query:
                    pyautogui.typewrite(char, interval=0.02)
                
                time.sleep(0.5)
                pyautogui.press('enter')
                time.sleep(4)
                
                log(f"🎵 Selecting first result")
                # Select and play first result
                if app_name in ["spotify", "discord"]:
                    pyautogui.press('down')
                    time.sleep(0.5)
                else:
                    pyautogui.press('tab')
                    time.sleep(0.5)
                
                pyautogui.press('enter')
                time.sleep(2)
                
                log(f"✅ Search completed for {query}")
            else:
                log(f"✅ {app_name} opened successfully")
        except Exception as e:
            log(f"❌ Fallback Error: {str(e)}")

    def _click_first_result(self, app_name, win):
        """Try to click the first search result inside an app window using window-relative coordinates.
        Returns True if a click was issued, False otherwise.
        """
        try:
            if not win:
                return False

            # Heuristics per-app: try several offsets to increase reliability
            offsets = []
            if app_name == "spotify":
                # Spotify search results appear roughly center-left to center
                offsets = [(0.30, 0.35), (0.35, 0.45), (0.45, 0.45)]
            elif app_name == "youtube":
                # YouTube: click video thumbnail in search results (grid position: 25-35% left, 40-50% down from top)
                offsets = [(0.30, 0.42), (0.32, 0.45), (0.28, 0.40)]
            else:
                offsets = [(0.40, 0.35), (0.45, 0.45)]

            for ox, oy in offsets:
                try:
                    click_x = win.left + int(win.width * ox)
                    click_y = win.top + int(win.height * oy)
                    log(f"📍 Clicking at ({click_x}, {click_y}) - offset ({ox}, {oy})")
                    pyautogui.moveTo(click_x, click_y, duration=0.18)
                    pyautogui.click()
                    time.sleep(0.35)
                    # After clicking the result, try to click a nearby play button
                    play_offsets = []
                    if app_name == "spotify":
                        # try typical play button areas (row play button, image overlay)
                        play_offsets = [(0.08, 0.35), (0.20, 0.35), (0.28, 0.40)]
                    elif app_name == "youtube":
                        # YouTube: after clicking thumbnail, wait for video to load then use Space to play
                        time.sleep(2.5)  # Extra wait for video page to load
                        # Use keyboard instead of mouse click for YouTube (more reliable)
                        play_offsets = []  # No mouse play offsets for YouTube; use Space below
                    else:
                        play_offsets = [(0.50, 0.60)]

                    played = False
                    for pox, poy in play_offsets:
                        try:
                            px = win.left + int(win.width * pox)
                            py = win.top + int(win.height * poy)
                            pyautogui.moveTo(px, py, duration=0.12)
                            pyautogui.click()
                            time.sleep(0.35)
                            # send space as extra attempt to trigger playback
                            pyautogui.press('space')
                            time.sleep(0.25)
                            played = True
                            break
                        except Exception:
                            continue

                    if not played:
                        # Fallback: try Enter then Space
                        try:
                            pyautogui.press('enter')
                            time.sleep(0.25)
                            pyautogui.press('space')
                        except Exception:
                            pass
                    time.sleep(0.4)
                    return True
                except Exception:
                    continue

            return False
        except Exception:
            return False

# --- EXECUTION ---
if __name__ == "__main__":
    jarvis = JarvisAutomation()
    
    log("🎵 Application Automation Ready")
    log("Supported apps: " + ", ".join(jarvis.supported_apps))
    
    # Test command
    user_input = input("\n🎤 Enter Command (e.g., 'Open Spotify and search for Blinding Lights'): ") 
    
    if user_input.strip():
        jarvis.process_command(user_input)
    else:
        log("No command entered")