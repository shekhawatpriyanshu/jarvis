import os
import asyncio
import webbrowser
import pyautogui
try:
    import pywhatkit
except ImportError:
    pywhatkit = None
from livekit.agents import function_tool

@function_tool
async def play_on_youtube(topic: str) -> str:
    """
    Plays a video or song on YouTube directly.
    Args:
        topic: The name of the video, song, or topic to play.
    Returns:
        Status message.
    """
    try:
        if pywhatkit:
            # plays the video directly
            pywhatkit.playonyt(topic)
            return f"✅ Playing '{topic}' on YouTube..."
        else:
            # Fallback if pywhatkit missing
            url = f"https://www.youtube.com/results?search_query={topic}"
            webbrowser.open(url)
            return f"✅ Opened YouTube search for: {topic}"
    except Exception as e:
        # Fallback on error
        url = f"https://www.youtube.com/results?search_query={topic}"
        webbrowser.open(url)
        return f"✅ Opened YouTube search (Direct play failed: {str(e)})"

@function_tool
async def search_on_google(query: str) -> str:
    """
    Searches for a query on Google.
    Args:
        query: The text to search for.
    Returns:
        Status message.
    """
    url = f"https://www.google.com/search?q={query}"
    webbrowser.open(url)
    return f"✅ Searching Google for: {query}"

@function_tool
async def system_control(command: str) -> str:
    """
    Controls system volume and locking.
    Args:
        command: One of 'volume_up', 'volume_down', 'mute', 'lock'.
    Returns:
        Status message.
    """
    try:
        if command == "volume_up":
            pyautogui.press("volumeup")
            return "✅ Volume increased."
        elif command == "volume_down":
            pyautogui.press("volumedown")
            return "✅ Volume decreased."
        elif command == "mute":
            pyautogui.press("volumemute")
            return "✅ System muted/unmuted."
        elif command == "lock":
            # Use full path for rundll32
            os.system("C:\\Windows\\System32\\rundll32.exe user32.dll,LockWorkStation")
            return "✅ System locked."
        else:
            return f"❌ Unknown command: {command}"
    except Exception as e:
        return f"❌ Error in system control: {e}"