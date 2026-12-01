import logging
import asyncio
import pyperclip
from livekit.agents import function_tool

logger = logging.getLogger(__name__)

def _get_clipboard_sync() -> str:
    """Synchronous helper to read clipboard"""
    try:
        content = pyperclip.paste()
        if not content:
            return "📋 Clipboard is empty."
        return f"📋 Clipboard Content:\n{content}"
    except Exception as e:
        logger.error(f"Clipboard read failed: {e}")
        return f"❌ Failed to read clipboard: {str(e)}"

def _set_clipboard_sync(text: str) -> str:
    """Synchronous helper to write to clipboard"""
    try:
        pyperclip.copy(text)
        return "✅ Text copied to clipboard!"
    except Exception as e:
        logger.error(f"Clipboard write failed: {e}")
        return f"❌ Failed to write to clipboard: {str(e)}"

@function_tool
async def get_clipboard_content() -> str:
    """
    Reads the current text content from the system clipboard.
    
    Returns:
        The text currently in the clipboard.
    """
    return await asyncio.to_thread(_get_clipboard_sync)

@function_tool
async def copy_to_clipboard(text: str) -> str:
    """
    Copies the provided text to the system clipboard.
    
    Args:
        text: The text to copy.
        
    Returns:
        Status message.
    """
    return await asyncio.to_thread(_set_clipboard_sync, text)
