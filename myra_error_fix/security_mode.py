import os
import cv2
import time
import asyncio
import logging
import pyttsx3
try:
    import pythoncom
except ImportError:
    pythoncom = None
from datetime import datetime
from typing import Annotated
from livekit import agents

logger = logging.getLogger(__name__)

# Global flag to control the security loop
SECURITY_MODE_ACTIVE = False

@agents.function_tool
async def start_security_mode(
    camera_index: Annotated[int, "Camera index (usually 0 for webcam)"] = 0
) -> str:
    """
    Starts the Security/CCTV mode.
    It monitors the webcam for motion. If motion is detected, it captures a photo 
    and saves it to the 'Security_Captures' folder.
    (Note: Runs in background until stopped.)
    """
    global SECURITY_MODE_ACTIVE
    
    if SECURITY_MODE_ACTIVE:
        return "⚠️ Security Mode is already active!"

    SECURITY_MODE_ACTIVE = True
    
    # Run the monitoring loop in a separate thread to avoid blocking the agent
    asyncio.create_task(asyncio.to_thread(_security_loop, camera_index))
    
    return "✅ Security Mode ACTIVATED. Monitoring for motion..."

@agents.function_tool
async def stop_security_mode() -> str:
    """
    Stops the Security/CCTV mode.
    """
    global SECURITY_MODE_ACTIVE
    if not SECURITY_MODE_ACTIVE:
        return "⚠️ Security Mode is not running."
        
    SECURITY_MODE_ACTIVE = False
    return "🛑 Security Mode DEACTIVATED."

def _security_loop(camera_index):
    """
    Background loop for motion detection.
    """
    global SECURITY_MODE_ACTIVE
    
    # Save to User's OneDrive Screenshots folder as requested
    save_dir = os.path.join(os.path.expanduser("~"), "OneDrive", "Pictures", "Screenshots")
    # Fallback if OneDrive folder doesn't exist, try standard Pictures
    if not os.path.exists(os.path.dirname(save_dir)):
         save_dir = os.path.join(os.path.expanduser("~"), "Pictures", "Screenshots")
    
    os.makedirs(save_dir, exist_ok=True)
    
    # Initialize COM for TTS in thread
    if pythoncom:
        try:
            pythoncom.CoInitialize()
        except Exception as e:
            logger.error(f"Failed to CoInitialize: {e}")

    # Initialize TTS engine for alerts
    try:
        engine = pyttsx3.init()
        engine.setProperty('rate', 150) # Speed of speech
    except Exception as e:
        logger.error(f"Failed to initialize TTS engine: {e}")
        engine = None
    
    cap = cv2.VideoCapture(camera_index)
    
    if not cap.isOpened():
        logger.error("Could not open webcam for security mode.")
        SECURITY_MODE_ACTIVE = False
        return

    # Read first frame
    ret, frame1 = cap.read()
    ret, frame2 = cap.read()
    
    last_capture_time = 0
    capture_cooldown = 5  # Seconds between captures
    
    logger.info("Security monitoring started.")
    
    captured_count = 0

    try:
        while SECURITY_MODE_ACTIVE and cap.isOpened():
            # Calculate difference between frames
            diff = cv2.absdiff(frame1, frame2)
            gray = cv2.cvtColor(diff, cv2.COLOR_BGR2GRAY)
            blur = cv2.GaussianBlur(gray, (5, 5), 0)
            _, thresh = cv2.threshold(blur, 20, 255, cv2.THRESH_BINARY)
            dilated = cv2.dilate(thresh, None, iterations=3)
            contours, _ = cv2.findContours(dilated, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
            
            motion_detected = False
            for contour in contours:
                if cv2.contourArea(contour) < 5000: # Ignore small movements
                    continue
                motion_detected = True
                break
            
            if motion_detected:
                current_time = time.time()
                if current_time - last_capture_time > capture_cooldown:
                    # Capture!
                    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
                    filename = f"Motion_Detected_{timestamp}.jpg"
                    filepath = os.path.join(save_dir, filename)
                    
                    cv2.imwrite(filepath, frame1)
                    captured_count += 1
                    logger.info(f"Motion captured: {filepath}. Total captured: {captured_count}")
                    
                    # Voice Alert
                    if engine:
                        try:
                            logger.info("Attempting to speak security alert...")
                            message = f"Security Alert! Motion detected. I have captured {captured_count} images."
                            engine.say(message)
                            engine.runAndWait()
                        except Exception as e:
                            logger.error(f"Error playing voice alert: {e}")
                    else:
                        logger.warning("TTS Engine is not initialized, cannot speak alert.")
                    
                    last_capture_time = current_time
                    
                    # TODO: Integrate with Notification Tools to send Email/Telegram
            
            # Prepare for next iteration
            frame1 = frame2
            ret, frame2 = cap.read()
            
            if not ret:
                break
                
            # Small sleep to reduce CPU usage
            time.sleep(0.1)
            
    except Exception as e:
        logger.error(f"Error in security loop: {e}")
    finally:
        cap.release()
        logger.info("Security monitoring stopped.")
