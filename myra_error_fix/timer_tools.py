import logging
import asyncio
import time
import threading
from livekit.agents import function_tool

logger = logging.getLogger(__name__)

# Global dictionary to store timers
active_timers = {}

def _timer_thread(duration_seconds: int, timer_id: str, label: str):
    """Background thread that waits and then notifies."""
    time.sleep(duration_seconds)
    
    if timer_id in active_timers:
        logger.info(f"Timer {label} finished!")
        # Ideally, this should trigger a callback or notification.
        # Since we are in a tool context, we can't easily push to the agent's conversation stream directly
        # without a mechanism. However, we can use the desktop notification tool if available, 
        # or just print to log which the user might see if they are monitoring.
        # For this implementation, we will try to use the notification system if possible.
        
        try:
            # We try to import the notification tool to send a system alert
            from myra_error_fix.notification_tools import _send_notification_sync
            _send_notification_sync("⏰ Timer Finished!", f"Your timer for '{label}' is up!")
        except ImportError:
            pass
            
        del active_timers[timer_id]

@function_tool
async def set_timer(seconds: int, label: str = "Timer") -> str:
    """
    Sets a countdown timer that will notify you when it finishes.
    
    Args:
        seconds: Duration in seconds (e.g., 60 for 1 minute).
        label: A name for the timer (e.g., "Tea", "Meeting").
        
    Returns:
        Confirmation message.
    """
    try:
        timer_id = f"{label}_{int(time.time())}"
        
        # Start background thread
        t = threading.Thread(target=_timer_thread, args=(seconds, timer_id, label), daemon=True)
        t.start()
        
        active_timers[timer_id] = t
        
        # Calculate readable duration
        minutes = seconds // 60
        remaining_seconds = seconds % 60
        duration_str = ""
        if minutes > 0:
            duration_str += f"{minutes} minutes "
        if remaining_seconds > 0 or minutes == 0:
            duration_str += f"{remaining_seconds} seconds"
            
        return f"✅ Timer set for {duration_str} ({label}). I'll notify you when it's done."
        
    except Exception as e:
        logger.error(f"Failed to set timer: {e}")
        return f"❌ Error setting timer: {str(e)}"

@function_tool
async def list_active_timers() -> str:
    """
    Lists all currently running timers.
    
    Returns:
        List of active timers.
    """
    if not active_timers:
        return "No active timers running."
        
    return f"⏱️ Active Timers: {', '.join(active_timers.keys())}"
