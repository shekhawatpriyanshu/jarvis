import os
import shutil
import logging
from typing import List, Dict
from livekit.agents import function_tool

logger = logging.getLogger(__name__)

# File type definitions
FILE_TYPES = {
    "Images": [".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tiff", ".ico", ".svg", ".webp", ".heic"],
    "Documents": [".pdf", ".doc", ".docx", ".txt", ".rtf", ".odt", ".xls", ".xlsx", ".csv", ".ppt", ".pptx"],
    "Audio": [".mp3", ".wav", ".aac", ".flac", ".ogg", ".m4a", ".wma"],
    "Videos": [".mp4", ".avi", ".mkv", ".mov", ".wmv", ".flv", ".webm", ".m4v"],
    "Archives": [".zip", ".rar", ".7z", ".tar", ".gz", ".iso"],
    "Code": [".py", ".js", ".html", ".css", ".java", ".cpp", ".c", ".h", ".json", ".xml", ".sql", ".sh", ".bat", ".ps1"],
    "Executables": [".exe", ".msi", ".apk", ".app", ".dmg", ".deb", ".rpm"]
}

@function_tool
async def organize_files(directory_path: str = None) -> str:
    """
    Organizes files in the specified directory into categorized folders (Images, Documents, etc.).
    If no path is provided, it defaults to the user's Downloads folder.
    
    Args:
        directory_path: The absolute path of the directory to organize.
        
    Returns:
        A summary string of what was organized.
    """
    try:
        if not directory_path:
            # Default to Downloads folder
            directory_path = os.path.join(os.path.expanduser("~"), "Downloads")
            
        if not os.path.exists(directory_path):
            return f"Error: Directory not found: {directory_path}"
            
        logger.info(f"Organizing directory: {directory_path}")
        
        # Stats for report
        moved_count = 0
        categories_used = set()
        
        # Scan files
        for filename in os.listdir(directory_path):
            file_path = os.path.join(directory_path, filename)
            
            # Skip directories and self (if script is running there)
            if os.path.isdir(file_path) or filename.startswith("."):
                continue
                
            _, ext = os.path.splitext(filename)
            ext = ext.lower()
            
            if not ext:
                continue
                
            # Find category
            target_category = "Others"
            for category, extensions in FILE_TYPES.items():
                if ext in extensions:
                    target_category = category
                    break
            
            # Create category folder
            category_path = os.path.join(directory_path, target_category)
            if not os.path.exists(category_path):
                os.makedirs(category_path)
                
            # Move file
            target_path = os.path.join(category_path, filename)
            
            # Handle duplicate names
            if os.path.exists(target_path):
                base, extension = os.path.splitext(filename)
                counter = 1
                while os.path.exists(target_path):
                    new_name = f"{base}_{counter}{extension}"
                    target_path = os.path.join(category_path, new_name)
                    counter += 1
            
            shutil.move(file_path, target_path)
            moved_count += 1
            categories_used.add(target_category)
            
        if moved_count == 0:
            return f"No files needed organizing in {directory_path}."
            
        return f"✅ Successfully organized {moved_count} files into: {', '.join(categories_used)} in {directory_path}."
        
    except Exception as e:
        logger.error(f"Error organizing files: {e}")
        return f"❌ Error organizing files: {str(e)}"
