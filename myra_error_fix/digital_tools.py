import logging
import asyncio
import secrets
import string
import os
import qrcode
import pyautogui
import pyperclip
import time
from livekit.agents import function_tool

logger = logging.getLogger(__name__)

def _generate_password_sync(length: int = 12, include_symbols: bool = True) -> str:
    """Synchronous helper to generate password"""
    try:
        chars = string.ascii_letters + string.digits
        if include_symbols:
            chars += "!@#$%^&*()_+-=[]{}|;:,.<>?"
            
        password = "".join(secrets.choice(chars) for _ in range(length))
        return f"🔐 Generated Password: {password}"
    except Exception as e:
        logger.error(f"Password generation failed: {e}")
        return f"❌ Error generating password: {str(e)}"

def _generate_qr_sync(data: str) -> str:
    """Synchronous helper to generate QR code"""
    try:
        # Create QR code
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(data)
        qr.make(fit=True)

        img = qr.make_image(fill_color="black", back_color="white")
        
        # Save to temp file
        filename = "latest_qrcode.png"
        save_path = os.path.join(os.getcwd(), filename)
        
        img.save(save_path)
        
        # Open the image
        os.startfile(save_path)
        
        return f"✅ QR Code generated for '{data}' and saved to {filename}"
    except Exception as e:
        logger.error(f"QR generation failed: {e}")
        return f"❌ Error generating QR code: {str(e)}"

@function_tool
async def generate_secure_password(length: int = 12) -> str:
    """
    Generates a strong, random password.
    
    Args:
        length: The length of the password (default 12).
        
    Returns:
        The generated password.
    """
    return await asyncio.to_thread(_generate_password_sync, length)

@function_tool
async def create_qr_code(text: str = "") -> str:
    """
    Generates a QR code. 
    If text is provided, uses it. 
    If text is empty/None, automatically copies selected text/URL from screen.
    
    Args:
        text: The text or URL to convert (optional).
        
    Returns:
        Status message.
    """
    # If no text provided, try to get from selection
    if not text:
        try:
            # Simulate Ctrl+C to copy selected text
            pyautogui.hotkey('ctrl', 'c')
            await asyncio.sleep(0.5) # Wait for clipboard update
            
            # Read clipboard
            text = pyperclip.paste()
            
            if not text or not text.strip():
                 return "❌ No text selected. Please select text or a link and try again."
                 
        except Exception as e:
            return f"❌ Failed to get selected text: {str(e)}"

    return await asyncio.to_thread(_generate_qr_sync, text)
