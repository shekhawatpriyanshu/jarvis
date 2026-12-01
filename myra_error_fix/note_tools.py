import os
import datetime
import logging
from livekit.agents import function_tool

logger = logging.getLogger(__name__)

# Default notes directory
NOTES_DIR = os.path.join(os.path.expanduser("~"), "Documents", "Jarvis_Notes")

@function_tool
async def create_quick_note(content: str, filename: str = None) -> str:
    """
    Creates a quick text note.
    
    Args:
        content: The text content of the note.
        filename: Optional filename. If not provided, uses timestamp.
        
    Returns:
        Status message with file path.
    """
    try:
        if not os.path.exists(NOTES_DIR):
            os.makedirs(NOTES_DIR)
            
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        
        if not filename:
            filename = f"Note_{timestamp}.txt"
        elif not filename.endswith(".txt"):
            filename += ".txt"
            
        file_path = os.path.join(NOTES_DIR, filename)
        
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(f"Timestamp: {timestamp}\n")
            f.write("-" * 20 + "\n")
            f.write(content)
            
        return f"✅ Note saved successfully: {filename}\nLocation: {NOTES_DIR}"
        
    except Exception as e:
        logger.error(f"Failed to create note: {e}")
        return f"❌ Error saving note: {str(e)}"

@function_tool
async def read_latest_note() -> str:
    """
    Reads the most recently created note from the Jarvis_Notes directory.
    
    Returns:
        Content of the latest note or a message if no notes exist.
    """
    try:
        if not os.path.exists(NOTES_DIR):
            return "No notes directory found."
            
        files = [os.path.join(NOTES_DIR, f) for f in os.listdir(NOTES_DIR) if f.endswith(".txt")]
        
        if not files:
            return "No notes found."
            
        # Get latest file
        latest_file = max(files, key=os.path.getctime)
        filename = os.path.basename(latest_file)
        
        with open(latest_file, "r", encoding="utf-8") as f:
            content = f.read()
            
        return f"📄 Latest Note ({filename}):\n\n{content}"
        
    except Exception as e:
        return f"❌ Error reading note: {str(e)}"
