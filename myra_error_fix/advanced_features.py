import os
import cv2
import glob
import asyncio
import logging
import datetime
import shutil
import ctypes
import subprocess
from pathlib import Path
from livekit.agents import function_tool

# FIX: Moved pyautogui and pyperclip imports to top level (were buried mid-file)
try:
    import pyautogui
    PYAUTOGUI_AVAILABLE = True
except ImportError:
    PYAUTOGUI_AVAILABLE = False

try:
    import pyperclip
    PYPERCLIP_AVAILABLE = True
except ImportError:
    PYPERCLIP_AVAILABLE = False

try:
    import psutil
except ImportError:
    pass

try:
    import requests
except ImportError:
    pass

try:
    import yt_dlp
    YOUTUBE_DL_AVAILABLE = True
except ImportError:
    YOUTUBE_DL_AVAILABLE = False

# FIX: wikipedia added as safe optional import
try:
    import wikipedia
    WIKIPEDIA_AVAILABLE = True
except ImportError:
    WIKIPEDIA_AVAILABLE = False

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────
# File Search Tool
# ─────────────────────────────────────────

def _search_files_sync(filename: str, search_path: str = None) -> str:
    if not search_path:
        user_home = os.path.expanduser("~")
        search_dirs = [
            os.path.join(user_home, "Desktop"),
            os.path.join(user_home, "Documents"),
            os.path.join(user_home, "Downloads"),
        ]
    else:
        search_dirs = [search_path]

    found_files = []
    for directory in search_dirs:
        if os.path.exists(directory):
            pattern = os.path.join(directory, "**", f"*{filename}*")
            files = glob.glob(pattern, recursive=True)
            found_files.extend(files)

    if not found_files:
        return f"❌ No files found containing '{filename}' in Desktop/Documents/Downloads."

    results = found_files[:5]
    output = f"🔍 Found {len(found_files)} files (showing top {len(results)}):\n"
    for f in results:
        output += f"📄 {f}\n"
    return output


@function_tool
async def find_file(filename: str) -> str:
    """Searches for a file by name in Desktop, Documents, and Downloads folders."""
    return await asyncio.to_thread(_search_files_sync, filename)


# ─────────────────────────────────────────
# Webcam Tool
# ─────────────────────────────────────────

def _open_camera_sync():
    try:
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            return "❌ Could not open webcam."
        window_name = "Myra Camera Preview (Press 'q' or 'ESC' to close)"
        cv2.namedWindow(window_name)
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            cv2.imshow(window_name, frame)
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q') or key == 27:
                break
            if cv2.getWindowProperty(window_name, cv2.WND_PROP_VISIBLE) < 1:
                break
        cap.release()
        cv2.destroyAllWindows()
        return "✅ Camera closed."
    except Exception as e:
        return f"❌ Error opening camera: {e}"


@function_tool
async def open_camera() -> str:
    """Opens the webcam preview window to show the user's face (Mirror)."""
    return await asyncio.to_thread(_open_camera_sync)


# ─────────────────────────────────────────
# YouTube Downloader
# ─────────────────────────────────────────

def _get_active_window_title():
    try:
        hwnd = ctypes.windll.user32.GetForegroundWindow()
        length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
        buff = ctypes.create_unicode_buffer(length + 1)
        ctypes.windll.user32.GetWindowTextW(hwnd, buff, length + 1)
        return buff.value
    except Exception:
        return ""


def _download_youtube_sync(query_or_url: str) -> str:
    if not YOUTUBE_DL_AVAILABLE:
        return "❌ yt-dlp library missing. Install it with: pip install yt-dlp"

    import tempfile
    import uuid

    temp_download_folder = os.path.join(tempfile.gettempdir(), "Myra_Temp_DL")
    os.makedirs(temp_download_folder, exist_ok=True)

    user_downloads = os.path.join(os.path.expanduser("~"), "Downloads", "Myra_Downloads")
    try:
        os.makedirs(user_downloads, exist_ok=True)
    except Exception:
        user_downloads = temp_download_folder

    class MyLogger:
        def __init__(self):
            self.last_error = None
        def debug(self, msg): pass
        def warning(self, msg): pass
        def error(self, msg):
            self.last_error = msg
            logger.error(f"YT-DLP Error: {msg}")

    my_logger = MyLogger()
    unique_id = str(uuid.uuid4())[:8]
    format_selection = '18/best'

    ydl_opts = {
        'format': format_selection,
        'outtmpl': os.path.join(temp_download_folder, f'Video_{unique_id}.%(ext)s'),
        'noplaylist': True,
        'quiet': True,
        'no_warnings': True,
        'ignoreerrors': False,
        'default_search': 'ytsearch',
        'nopart': True,
        'restrictfilenames': True,
        'overwrites': True,
        'logger': my_logger,
        'force_ipv4': True,
        'socket_timeout': 30,
        'nocheckcertificate': True,
        'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'referer': 'https://www.youtube.com/',
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            try:
                info = ydl.extract_info(query_or_url, download=True)
            except Exception as e:
                error_msg = my_logger.last_error if my_logger.last_error else str(e)
                return f"❌ Download failed: {error_msg}"

            if not info:
                return "❌ Download failed: No video info found."

            final_filename = None
            if 'requested_downloads' in info:
                for d in info['requested_downloads']:
                    if 'filepath' in d:
                        final_filename = d['filepath']
                        break

            if not final_filename:
                for f in os.listdir(temp_download_folder):
                    if unique_id in f:
                        final_filename = os.path.join(temp_download_folder, f)
                        break

            if final_filename:
                final_filename = os.path.normpath(final_filename)
                if os.path.exists(final_filename) and os.path.getsize(final_filename) > 0:
                    try:
                        filename_only = os.path.basename(final_filename)
                        destination_path = os.path.join(user_downloads, filename_only)
                        if os.path.exists(destination_path):
                            base, ext = os.path.splitext(filename_only)
                            destination_path = os.path.join(user_downloads, f"{base}_{unique_id}{ext}")
                        shutil.move(final_filename, destination_path)
                        final_filename = destination_path
                    except Exception as move_err:
                        logger.warning(f"Could not move file: {move_err}")

            if final_filename and os.path.exists(final_filename):
                if os.path.getsize(final_filename) == 0:
                    return "❌ Download failed: File is empty (0 bytes)."
                subprocess.Popen(f'explorer /select,"{final_filename}"')
                return "✅ Video downloaded successfully.\n📂 Opening location..."
            else:
                return "❌ Download finished, but file not found."

    except Exception as e:
        logger.error(f"Download error: {e}")
        return f"❌ Error downloading video: {str(e)}"


@function_tool
async def download_youtube_video(query_or_url: str = "") -> str:
    """
    Downloads a YouTube video.
    If query_or_url is empty, auto-detects URL from active browser window.
    """
    if not PYAUTOGUI_AVAILABLE or not PYPERCLIP_AVAILABLE:
        return "❌ pyautogui/pyperclip not available. Cannot auto-detect URL."

    if not query_or_url or query_or_url.strip() == "":
        try:
            active_title = await asyncio.to_thread(_get_active_window_title)
            logger.info(f"Active window: {active_title}")

            unsafe_windows = ["powershell", "cmd", "terminal", "command prompt", "code", "jarvis", "python"]
            is_unsafe = any(w in active_title.lower() for w in unsafe_windows)

            if is_unsafe:
                clip_content = pyperclip.paste()
                if "youtube.com" in clip_content or "youtu.be" in clip_content:
                    query_or_url = clip_content
                else:
                    return f"❌ Active window is '{active_title}'. Please focus the browser window with the YouTube video and try again."
            else:
                pyautogui.hotkey('ctrl', 'l')
                await asyncio.sleep(0.2)
                pyautogui.hotkey('ctrl', 'c')
                await asyncio.sleep(0.2)
                query_or_url = pyperclip.paste()

            if "youtube.com" not in query_or_url and "youtu.be" not in query_or_url:
                return "❌ Could not detect a valid YouTube URL from the active window."

        except Exception as e:
            return f"❌ Failed to grab URL from browser: {str(e)}"

    logger.info(f"Downloading YouTube video: {query_or_url}")
    return await asyncio.to_thread(_download_youtube_sync, query_or_url)


# ─────────────────────────────────────────
# Wikipedia Search Tool
# ─────────────────────────────────────────

def _search_wikipedia_sync(query: str) -> str:
    # FIX: Now uses safe WIKIPEDIA_AVAILABLE flag
    if not WIKIPEDIA_AVAILABLE:
        return "❌ Wikipedia module not installed. Run: pip install wikipedia"
    try:
        summary = wikipedia.summary(query, sentences=3)
        page = wikipedia.page(query, auto_suggest=False)
        return (
            f"📚 **Wikipedia: {page.title}**\n\n"
            f"{summary}\n\n"
            f"🔗 Link: {page.url}"
        )
    except wikipedia.exceptions.DisambiguationError as e:
        return f"⚠️ Ambiguous query. Options: {', '.join(e.options[:5])}"
    except wikipedia.exceptions.PageError:
        return f"❌ Page not found for '{query}'."
    except Exception as e:
        return f"❌ Wikipedia error: {str(e)}"


@function_tool
async def search_wikipedia(query: str) -> str:
    """Searches Wikipedia for a summary of a topic."""
    return await asyncio.to_thread(_search_wikipedia_sync, query)


# ─────────────────────────────────────────
# News Headlines Tool
# ─────────────────────────────────────────

def _get_news_headlines_sync(topic: str = None) -> str:
    try:
        from duckduckgo_search import DDGS
        query = topic if topic else "latest news India"
        prefix = f"📰 **News about '{query}'**"
        results = list(DDGS().news(keywords=query, max_results=5))
        if not results:
            return "❌ No news found."
        output = [prefix]
        for i, article in enumerate(results, 1):
            title = article.get('title', 'No Title')
            link = article.get('url', '#')
            date = article.get('date', '')
            source = article.get('source', '')
            if 'T' in date:
                date = date.split('T')[0]
            output.append(f"{i}. {title} ({source}) - {date}\n   🔗 {link}")
        return "\n".join(output)
    except ImportError:
        return "❌ duckduckgo_search module not installed."
    except Exception as e:
        return f"❌ Error fetching news: {str(e)}"


@function_tool
async def get_news_headlines(topic: str = "") -> str:
    """Fetches top news headlines or news about a specific topic."""
    return await asyncio.to_thread(_get_news_headlines_sync, topic)


# ─────────────────────────────────────────
# Screenshot Tool
# ─────────────────────────────────────────

def _take_screenshot_sync() -> str:
    try:
        if not PYAUTOGUI_AVAILABLE:
            return "❌ pyautogui not available."
        pictures_dir = os.path.join(os.path.expanduser("~"), "Pictures")
        save_folder = os.path.join(pictures_dir, "Screenshots")
        os.makedirs(save_folder, exist_ok=True)
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        filename = f"Screenshot_{timestamp}.png"
        filepath = os.path.join(save_folder, filename)
        pyautogui.screenshot(filepath)
        subprocess.Popen(f'explorer /select,"{filepath}"')
        return f"✅ Screenshot saved: {filepath}"
    except Exception as e:
        return f"❌ Error taking screenshot: {str(e)}"


@function_tool
async def take_screenshot() -> str:
    """Takes a screenshot of the entire screen and saves it to the Screenshots folder."""
    return await asyncio.to_thread(_take_screenshot_sync)