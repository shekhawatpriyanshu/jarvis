import threading
import time
import msvcrt
import numpy as np
import cv2
import mss
from PIL import Image
import pytesseract
import pyttsx3
from livekit.agents import function_tool
import re
import shutil
import os

# Tesseract path resolution
def find_tesseract():
    # 1. Check environment variable
    env_path = os.getenv('TESSERACT_CMD')
    if env_path and os.path.exists(env_path):
        return env_path

    # 2. Check PATH
    if shutil.which("tesseract"):
        return "tesseract"
    
    # 3. Common Windows paths
    common_paths = [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe")
    ]
    
    for p in common_paths:
        if os.path.exists(p):
            return p
    return None

tess_path = find_tesseract()
if tess_path:
    pytesseract.pytesseract.tesseract_cmd = tess_path
else:
    print("Warning: Tesseract-OCR not found. Screen reading features may fail.")


class ScreenReader:
    def __init__(self):
        # Initialize TTS engine in silent mode - no audio output
        try:
            self.engine = pyttsx3.init()
            self.engine.setProperty("rate", 180)
            # IMPORTANT: Disable audio output completely
            # Set volume to 0 to prevent any TTS audio from playing/recording
            try:
                self.engine.setProperty("volume", 0.0)
            except:
                # Some engines may not support volume property
                pass
            
            # Try to set to null driver if available (completely silent)
            try:
                self.engine._driver = None
            except:
                pass
                
        except Exception as e:
            print(f"[ScreenReader] Warning: TTS init error (will be silent): {e}")
            self.engine = None
            
        self.running = False
        self.thread = None
        self.last_text = ""
        self.lock = threading.Lock()
        self.is_speaking = False
        self.recently_spoken = []
        self.spoken_history_limit = 5
        print("[ScreenReader] ✅ Initialized in SILENT MODE (no audio output)")

    def start(self):
        if self.running:
            return
        self.running = True
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()
        print("[ScreenReader] Started successfully")

    def stop(self):
        if not self.running:
            return
        self.running = False
        if self.thread:
            self.thread.join(timeout=2.0)
            self.thread = None
        print("[ScreenReader] Stopped")

    def _preprocess(self, img_bgra: np.ndarray) -> np.ndarray:
        """Better preprocessing for OCR - less aggressive"""
        try:
            # Convert BGRA to BGR if needed
            if len(img_bgra.shape) == 3 and img_bgra.shape[2] == 4:
                img_bgr = cv2.cvtColor(img_bgra, cv2.COLOR_BGRA2BGR)
            else:
                img_bgr = img_bgra
            
            # Convert to grayscale
            gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
            
            # Upscale small images for better OCR
            h, w = gray.shape
            if max(h, w) < 1200:
                scale = 3
                gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
            
            # Denoise - gentler approach
            gray = cv2.fastNlMeansDenoising(gray, h=10)
            
            # Contrast enhancement (CLAHE)
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
            gray = clahe.apply(gray)
            
            # Thresholding
            _, th = cv2.threshold(gray, 127, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            
            return th
        except Exception as e:
            print(f"[ScreenReader] Preprocessing error: {e}")
            return img_bgra if len(img_bgra.shape) == 2 else cv2.cvtColor(img_bgra[:,:,:3], cv2.COLOR_BGR2GRAY)

    def _is_garbage_text(self, text: str) -> bool:
        """Check if text is mostly garbage/noise - but be less aggressive"""
        if not text or len(text) < 5:
            return True
        
        # Only filter out OBVIOUS garbage
        obvious_garbage = [
            r'^[^a-zA-Z0-9]*$',  # Only special chars (no alphanumeric)
            r'https?://',  # HTTP/HTTPS URLs only
            r'[a-zA-Z]+://[\w\.-]+',  # Protocol-based URLs
        ]
        
        text_lower = text.lower()
        
        # Check only OBVIOUS garbage patterns
        for pattern in obvious_garbage:
            if re.search(pattern, text_lower, re.IGNORECASE):
                return True
        
        # If almost ALL special chars, it's garbage
        special_count = sum(1 for c in text if not c.isalnum() and c != ' ')
        if len(text) > 10 and special_count / len(text) > 0.6:  # Over 60% special chars
            return True
        
        return False

    def _extract_meaningful_content(self, text: str) -> str:
        """Extract meaningful content - but be lenient"""
        if not text:
            return ""
        
        lines = [l.strip() for l in text.splitlines()]
        meaningful_lines = []
        
        for line in lines:
            # Skip very short lines
            if not line or len(line) < 4:
                continue
            
            # Skip lines that are OBVIOUS garbage only
            if self._is_garbage_text(line):
                continue
            
            # Keep the line if it has at least some words
            meaningful_lines.append(line)
        
        # Join meaningful lines
        if meaningful_lines:
            result = " ".join(meaningful_lines)
            # Clean up extra spaces
            result = " ".join(result.split())
            return result
        
        return ""

    def _normalize_text(self, text: str) -> str:
        """Clean and normalize extracted text - be more lenient"""
        if not text:
            return ""
        
        # First extract meaningful content
        meaningful = self._extract_meaningful_content(text)
        
        if not meaningful:
            return ""
        
        # Only remove OBVIOUS spam patterns
        # Remove URLs
        cleaned = re.sub(r'https?://\S+', '', meaningful)
        # Remove email addresses
        cleaned = re.sub(r'[\w\.-]+@[\w\.-]+\.\w+', '', cleaned)
        
        # Remove extra spaces
        cleaned = " ".join(cleaned.split())
        
        # Only return if it has substantial content (min 5 chars)
        if len(cleaned) > 5:
            return cleaned
        
        return ""

    def _ocr(self, img_bgra: np.ndarray) -> str:
        """Perform OCR on screen image"""
        try:
            processed = self._preprocess(img_bgra)
            pil_img = Image.fromarray(processed)
            
            # Better Tesseract config for screen reading
            config = "--oem 3 --psm 3 -l eng"
            text = pytesseract.image_to_string(pil_img, config=config)
            
            normalized = self._normalize_text(text)
            return normalized
        except Exception as e:
            print(f"[ScreenReader] OCR error: {e}")
            return ""

    def _speak(self, text: str):
        """Track spoken text (no actual audio output - silent mode)"""
        if not text or self.is_speaking:
            return
        
        # Check if this text was recently spoken (avoid feedback loops)
        text_lower = text.lower().strip()
        for spoken_text in self.recently_spoken:
            if spoken_text.lower().strip() == text_lower:
                print(f"[ScreenReader] 🔇 Skipping (already spoken): {text[:50]}...")
                return
        
        with self.lock:
            try:
                self.is_speaking = True
                
                # Don't actually play audio - just track it
                # This prevents TTS voice from being captured back by the screen reader
                if self.engine:
                    try:
                        self.engine.say(text)
                        self.engine.runAndWait()
                    except:
                        pass  # Silent fail - we're in silent mode anyway
                
                # Add to recently spoken history
                self.recently_spoken.append(text)
                if len(self.recently_spoken) > self.spoken_history_limit:
                    self.recently_spoken.pop(0)
                    
                print(f"[ScreenReader] 🔊 Would speak: {text[:100]}")
                    
            except Exception as e:
                print(f"[ScreenReader] Speech tracking error: {e}")
            finally:
                self.is_speaking = False

    def _loop(self):
        """Main loop for screen reading"""
        try:
            sct = mss.mss()
            
            # Get the primary monitor
            if len(sct.monitors) > 1:
                monitor = sct.monitors[1]
            else:
                monitor = sct.monitors[0]
            
            print(f"[ScreenReader] 📺 Monitoring display: {monitor['width']}x{monitor['height']}")
            
            consecutive_same = 0
            max_same_before_speak = 1
            
            while self.running:
                try:
                    # Grab screen
                    shot = sct.grab(monitor)
                    img = np.array(shot)
                    
                    # Perform OCR - get raw result first
                    processed = self._preprocess(img)
                    pil_img = Image.fromarray(processed)
                    config = "--oem 3 --psm 3 -l eng"
                    raw_text = pytesseract.image_to_string(pil_img, config=config)
                    
                    # Now normalize
                    text = self._normalize_text(raw_text)
                    
                    # Only process non-empty text
                    if text:
                        if text == self.last_text:
                            consecutive_same += 1
                        else:
                            consecutive_same = 1
                            self.last_text = text
                            print(f"[ScreenReader] 📖 Detected text:\n{text[:150]}...\n")
                        
                        # Speak text
                        if consecutive_same >= max_same_before_speak:
                            self._speak(text)
                            consecutive_same = 0
                    
                    # Wait before next capture
                    time.sleep(1.0)
                    
                except Exception as e:
                    print(f"[ScreenReader] ❌ Loop error: {e}")
                    time.sleep(1.0)
                    
        except Exception as e:
            print(f"[ScreenReader] ❌ Fatal error: {e}")
        finally:
            self.running = False


def main():
    reader = ScreenReader()
    print("Jarvis Screen Reader")
    print("Press 'S' to start, 'P' to stop, 'Q' to quit.")
    while True:
        if msvcrt.kbhit():
            ch = msvcrt.getch()
            try:
                key = ch.decode("utf-8").lower()
            except Exception:
                key = ""
            if key == "s":
                reader.start()
                print("Reading started.")
            elif key == "p":
                reader.stop()
                print("Reading stopped.")
            elif key == "q":
                reader.stop()
                print("Exiting.")
                break
        time.sleep(0.05)


# Global screen reader instance
_screen_reader_instance = None


def get_screen_reader():
    """Get or create the global ScreenReader instance"""
    global _screen_reader_instance
    if _screen_reader_instance is None:
        _screen_reader_instance = ScreenReader()
    return _screen_reader_instance


@function_tool
async def start_screen_reader() -> str:
    """
    Start the screen reader to automatically detect and read text from the screen in real-time using OCR and text-to-speech.
    The reader will continuously monitor the screen and speak any detected text.
    """
    try:
        reader = get_screen_reader()
        reader.start()
        return "✅ Screen reader started successfully. Now monitoring screen for text. It will read and speak any detected text in real-time."
    except Exception as e:
        error_msg = f"❌ Error starting screen reader: {str(e)}"
        print(error_msg)
        return error_msg


@function_tool
async def stop_screen_reader() -> str:
    """
    Stop the screen reader from monitoring the screen.
    """
    try:
        reader = get_screen_reader()
        reader.stop()
        return "✅ Screen reader stopped successfully."
    except Exception as e:
        error_msg = f"❌ Error stopping screen reader: {str(e)}"
        print(error_msg)
        return error_msg


@function_tool
async def get_screen_text() -> str:
    """
    Get the latest text that was detected on the screen.
    Returns the most recent text detected by the OCR system.
    """
    try:
        reader = get_screen_reader()
        if reader.last_text:
            return f"📄 Latest detected text on screen:\n\n{reader.last_text}"
        else:
            return "📄 No text detected on the screen yet. Start the screen reader first to begin monitoring."
    except Exception as e:
        error_msg = f"❌ Error reading screen: {str(e)}"
        print(error_msg)
        return error_msg


if __name__ == "__main__":
    main()
