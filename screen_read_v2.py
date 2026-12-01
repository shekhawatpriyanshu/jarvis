#!/usr/bin/env python3
"""
Screen Reader v2 - Enhanced version with better OCR and text selection support
FIXES:
  - monitor.model -> monitor.client (crash fix)
  - asyncio.get_event_loop() -> asyncio.get_running_loop()
  - read_screen_content_visually uses monitor.client correctly
  - debug screenshots now capped to avoid disk flood
"""

import threading
import time
import numpy as np
import cv2
import mss
from PIL import Image
import pytesseract
from livekit.agents import function_tool
import os
from datetime import datetime
import re
import google.genai as genai
import ctypes
import pyautogui

try:
    import pyperclip
    HAS_CLIPBOARD = True
except ImportError:
    HAS_CLIPBOARD = False

import shutil

def find_tesseract():
    env_path = os.getenv('TESSERACT_CMD')
    if env_path and os.path.exists(env_path):
        return env_path
    if shutil.which("tesseract"):
        return "tesseract"
    common_paths = [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe")
    ]
    for p in common_paths:
        if os.path.exists(p):
            return p
    try:
        import winreg
        for hive in [winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER]:
            try:
                with winreg.OpenKey(hive, r"SOFTWARE\Tesseract-OCR") as key:
                    path, _ = winreg.QueryValueEx(key, "InstallPath")
                    exe_path = os.path.join(path, "tesseract.exe")
                    if os.path.exists(exe_path):
                        return exe_path
            except:
                pass
    except Exception:
        pass
    return None

tess_path = find_tesseract()
if tess_path:
    pytesseract.pytesseract.tesseract_cmd = tess_path
else:
    print("Warning: Tesseract-OCR not found. Screen reading features may fail.")

import tempfile
DEBUG_FOLDER = os.path.join(tempfile.gettempdir(), "myra_screen_debug")
LOG_FILE = os.path.join(DEBUG_FOLDER, "screen_reader.log")
os.makedirs(DEBUG_FOLDER, exist_ok=True)


def log_message(msg):
    timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
    full_msg = f"[{timestamp}] {msg}"
    print(full_msg)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(full_msg + "\n")
    except:
        pass


class ScreenReader:
    def __init__(self):
        self.running = False
        self.thread = None
        self.last_text = ""
        self.last_selected_text = ""
        self.lock = threading.Lock()
        self.debug_counter = 0
        # FIX: cap debug screenshots to avoid disk flood
        self.max_debug_screenshots = 20
        log_message("[ScreenReader] ✅ Initialized with enhanced OCR")

    def start(self):
        if self.running:
            log_message("[ScreenReader] ⚠️ Already running")
            return
        self.running = True
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()
        log_message("[ScreenReader] 🟢 Started monitoring screen")

    def stop(self):
        if not self.running:
            log_message("[ScreenReader] ⚠️ Not running")
            return
        self.running = False
        if self.thread:
            self.thread.join(timeout=2.0)
            self.thread = None
        log_message("[ScreenReader] 🔴 Stopped")

    def _preprocess_enhanced(self, image):
        try:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            denoised = cv2.fastNlMeansDenoising(gray, h=10, templateWindowSize=7, searchWindowSize=21)
            h, w = denoised.shape
            if max(h, w) < 1200:
                scale = 2
                denoised = cv2.resize(denoised, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
            clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
            enhanced = clahe.apply(denoised)
            thresh = cv2.adaptiveThreshold(enhanced, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                           cv2.THRESH_BINARY, 11, 2)
            return thresh
        except Exception as e:
            log_message(f"[ScreenReader] ⚠️ Preprocessing error: {e}")
            return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    def _ocr_enhanced(self, image):
        try:
            processed = self._preprocess_enhanced(image)
            pil_img = Image.fromarray(processed)
            config = "--oem 3 --psm 3 -l eng"
            text = pytesseract.image_to_string(pil_img, config=config)
            return text.strip()
        except Exception as e:
            log_message(f"[ScreenReader] ❌ OCR error: {e}")
            return ""

    def _clean_text(self, text):
        if not text or len(text) < 3:
            return ""
        lines = []
        for line in text.splitlines():
            line = line.strip()
            if line and len(line) > 2 and any(c.isalpha() or c.isdigit() for c in line):
                lines.append(line)
        result = "\n".join(lines).strip()
        result = re.sub(r'\n\n+', '\n', result)
        return result

    def get_selected_text(self):
        try:
            if HAS_CLIPBOARD:
                try:
                    pyperclip.copy("")
                    time.sleep(0.05)
                    pyautogui.hotkey('ctrl', 'c')
                    time.sleep(0.1)
                    selected = pyperclip.paste()
                    if selected and len(selected) > 0:
                        self.last_selected_text = selected
                        log_message(f"[ScreenReader] 📋 Got selected text: {selected[:100]}")
                        return selected
                except Exception as e:
                    log_message(f"[ScreenReader] ⚠️ Ctrl+C simulation failed: {e}")
                    selected = pyperclip.paste()
                    if selected:
                        return selected
        except Exception as e:
            log_message(f"[ScreenReader] ⚠️ Could not get clipboard: {e}")
        return None

    def _loop(self):
        try:
            sct = mss.mss()
            monitors = sct.monitors
            log_message(f"[ScreenReader] Found {len(monitors)} monitors")
            monitor = monitors[1] if len(monitors) > 1 else monitors[0]
            log_message(f"[ScreenReader] Using monitor: {monitor['width']}x{monitor['height']}")

            counter = 0
            consecutive_same = 0

            while self.running:
                try:
                    counter += 1
                    screenshot = sct.grab(monitor)
                    frame = np.array(screenshot)
                    if frame.shape[2] == 4:
                        frame = cv2.cvtColor(frame, cv2.COLOR_RGBA2BGR)

                    raw_text = self._ocr_enhanced(frame)
                    cleaned_text = self._clean_text(raw_text)

                    # FIX: Only save debug screenshots up to max limit
                    if counter % 10 == 0 and self.debug_counter < self.max_debug_screenshots:
                        debug_path = os.path.join(DEBUG_FOLDER, f"screen_{counter:04d}.png")
                        cv2.imwrite(debug_path, frame)
                        self.debug_counter += 1

                    if cleaned_text:
                        if cleaned_text == self.last_text:
                            consecutive_same += 1
                        else:
                            consecutive_same = 0
                            self.last_text = cleaned_text
                            text_preview = cleaned_text[:150].replace("\n", " | ")
                            log_message(f"[ScreenReader] 📖 NEW TEXT:\n{text_preview}")
                    else:
                        consecutive_same = 0

                    if counter % 15 == 0:
                        status = "✓ text found" if cleaned_text else "✗ no text"
                        log_message(f"[ScreenReader] Status ({counter}): {status}")

                    time.sleep(0.5)

                except Exception as e:
                    log_message(f"[ScreenReader] ❌ Loop error: {e}")
                    time.sleep(1.0)

        except Exception as e:
            log_message(f"[ScreenReader] ❌ Fatal error: {e}")
        finally:
            self.running = False


_reader = None
_visual_monitor = None


def get_reader():
    global _reader
    if _reader is None:
        _reader = ScreenReader()
    return _reader


def get_visual_monitor():
    global _visual_monitor
    if _visual_monitor is None:
        _visual_monitor = VisualMonitor()
    return _visual_monitor


def get_active_window_title():
    try:
        hwnd = ctypes.windll.user32.GetForegroundWindow()
        length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
        buff = ctypes.create_unicode_buffer(length + 1)
        ctypes.windll.user32.GetWindowTextW(hwnd, buff, length + 1)
        return buff.value
    except:
        return ""


class VisualMonitor:
    def __init__(self):
        self.running = False
        self.thread = None
        self.latest_description = ""
        self.current_window_title = ""
        self.last_api_call_time = 0
        self.api_key = os.getenv("GOOGLE_API_KEY")
        # FIX: use self.client consistently (was self.model in some places)
        self.client = None
        self.model_name = 'gemini-2.0-flash-exp'

        if self.api_key:
            try:
                self.client = genai.Client(api_key=self.api_key)
                log_message(f"[VisualMonitor] ✅ Gemini Vision Initialized ({self.model_name})")
            except Exception as e:
                log_message(f"[VisualMonitor] ❌ Init Error: {e}")
        else:
            log_message("[VisualMonitor] ⚠️ No GOOGLE_API_KEY found")

    def start(self):
        if self.running:
            return
        if not self.client:
            log_message("[VisualMonitor] ❌ Cannot start: client not initialized")
            return
        self.running = True
        self.thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.thread.start()
        log_message("[VisualMonitor] 🟢 Started continuous visual monitoring")

    def stop(self):
        self.running = False
        if self.thread:
            self.thread.join(timeout=2.0)

    def _monitor_loop(self):
        sct = mss.mss()
        monitors = sct.monitors
        monitor = monitors[1] if len(monitors) > 1 else monitors[0]

        self.last_api_call_time = 0
        self.current_window_title = ""

        while self.running:
            try:
                active_title = get_active_window_title()
                now = time.time()
                should_refresh = False

                if active_title != self.current_window_title:
                    self.current_window_title = active_title
                    if now - self.last_api_call_time > 5.0:
                        should_refresh = True
                        log_message(f"[VisualMonitor] 🔄 Window changed to '{active_title[:30]}' - Refreshing")

                if now - self.last_api_call_time > 15.0:
                    should_refresh = True

                if not should_refresh:
                    time.sleep(1.0)
                    continue

                screenshot = sct.grab(monitor)
                img = Image.frombytes("RGB", screenshot.size, screenshot.bgra, "raw", "BGRX")
                img.thumbnail((1024, 1024))

                prompt = (
                    f"Active Window: '{self.current_window_title}'. "
                    "Analyze this screen content. "
                    "CRITICAL: If there is ANY readable text (document, chat, code, browser article), YOU MUST EXTRACT AND SUMMARIZE IT. "
                    "Do not just say 'there is text'. READ IT. "
                    "If it is a video/image with NO text, describe the visual scene (people, objects). "
                    "If both text and visuals are present, prioritize the TEXT content unless it's clearly a video player."
                )

                # FIX: use self.client.models.generate_content (not self.model)
                response = self.client.models.generate_content(
                    model=self.model_name,
                    contents=[prompt, img]
                )
                text = response.text.strip()

                if text:
                    self.latest_description = text
                    self.last_api_call_time = time.time()

            except Exception as e:
                if "429" in str(e):
                    log_message("[VisualMonitor] ⚠️ Quota Exceeded. Pausing 60s...")
                    time.sleep(60.0)
                elif "404" in str(e) and "models/" in str(e):
                    pass
                else:
                    log_message(f"[VisualMonitor] ⚠️ Loop Error: {e}")
                    time.sleep(5.0)

    def get_context(self):
        live_title = get_active_window_title()
        if not live_title:
            live_title = "Unknown Window"
        return f"[Active Window: {live_title}] {self.latest_description}"


@function_tool
async def start_screen_reader() -> str:
    """Start reading text AND visual content from the screen continuously"""
    try:
        reader = get_reader()
        reader.start()
        monitor = get_visual_monitor()
        monitor.start()
        log_message("[Tool] start_screen_reader - Starting Visual & Text monitoring")
        return "✅ Screen monitoring started (Vision + Text). I am now watching the screen continuously."
    except Exception as e:
        error = f"❌ Error: {str(e)}"
        log_message(f"[Tool] start_screen_reader ERROR: {error}")
        return error


@function_tool
async def stop_screen_reader() -> str:
    """Stop reading from screen"""
    try:
        reader = get_reader()
        reader.stop()
        monitor = get_visual_monitor()
        monitor.stop()
        log_message("[Tool] stop_screen_reader called")
        return "✅ Screen monitoring stopped"
    except Exception as e:
        error = f"❌ Error: {str(e)}"
        log_message(f"[Tool] stop_screen_reader ERROR: {error}")
        return error


@function_tool
async def get_screen_text() -> str:
    """Get text from current screen - DIRECT CAPTURE"""
    try:
        log_message("[Tool] get_screen_text called - capturing screen NOW")
        sct = mss.mss()
        monitors = sct.monitors
        monitor = monitors[1] if len(monitors) > 1 else monitors[0]
        screenshot = sct.grab(monitor)
        frame = np.array(screenshot)
        if frame.shape[2] == 4:
            frame = cv2.cvtColor(frame, cv2.COLOR_RGBA2BGR)

        temp_reader = ScreenReader()
        raw_text = temp_reader._ocr_enhanced(frame)
        cleaned_text = temp_reader._clean_text(raw_text)

        if cleaned_text and len(cleaned_text.strip()) > 10:
            preview = cleaned_text[:300].replace("\n", " | ")
            log_message(f"[Tool] ✅ Screen text captured: {preview}")
            return f"📄 Screen content:\n\n{cleaned_text}"
        else:
            log_message("[Tool] ⚠️ Screen appears empty or very little text")
            return "📄 ⚠️ Screen appears empty or has very little text to read."
    except Exception as e:
        error = f"❌ Error: {str(e)}"
        log_message(f"[Tool] get_screen_text ERROR: {error}")
        import traceback
        log_message(traceback.format_exc())
        return error


@function_tool
async def get_visual_context() -> str:
    """Get the current visual status of the screen. Instant response from background monitor."""
    try:
        monitor = get_visual_monitor()
        context = monitor.get_context()
        if not context:
            return "Visual monitor is initializing or screen is blank."
        log_message(f"[Tool] get_visual_context: {context[:50]}...")
        return f"👀 VISUAL CONTEXT (Realtime): {context}"
    except Exception as e:
        return f"❌ Error: {str(e)}"


@function_tool
async def read_screen_content_visually() -> str:
    """Use Vision AI to READ and TRANSCRIBE text from screen (documents, articles, code)."""
    try:
        log_message("[Tool] read_screen_content_visually called")
        monitor = get_visual_monitor()

        # FIX: check monitor.client (not monitor.model)
        if not monitor.client:
            return "❌ Vision model not initialized (check GOOGLE_API_KEY)"

        sct = mss.mss()
        monitors = sct.monitors
        monitor_idx = 1 if len(monitors) > 1 else 0
        screenshot = sct.grab(monitors[monitor_idx])
        img = Image.frombytes("RGB", screenshot.size, screenshot.bgra, "raw", "BGRX")
        img.thumbnail((1024, 1024))

        prompt = (
            f"Active Window: '{monitor.current_window_title}'. "
            "The user explicitly asked to READ this screen. "
            "Transcribe the visible text content verbatim if possible, or provide a detailed summary of what is written. "
            "Ignore UI elements. Focus on the main document/article/chat text."
        )

        # FIX: use monitor.client.models.generate_content
        response = monitor.client.models.generate_content(
            model=monitor.model_name,
            contents=[prompt, img]
        )
        text = response.text.strip()

        log_message(f"[Tool] ✅ Visual Read Result: {text[:100]}...")
        return f"📖 SCREEN TEXT CONTENT:\n{text}"

    except Exception as e:
        return f"❌ Error reading screen: {str(e)}"


@function_tool
async def get_selected_text() -> str:
    """Get selected text from clipboard (for when user says 'hmm' to select text)"""
    try:
        reader = get_reader()
        if not HAS_CLIPBOARD:
            return "⚠️ pyperclip not available. Please install it: pip install pyperclip"
        selected = reader.get_selected_text()
        if selected:
            log_message(f"[Tool] get_selected_text: {selected[:100]}")
            return f"📋 Selected text:\n\n{selected}"
        else:
            log_message("[Tool] No text in clipboard")
            return "📋 No text in clipboard. Please select some text first."
    except Exception as e:
        error = f"❌ Error: {str(e)}"
        log_message(f"[Tool] get_selected_text ERROR: {error}")
        return error


if __name__ == "__main__":
    log_message("Screen Reader v2 - Test Mode")
    reader = ScreenReader()
    reader.start()
    try:
        log_message("Reading for 10 seconds...")
        for i in range(10):
            print(f"  {i+1}...", end=" ", flush=True)
            time.sleep(1)
        print("\nDone!")
    except KeyboardInterrupt:
        log_message("Interrupted by user")
    finally:
        reader.stop()
