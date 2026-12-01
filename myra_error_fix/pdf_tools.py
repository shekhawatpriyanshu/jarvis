import os
from pathlib import Path
from typing import Dict, List, Optional
import pypdf
from PIL import Image
from livekit.agents import function_tool

# Try imports for advanced features (Active Window / OCR)
try:
    import win32gui
    import win32com.client
    HAS_WIN32 = True
except ImportError:
    HAS_WIN32 = False

try:
    import pytesseract
    from pdf2image import convert_from_path
    HAS_OCR = True
except ImportError:
    HAS_OCR = False


base_dir = Path(__file__).resolve().parent.parent.parent


def _is_image_file(path: str) -> bool:
    lowered = path.lower()
    return lowered.endswith((".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp", ".gif", ".jfif", ".heic"))



def _resolve_folder_path(path_str: str) -> Optional[str]:
    """
    Resolves a folder path from a string.
    Handles absolute paths, relative paths, and common user folders (case-insensitive).
    """
    if not path_str:
        return None
        
    # 1. Check if it's an absolute path or exists relative to CWD
    if os.path.exists(path_str) and os.path.isdir(path_str):
        return path_str
        
    # 2. Check user profile folders
    user_profile = os.environ.get('USERPROFILE', '')
    if user_profile:
        # Map common names
        common_folders = {
            "desktop": "Desktop",
            "downloads": "Downloads",
            "documents": "Documents",
            "pictures": "Pictures",
            "music": "Music",
            "videos": "Videos"
        }
        
        lower_path = path_str.lower().strip()
        if lower_path in common_folders:
            candidate = os.path.join(user_profile, common_folders[lower_path])
            if os.path.exists(candidate) and os.path.isdir(candidate):
                return candidate
                
        # Also try direct join with user profile
        candidate = os.path.join(user_profile, path_str)
        if os.path.exists(candidate) and os.path.isdir(candidate):
            return candidate

    return None



def _get_active_explorer_path() -> Optional[str]:
    """Uses COM to get the full path of the active Windows Explorer window."""
    if not HAS_WIN32:
        return None
        
    try:
        hwnd = win32gui.GetForegroundWindow()
        shell = win32com.client.Dispatch("Shell.Application")
        for window in shell.Windows():
            if int(window.HWND) == int(hwnd):
                # Check if it's a folder location
                try:
                    path = window.Document.Folder.Self.Path
                    return path
                except Exception:
                    pass # Not a typical folder window
    except Exception:
        pass
    return None

@function_tool
async def scan_active_folder() -> str:
    """
    Identifies the currently active Windows Explorer folder and lists its contents.
    Returns a summary of files (PDFs, Images, etc.) found in the active folder.
    Use this to understand what files are available to work with.
    """
    path = _get_active_explorer_path()
    
    # Fallback to resolving generic names if active window detection fails
    if not path:
        # Try to guess from window title as last resort
        try:
            import pygetwindow as gw
            active = gw.getActiveWindow()
            if active and active.title:
                resolved = _resolve_folder_path(active.title)
                if resolved:
                    path = resolved
        except:
            pass
            
    if not path:
        return "❌ Could not detect an active File Explorer window. Please click on the folder you want me to read."
    
    if not os.path.exists(path):
        return f"❌ Detected path '{path}' but it does not exist."
        
    try:
        files = os.listdir(path)
        pdfs = [f for f in files if f.lower().endswith('.pdf')]
        images = [f for f in files if f.lower().endswith(('.png', '.jpg', '.jpeg'))]
        docs = [f for f in files if f.lower().endswith(('.docx', '.txt', '.md'))]
        
        summary = f"📂 **Active Folder:** {path}\n"
        if pdfs:
            summary += f"📄 **PDFs ({len(pdfs)}):** {', '.join(pdfs[:5])}" + ("..." if len(pdfs)>5 else "") + "\n"
        if images:
            summary += f"🖼️ **Images ({len(images)}):** {', '.join(images[:5])}" + ("..." if len(images)>5 else "") + "\n"
        if docs:
            summary += f"📝 **Docs ({len(docs)}):** {', '.join(docs[:5])}" + ("..." if len(docs)>5 else "")
            
        if not (pdfs or images or docs):
             summary += "⚠️ No compatible files (PDF, Image, Doc) found."
             
        return summary
    except Exception as e:
        return f"❌ Error scanning folder: {e}"


@function_tool
async def convert_folder_images_to_pdf(folder: str, output_filename: str = "") -> Dict[str, object]:
    if not folder or not isinstance(folder, str):
        return {"success": False, "error": "Folder path is required"}

    folder_path_str = _resolve_folder_path(folder)
    
    if not folder_path_str:
         return {"success": False, "error": f"Folder not found: {folder}"}
         
    folder_path = Path(folder_path_str)

    image_files: List[Path] = []

    for name in sorted(os.listdir(folder_path)):
        full_path = folder_path / name
        if full_path.is_file() and _is_image_file(str(full_path)):
            image_files.append(full_path)

    if not image_files:
        return {"success": False, "error": "No image files found in folder"}

    images: List[Image.Image] = []
    first_image: Optional[Image.Image] = None

    try:
        for idx, img_path in enumerate(image_files):
            img = Image.open(str(img_path))
            if img.mode in ("RGBA", "LA"):
                img = img.convert("RGB")
            if idx == 0:
                first_image = img
            else:
                images.append(img)

        if not first_image:
            return {"success": False, "error": "Could not load first image"}

        output_dir = base_dir / "generated_pdfs"
        output_dir.mkdir(parents=True, exist_ok=True)

        if output_filename:
            output_name = output_filename
        else:
            output_name = f"jarvis_images.pdf"

        if not output_name.lower().endswith(".pdf"):
            output_name = output_name + ".pdf"

        output_path = output_dir / output_name

        first_image.save(str(output_path), "PDF", resolution=100.0, save_all=True, append_images=images)

        return {
            "success": True,
            "pdf_path": str(output_path),
            "image_count": len(image_files),
        }
    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        try:
            if first_image:
                first_image.close()
        except Exception:
            pass
        for img in images:
            try:
                img.close()
            except Exception:
                pass




def _find_pdf_file(filename_or_path: str) -> Optional[str]:
    """Helper to find a PDF file if the path is not absolute."""
    # Clean input
    clean_name = filename_or_path.strip().strip('"\'')
    
    # 1. Check exact path
    if os.path.exists(clean_name) and os.path.isfile(clean_name):
        return clean_name
        
    # 2. Check with .pdf extension if missing
    if not clean_name.lower().endswith('.pdf'):
        clean_name_pdf = clean_name + ".pdf"
    else:
        clean_name_pdf = clean_name
        
    if os.path.exists(clean_name_pdf) and os.path.isfile(clean_name_pdf):
        return clean_name_pdf

    # 3. Check common locations
    search_dirs = [
        os.getcwd(),
        os.path.join(os.environ.get('USERPROFILE', ''), 'Desktop'),
        os.path.join(os.environ.get('USERPROFILE', ''), 'Documents'),
        os.path.join(os.environ.get('USERPROFILE', ''), 'Downloads'),
    ]
    
    # Search in directories
    for d in search_dirs:
        if not os.path.exists(d):
            continue
            
        # a. Exact match in dir
        p1 = os.path.join(d, clean_name)
        if os.path.exists(p1) and os.path.isfile(p1):
            return p1
            
        # b. Match with .pdf in dir
        p2 = os.path.join(d, clean_name_pdf)
        if os.path.exists(p2) and os.path.isfile(p2):
            return p2
            
        # c. Case-insensitive search in dir
        try:
            files = os.listdir(d)
            for f in files:
                if f.lower() == clean_name.lower() or f.lower() == clean_name_pdf.lower():
                    return os.path.join(d, f)
        except OSError:
            pass
            
    return None


@function_tool
async def read_pdf_text(file_path: str, max_pages: int = 50) -> Dict[str, object]:
    """Reads text from a PDF file. Can accept full path or filename if in standard folders."""
    real_path = _find_pdf_file(file_path)
    if not real_path:
         return {"success": False, "error": f"File not found: {file_path}"}
    
    try:
        text = ""
        with open(real_path, 'rb') as f:
            reader = pypdf.PdfReader(f)
            num_pages = len(reader.pages)
            pages_to_read = min(num_pages, max_pages)
            for i in range(pages_to_read):
                try:
                    page = reader.pages[i]
                    extracted = page.extract_text()
                    if extracted:
                        text += extracted + "\n"
                except Exception:
                    continue
            
        if not text.strip():
            # Try OCR if standard extraction failed
            ocr_text = ""
            if HAS_OCR:
                try:
                    # Check if pdf2image is available
                    images = convert_from_path(real_path, last_page=min(5, num_pages))
                    for img in images:
                        ocr_text += pytesseract.image_to_string(img) + "\n"
                except Exception as ocr_e:
                    ocr_text = f" (OCR Failed: {str(ocr_e)})"
            
            if ocr_text.strip():
                return {"success": True, "text": f"[OCR Extracted Text]\n{ocr_text}", "page_count": num_pages, "file_path": real_path}

            return {"success": False, "error": "No text could be extracted from this PDF (it might be an image scan). Installed OCR tools could not read it either."}
                
        return {"success": True, "text": text, "page_count": num_pages, "file_path": real_path}
    except Exception as e:
        return {"success": False, "error": str(e)}

@function_tool
async def read_active_pdf(max_pages: int = 50) -> Dict[str, object]:
    """
    Attempts to identify the currently active PDF window or active Explorer folder and read PDF content.
    If a PDF file is open, it reads it.
    If a Folder is open, it looks for PDFs inside it and reads the first one found.
    """
    # 1. Try robust COM-based active folder detection first
    folder_path = _get_active_explorer_path()
    
    if folder_path:
        # User is in Explorer, look for PDFs
        try:
             pdf_files = [f for f in os.listdir(folder_path) if f.lower().endswith('.pdf')]
             if not pdf_files:
                 return {"success": False, "error": f"Active folder '{folder_path}' contains no PDF files."}
             
             # Sort by most recently modified
             pdf_files.sort(key=lambda x: os.path.getmtime(os.path.join(folder_path, x)), reverse=True)
             
             most_recent_pdf = pdf_files[0]
             full_path = os.path.join(folder_path, most_recent_pdf)
             
             return await read_pdf_text(full_path, max_pages)
        except Exception as e:
            return {"success": False, "error": f"Error scanning active folder: {str(e)}"}

    # 2. If not Explorer, fallback to Window Title heuristics (existing logic)
    try:
        import pygetwindow as gw
        active_window = gw.getActiveWindow()
        if not active_window:
            return {"success": False, "error": "No active window found"}
            
        title = active_window.title
        if not title:
            return {"success": False, "error": "Active window has no title"}

        # Case 1: Active window is a PDF file (title contains .pdf)
        pdf_filename = None
        
        # 1. Look for explicit .pdf word
        words = title.split()
        for word in words:
            clean_word = word.strip('"\'()[]')
            if clean_word.lower().endswith('.pdf'):
                pdf_filename = clean_word
                break
                
        if not pdf_filename:
             # 2. Try split by separator ' - ' 
             parts = title.split(' - ')
             for part in parts:
                 if part.lower().endswith('.pdf'):
                     pdf_filename = part.strip()
                     break

        if pdf_filename:
             # Now try to find this file
             full_path = _find_pdf_file(pdf_filename)
             if full_path:
                 return await read_pdf_text(full_path, max_pages)
             # If not found directly, continue to see if it's a folder (unlikely if .pdf in title, but possible)

        # Case 2: Active window is a Folder (Explorer)
        # We need to find the path of this folder.
        # Since we can't easily get the path from title (titles are just folder names),
        # we try to map the title to common paths or use the title as a directory search.
        
        # Heuristic: Check if 'title' is a valid directory path (unlikely for Explorer title)
        # Or check if 'title' matches a folder in User Profile
        
        user_profile = os.environ.get('USERPROFILE', '')
        common_paths = [
            os.path.join(user_profile, 'Desktop'),
            os.path.join(user_profile, 'Documents'),
            os.path.join(user_profile, 'Downloads'),
            user_profile,
            "C:\\"
        ]
        
        target_folder = None
        
        # Direct path match (rare but possible)
        if os.path.isdir(title):
            target_folder = title
        
        # Check common folders
        if not target_folder:
            for parent in common_paths:
                possible = os.path.join(parent, title)
                if os.path.isdir(possible):
                    target_folder = possible
                    break
        
        # If we found a likely folder, look for PDFs inside
        if target_folder:
             pdf_files = [f for f in os.listdir(target_folder) if f.lower().endswith('.pdf')]
             if not pdf_files:
                 return {"success": False, "error": f"Found folder '{target_folder}' but it contains no PDF files."}
             
             # Read the first one, or maybe the most recently modified?
             # Let's sort by modification time to get the "active" one
             pdf_files.sort(key=lambda x: os.path.getmtime(os.path.join(target_folder, x)), reverse=True)
             
             most_recent_pdf = pdf_files[0]
             full_path = os.path.join(target_folder, most_recent_pdf)
             
             return await read_pdf_text(full_path, max_pages)

        if pdf_filename:
             return {"success": False, "error": f"Found filename '{pdf_filename}' in title but could not locate the file on disk."}

        return {"success": False, "error": f"Could not identify a PDF file or active folder from window title: '{title}'"}
        
    except Exception as e:
        return {"success": False, "error": f"Error reading active PDF: {str(e)}"}



@function_tool
async def merge_pdfs_in_folder(folder: str, output_filename: str = "") -> Dict[str, object]:
    """Merges all PDF files in a folder into one."""
    resolved_folder = _resolve_folder_path(folder)
    
    if not resolved_folder:
        return {"success": False, "error": f"Folder not found: {folder}"}

    folder = resolved_folder # Use the resolved full path

    try:
        pdf_files = []
        for f in sorted(os.listdir(folder)):
            if f.lower().endswith('.pdf'):
                pdf_files.append(os.path.join(folder, f))
        
        if not pdf_files:
            return {"success": False, "error": "No PDF files found in this folder."}
            
        merger = pypdf.PdfMerger()
        for pdf in pdf_files:
            merger.append(pdf)
            
        output_dir = base_dir / "generated_pdfs"
        output_dir.mkdir(parents=True, exist_ok=True)
        
        if output_filename:
            output_name = output_filename
        else:
            folder_name = os.path.basename(folder)
            output_name = f"{folder_name}_merged.pdf"
            
        if not output_name.lower().endswith(".pdf"):
            output_name += ".pdf"
            
        output_path = output_dir / output_name
        
        merger.write(str(output_path))
        merger.close()
        
        # --- NEW: Also save to the source folder for convenience ---
        try:
            source_save_path = os.path.join(folder, output_name)
            import shutil
            shutil.copy2(str(output_path), source_save_path)
            # Return BOTH paths so the user knows
            return {
                "success": True, 
                "pdf_path": str(output_path),
                "saved_in_source_folder": source_save_path,
                "file_count": len(pdf_files)
            }
        except Exception:
             # Fallback if we can't write to source folder (permissions etc.)
             pass
        
        return {
            "success": True, 
            "pdf_path": str(output_path),
            "file_count": len(pdf_files)
        }
    except Exception as e:
        return {"success": False, "error": str(e)}

