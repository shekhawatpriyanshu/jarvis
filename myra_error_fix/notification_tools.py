import logging
import asyncio
import subprocess
import os
from livekit.agents import function_tool

logger = logging.getLogger(__name__)

def _get_powershell_path():
    """Finds the absolute path to PowerShell executable."""
    possible_paths = [
        r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe",
        r"C:\Windows\SysWOW64\WindowsPowerShell\v1.0\powershell.exe",
        "powershell.exe"  # Fallback to PATH
    ]
    
    for path in possible_paths:
        if path == "powershell.exe":
            # Check if it's in PATH
            import shutil
            if shutil.which("powershell"):
                return "powershell"
        elif os.path.exists(path):
            return path
            
    return None

def _send_notification_sync(title: str, message: str) -> str:
    """Synchronous helper to send notification via PowerShell"""
    try:
        ps_path = _get_powershell_path()
        if not ps_path:
            return "❌ PowerShell executable not found on this system."

        # PowerShell command to show a toast notification
        # Escaping quotes in title/message to avoid syntax errors
        safe_title = title.replace('"', '`"')
        safe_message = message.replace('"', '`"')

        ps_script = f"""
        [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null
        $Template = [Windows.UI.Notifications.ToastTemplateType]::ToastText02
        $Xml = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent($Template)
        $Text = $Xml.GetElementsByTagName("text")
        $Text[0].AppendChild($Xml.CreateTextNode("{safe_title}")) > $null
        $Text[1].AppendChild($Xml.CreateTextNode("{safe_message}")) > $null
        $Notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("Jarvis Assistant")
        $Notifier.Show($Xml)
        """
        
        # Execute PowerShell command
        # Use shell=False if we have the full path, which is safer
        # But we pass the script as a single argument
        cmd = [ps_path, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script]
        
        # Capture output to debug if needed
        result = subprocess.run(cmd, check=True, capture_output=True, text=True)
        
        return f"✅ Notification sent: {title}"
        
    except subprocess.CalledProcessError as e:
        logger.error(f"PowerShell error: {e.stderr}")
        return f"❌ Notification Error: {e.stderr or 'Unknown PowerShell error'}"
    except Exception as e:
        logger.error(f"Notification failed: {e}")
        return f"❌ Failed to send notification: {str(e)}"

@function_tool
async def send_desktop_notification(title: str, message: str) -> str:
    """
    Sends a Windows desktop toast notification.
    
    Args:
        title: The title of the notification.
        message: The body text of the notification.
        
    Returns:
        Status message.
    """
    return await asyncio.to_thread(_send_notification_sync, title, message)
