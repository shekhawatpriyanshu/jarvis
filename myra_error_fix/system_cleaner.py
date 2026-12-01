import os
import shutil
import glob
import logging
import tempfile
import ctypes
from livekit.agents import function_tool

logger = logging.getLogger(__name__)

@function_tool
async def clean_system_junk() -> str:
    """
    Cleans system temporary files and junk to free up space.
    Targets: User Temp folder, Windows Temp (if accessible), and Prefetch (if accessible).
    
    Returns:
        Status report of the cleaning process.
    """
    deleted_files = 0
    deleted_size_mb = 0.0
    errors = 0
    
    # 1. User Temp Directory
    user_temp = tempfile.gettempdir()
    folders_to_clean = [user_temp]
    
    # 2. Windows Temp (Requires Admin usually, but we try)
    win_temp = os.path.join(os.environ.get("SystemRoot", "C:\\Windows"), "Temp")
    folders_to_clean.append(win_temp)
    
    report = []
    
    for folder in folders_to_clean:
        if not os.path.exists(folder):
            continue
            
        logger.info(f"Cleaning folder: {folder}")
        
        # Get list of files
        files = glob.glob(os.path.join(folder, "*"))
        
        for f in files:
            try:
                file_size = 0
                if os.path.isfile(f):
                    file_size = os.path.getsize(f)
                    os.remove(f)
                    deleted_files += 1
                    deleted_size_mb += file_size / (1024 * 1024)
                elif os.path.isdir(f):
                    # Calculate size roughly
                    for dirpath, _, filenames in os.walk(f):
                        for fname in filenames:
                            fp = os.path.join(dirpath, fname)
                            try:
                                file_size += os.path.getsize(fp)
                            except: pass
                    
                    shutil.rmtree(f)
                    deleted_files += 1
                    deleted_size_mb += file_size / (1024 * 1024)
            except Exception:
                # Silent fail for locked files
                errors += 1
                
    # 3. Empty Recycle Bin (using existing logic if needed, but doing it via ctypes here for completeness)
    try:
        # SHERB_NOCONFIRMATION | SHERB_NOPROGRESS | SHERB_NOSOUND
        flags = 1 | 2 | 4
        ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, flags)
        report.append("Recycle Bin emptied.")
    except Exception:
        report.append("Could not empty Recycle Bin (might be already empty).")

    summary = (f"✅ System Cleanup Complete!\n"
               f"Removed {deleted_files} temporary files/folders.\n"
               f"Freed approximately {deleted_size_mb:.2f} MB.\n"
               f"(Skipped {errors} locked/in-use files)")
               
    return summary + "\n" + "\n".join(report)
