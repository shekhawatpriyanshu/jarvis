import time
import pyautogui
import numpy as np
import cv2
import mss
import pytesseract

pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
import pygetwindow as gw
import pyperclip
import asyncio
from livekit.agents import function_tool
import logging

logger = logging.getLogger(__name__)

# FIX: Removed dead import of ScreenReader (was imported but never used)


def _focus_whatsapp_window():
    """Finds and focuses the WhatsApp window."""
    target_window = None
    try:
        all_windows = gw.getAllWindows()
        for w in all_windows:
            if "WhatsApp" in w.title:
                target_window = w
                break

        if not target_window:
            target_window = gw.getActiveWindow()

        if target_window:
            try:
                if target_window.isMinimized:
                    target_window.restore()
                target_window.activate()
                time.sleep(0.2)
            except:
                pass
    except Exception as e:
        logger.warning(f"[WhatsApp] Could not focus window: {e}")
    return target_window


def _read_screen_sync() -> str:
    """
    Synchronous helper: captures screen and returns OCR text.
    FIX: Replaced direct await of function_tool with a sync implementation.
    """
    try:
        screenshot = pyautogui.screenshot()
        frame = np.array(screenshot)
        frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
        height, width, _ = frame.shape

        safe_x = int(width * 0.25)
        roi = frame[:, safe_x:]

        def run_ocr(image):
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            if np.mean(gray) < 100:
                gray = cv2.bitwise_not(gray)
            scale = 1.5
            w = int(gray.shape[1] * scale)
            h = int(gray.shape[0] * scale)
            gray = cv2.resize(gray, (w, h))
            return pytesseract.image_to_string(gray)

        full_text = run_ocr(roi)
        if not full_text or len(full_text.strip()) < 5:
            full_text = run_ocr(frame)

        lines = full_text.splitlines()
        ignore_list = [
            "Type a message", "online", "typing...", "search", "filter",
            "archived", "today", "yesterday",
            "messages are end-to-end encrypted"
        ]
        clean_lines = []
        for line in lines:
            line = line.strip()
            if len(line) > 1 and not any(ign in line.lower() for ign in ignore_list):
                clean_lines.append(line)

        if not clean_lines:
            return "❌ No readable text found on screen. Please ensure WhatsApp is visible."

        context = "\n".join(clean_lines[-15:])
        return (
            f"📄 **Screen Content (Last 15 lines):**\n\n{context}\n\n"
            f"(Instruction: Identify the last incoming message from this text and reply to it.)"
        )
    except Exception as e:
        return f"❌ Error reading screen: {str(e)}"


@function_tool
async def read_last_whatsapp_message() -> str:
    """
    Reads the screen to find the last WhatsApp message.
    Focuses WhatsApp window, captures screen via OCR, and returns last chat content.
    """
    try:
        logger.info("[WhatsApp] Starting screen read sequence...")
        _focus_whatsapp_window()
        # FIX: Run sync OCR in thread instead of awaiting function_tool
        return await asyncio.to_thread(_read_screen_sync)
    except Exception as e:
        return f"❌ Error in read_last_whatsapp_message: {str(e)}"

 
@function_tool
async def send_reply_in_current_chat(message: str) -> str:
    """
    Types and sends a message in the currently open chat window.
    Uses Clipboard paste for reliability and ensures window focus.
    """
    try:
        logger.info(f"[WhatsApp] Sending reply: {message}")
        target_window = _focus_whatsapp_window()

        if target_window:
            click_x = target_window.left + int(target_window.width * 0.6)
            click_y = target_window.top + int(target_window.height * 0.92)
            pyautogui.click(click_x, click_y)
        else:
            w, h = pyautogui.size()
            pyautogui.click(w * 0.6, h * 0.9)

        await asyncio.sleep(0.2)
        pyperclip.copy(message)
        pyautogui.hotkey('ctrl', 'v')
        await asyncio.sleep(0.5)
        pyautogui.press('enter')

        return f"✅ Reply sent: '{message}'"
    except Exception as e:
        return f"❌ Error sending reply: {str(e)}"


@function_tool
async def wait_for_new_message() -> str:
    """
    Monitors the screen for new incoming WhatsApp messages.
    Loops for 30 seconds. If a new message appears, returns the message content.
    Use this when user says 'Wait for reply' or 'Monitor chat'.
    """
    try:
        logger.info("[WhatsApp] Monitoring for new messages...")
        _focus_whatsapp_window()

        # FIX: call sync helper via to_thread instead of awaiting function_tool
        initial_text = await asyncio.to_thread(_read_screen_sync)

        for i in range(10):  # 10 checks × 3s = 30 seconds
            await asyncio.sleep(3)
            current_text = await asyncio.to_thread(_read_screen_sync)

            if current_text != initial_text and "❌" not in current_text:
                return f"🔔 **New Message Detected!**\n\n{current_text}"

        return "ℹ️ No new messages detected in the last 30 seconds."
    except Exception as e:
        return f"❌ Error monitoring chat: {str(e)}"



 
