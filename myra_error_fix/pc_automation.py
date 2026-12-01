import os
import asyncio
import subprocess
import logging
import platform
import datetime
import threading
import wave
from livekit.agents import function_tool

# Optional imports for recording
try:
    import pyaudio
    PYAUDIO_AVAILABLE = True
except ImportError:
    PYAUDIO_AVAILABLE = False

try:
    import cv2
    import numpy as np
    import mss
    SCREEN_REC_AVAILABLE = True
except ImportError:
    SCREEN_REC_AVAILABLE = False

logger = logging.getLogger(__name__)

# Directory for saving recordings
RECORDINGS_DIR = os.path.join(os.path.expanduser("~"), "Documents", "Myra_Recordings")
if not os.path.exists(RECORDINGS_DIR):
    os.makedirs(RECORDINGS_DIR)

# --------------------------------------------------------------------------------
# WiFi Tools
# --------------------------------------------------------------------------------

def _get_wifi_passwords_sync() -> str:
    """Synchronous helper to get saved WiFi passwords"""
    if platform.system() != "Windows":
        return "❌ This feature is only available on Windows."
        
    try:
        # Get profiles
        output = subprocess.check_output(["netsh", "wlan", "show", "profiles"], encoding="utf-8", errors="ignore")
        profiles = []
        for line in output.split("\n"):
            if "All User Profile" in line:
                # Format: "    All User Profile     : NETWORK_NAME"
                parts = line.split(":")
                if len(parts) > 1:
                    profiles.append(parts[1].strip())
                    
        if not profiles:
            return "❌ No WiFi profiles found."
            
        results = ["📶 **Saved WiFi Passwords**\n"]
        
        for profile in profiles:
            try:
                # Get details for each profile
                profile_info = subprocess.check_output(
                    ["netsh", "wlan", "show", "profile", f"name={profile}", "key=clear"], 
                    encoding="utf-8", errors="ignore"
                )
                
                password = "Not found"
                for line in profile_info.split("\n"):
                    if "Key Content" in line:
                        parts = line.split(":")
                        if len(parts) > 1:
                            password = parts[1].strip()
                            break
                            
                results.append(f"🔹 **{profile}**: {password}")
            except:
                results.append(f"🔹 **{profile}**: (Error fetching key)")
                
        # Save to a text file and open it for the user
        result_text = "\n".join(results)
        
        # Save to Documents
        docs_dir = os.path.join(os.path.expanduser("~"), "Documents")
        wifi_file = os.path.join(docs_dir, "Myra_WiFi_Passwords.txt")
        
        with open(wifi_file, "w", encoding="utf-8") as f:
            f.write(result_text)
            
        # Open the file automatically
        os.startfile(wifi_file)
                
        return result_text + f"\n\n✅ Saved and opened file: {wifi_file}"
        
    except Exception as e:
        logger.error(f"WiFi password fetch failed: {e}")
        return f"❌ Error fetching WiFi passwords: {str(e)}"

@function_tool
async def get_wifi_passwords() -> str:
    """
    Retrieves a list of saved WiFi networks and their passwords.
    Only works on Windows.
    """
    return await asyncio.to_thread(_get_wifi_passwords_sync)

# --------------------------------------------------------------------------------
# System Tools
# --------------------------------------------------------------------------------

@function_tool
async def abort_shutdown() -> str:
    """
    Cancels a scheduled system shutdown.
    """
    try:
        os.system("shutdown /a")
        return "✅ Shutdown cancelled."
    except Exception as e:
        return f"❌ Error cancelling shutdown: {e}"

# --------------------------------------------------------------------------------
# Voice Recorder
# --------------------------------------------------------------------------------

def _record_audio_sync(duration: int = 10) -> str:
    """Synchronous helper to record audio"""
    if not PYAUDIO_AVAILABLE:
        return "❌ PyAudio library not found. Cannot record audio."
        
    try:
        CHUNK = 1024
        FORMAT = pyaudio.paInt16
        CHANNELS = 1
        RATE = 44100
        
        filename = f"Voice_Rec_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.wav"
        filepath = os.path.join(RECORDINGS_DIR, filename)
        
        p = pyaudio.PyAudio()
        
        stream = p.open(format=FORMAT,
                        channels=CHANNELS,
                        rate=RATE,
                        input=True,
                        frames_per_buffer=CHUNK)
                        
        frames = []
        
        # Non-blocking way in sync function? No, this is running in thread.
        # But we need to stop eventually.
        for _ in range(0, int(RATE / CHUNK * duration)):
            data = stream.read(CHUNK)
            frames.append(data)
            
        stream.stop_stream()
        stream.close()
        p.terminate()
        
        wf = wave.open(filepath, 'wb')
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(p.get_sample_size(FORMAT))
        wf.setframerate(RATE)
        wf.writeframes(b''.join(frames))
        wf.close()
        
        # Open folder
        os.startfile(RECORDINGS_DIR)
        
        return f"✅ Audio recorded successfully: {filename}\nSaved in: {RECORDINGS_DIR}"
        
    except Exception as e:
        logger.error(f"Audio recording failed: {e}")
        return f"❌ Error recording audio: {str(e)}"

@function_tool
async def record_voice(duration_seconds: int = 10) -> str:
    """
    Records audio from the microphone.
    
    Args:
        duration_seconds: Duration to record in seconds (default 10).
        
    Returns:
        Status message with file path.
    """
    if duration_seconds > 60:
        return "❌ Maximum recording duration is 60 seconds for safety."
    if duration_seconds < 1:
        duration_seconds = 5
        
    return await asyncio.to_thread(_record_audio_sync, duration_seconds)

# --------------------------------------------------------------------------------
# Screen Recorder
# --------------------------------------------------------------------------------

def _record_screen_sync(duration: int = 10) -> str:
    """Synchronous helper to record screen"""
    if not SCREEN_REC_AVAILABLE:
        return "❌ Screen recording libraries (opencv, mss) not found."
        
    try:
        filename = f"Screen_Rec_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.avi"
        filepath = os.path.join(RECORDINGS_DIR, filename)
        
        # Screen dimensions
        with mss.mss() as sct:
            monitor = sct.monitors[1] # Primary monitor
            width = monitor["width"]
            height = monitor["height"]
            
            # Video Writer
            fourcc = cv2.VideoWriter_fourcc(*'XVID')
            out = cv2.VideoWriter(filepath, fourcc, 20.0, (width, height))
            
            start_time = datetime.datetime.now()
            
            while (datetime.datetime.now() - start_time).seconds < duration:
                img = sct.grab(monitor)
                frame = np.array(img)
                frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
                out.write(frame)
                
            out.release()
            
        # Open folder
        os.startfile(RECORDINGS_DIR)
            
        return f"✅ Screen recorded successfully: {filename}\nSaved in: {RECORDINGS_DIR}"
        
    except Exception as e:
        logger.error(f"Screen recording failed: {e}")
        return f"❌ Error recording screen: {str(e)}"

@function_tool
async def record_screen(duration_seconds: int = 10) -> str:
    """
    Records the screen activity.
    
    Args:
        duration_seconds: Duration to record in seconds (default 10).
        
    Returns:
        Status message with file path.
    """
    if duration_seconds > 60:
        return "❌ Maximum recording duration is 60 seconds for safety."
        
    return await asyncio.to_thread(_record_screen_sync, duration_seconds)
