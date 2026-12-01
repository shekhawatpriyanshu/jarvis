"""
Image Converter Tools - Image to PDF and OCR Text Extraction
Provides LiveKit compatible function tools for image conversion
"""

import os
from datetime import datetime
from PIL import Image
import pytesseract
from livekit.agents import function_tool
import asyncio
from pathlib import Path
import subprocess
import tempfile

# Tesseract path resolution
import shutil

def find_tesseract():
    # 1. Check environment variable
    env_path = os.getenv('TESSERACT_CMD')
    if env_path and os.path.exists(env_path):
        return env_path

    # 2. Check PATH
    if shutil.which("tesseract"):
        return "tesseract"
    
    # 3. Common Windows paths
    common_paths = [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe")
    ]
    
    for p in common_paths:
        if os.path.exists(p):
            return p
    return None

tess_path = find_tesseract()
if tess_path:
    pytesseract.pytesseract.tesseract_cmd = tess_path
else:
    print("Warning: Tesseract-OCR not found. Image conversion features may fail.")

# Output directory
CONVERTED_FILES_DIR = os.path.join(os.path.dirname(__file__), "converted_files")
os.makedirs(CONVERTED_FILES_DIR, exist_ok=True)

# NOTE: Removed local TTS helper so MYRA (agent) will speak tool results.
def speak_text(text: str):
    """
    Placeholder kept for backward compatibility. Do NOT perform local TTS.
    Tools should return messages; the agent (MYRA) will speak them.
    """
    # Intentionally no-op to ensure MYRA speaks instead of local TTS
    return


def open_pdf_in_chrome(pdf_path):
    """Open PDF in Chrome browser instead of default viewer"""
    try:
        # Try to find Chrome installation
        chrome_paths = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
            os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
        ]
        
        chrome_exe = None
        for path in chrome_paths:
            if os.path.exists(path):
                chrome_exe = path
                break
        
        if chrome_exe:
            # Convert to file URL for Chrome
            file_url = f"file:///{os.path.abspath(pdf_path).replace(chr(92), '/')}"
            subprocess.Popen([chrome_exe, file_url])
            return True
        else:
            # If Chrome not found, use default viewer
            os.startfile(pdf_path)
            return True
    except Exception as e:
        print(f"⚠️ Error opening in Chrome: {e}")
        try:
            os.startfile(pdf_path)
            return True
        except:
            return False


def optimize_image_for_pdf(image_path, max_width=1600, max_height=2400):
    """
    Optimize image for PDF - resize to fit within Word's constraints
    Returns path to optimized image
    """
    img = Image.open(image_path)
    
    # Convert to RGB if needed
    if img.mode in ('RGBA', 'LA', 'P'):
        background = Image.new('RGB', img.size, (255, 255, 255))
        if img.mode == 'P':
            img = img.convert('RGBA')
        if img.mode == 'RGBA':
            background.paste(img, mask=img.split()[-1])
        else:
            background.paste(img)
        img = background
    elif img.mode != 'RGB':
        img = img.convert('RGB')
    
    # Resize to fit within Word page limits
    if img.width > max_width or img.height > max_height:
        ratio = min(max_width / img.width, max_height / img.height)
        new_size = (int(img.width * ratio), int(img.height * ratio))
        img = img.resize(new_size, Image.Resampling.LANCZOS)
    
    # Compress quality to reduce file size
    with tempfile.NamedTemporaryFile(suffix='.jpg', delete=False) as tmp:
        img.save(tmp.name, 'JPEG', quality=80, optimize=True)
        return tmp.name


@function_tool
async def image_to_pdf_converter(image_paths: list[str] = None) -> str:
    """
    Convert multiple JPG/PNG images to a single PDF file using img2pdf.
    Optimized for Word compatibility - no size exceeding issues.
    If no image_paths provided, user will be prompted to select files.
    
    Args:
        image_paths: List of image file paths to convert (optional)
    
    Returns:
        Status message with PDF file location
    """
    try:
        from tkinter import filedialog
        import tkinter as tk
        
        # If no paths provided, ask user to select
        if not image_paths:
            root = tk.Tk()
            root.withdraw()
            root.attributes("-topmost", True)
            
            file_paths = filedialog.askopenfilenames(
                title="Select Images for PDF Conversion",
                filetypes=[("Image files", "*.png *.jpg *.jpeg *.bmp *.gif *.tiff")]
            )
            root.destroy()
            
            if not file_paths:
                return "❌ No images selected for PDF conversion"
            
            image_paths = list(file_paths)
        
        if not image_paths:
            return "❌ No image paths provided"
        
        # Optimize all images first
        optimized_images = []
        for path in image_paths:
            if not os.path.exists(path):
                return f"❌ File not found: {path}"
            
            try:
                opt_path = optimize_image_for_pdf(path)
                optimized_images.append(opt_path)
            except Exception as e:
                return f"❌ Error processing image {path}: {str(e)}"
        
        if not optimized_images:
            return "❌ No valid images to convert"
        
        # Generate PDF filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        pdf_filename = f"images_to_pdf_{timestamp}.pdf"
        pdf_path = os.path.join(CONVERTED_FILES_DIR, pdf_filename)
        
        # Try using img2pdf if available
        try:
            import img2pdf
            
            # Convert images to PDF using img2pdf (better for compatibility)
            with open(pdf_path, "wb") as f:
                f.write(img2pdf.convert(optimized_images))
        except ImportError:
            # Fallback to PIL if img2pdf not available
            image_list = []
            for opt_path in optimized_images:
                image_list.append(Image.open(opt_path).convert('RGB'))
            
            if len(image_list) == 1:
                image_list[0].save(pdf_path, "PDF", optimize=True)
            else:
                image_list[0].save(
                    pdf_path,
                    "PDF",
                    optimize=True,
                    save_all=True,
                    append_images=image_list[1:]
                )
        except Exception as e:
            return f"❌ Error saving PDF: {str(e)}"
        
        # Cleanup temp files
        try:
            for opt_path in optimized_images:
                if os.path.exists(opt_path):
                    os.remove(opt_path)
        except:
            pass
        
        # Announce and open the file in Chrome
        try:
            open_pdf_in_chrome(pdf_path)
        except:
            pass
        
        file_count = len(image_paths)
        pdf_size_mb = os.path.getsize(pdf_path) / (1024 * 1024)
        return f"✅ PDF created successfully (Word compatible)!\n📁 Location: {pdf_path}\n📄 {file_count} image(s) | Size: {pdf_size_mb:.2f} MB"
    
    except Exception as e:
        error_msg = f"❌ PDF conversion error: {str(e)}"
        print(error_msg)
        import traceback
        print(traceback.format_exc())
        return error_msg


@function_tool
async def extract_text_from_image(image_path: str = None) -> str:
    """
    Extract text from image using OCR (Tesseract).
    Supports English and Hindi text extraction.
    If no path provided, user will be prompted to select file.
    
    Args:
        image_path: Path to image file (optional)
    
    Returns:
        Extracted text from image
    """
    try:
        from tkinter import filedialog
        import tkinter as tk
        
        # If no path provided, ask user to select
        if not image_path:
            root = tk.Tk()
            root.withdraw()
            root.attributes("-topmost", True)
            
            file_path = filedialog.askopenfilename(
                title="Select Image for Text Extraction (OCR)",
                filetypes=[("Image files", "*.png *.jpg *.jpeg *.bmp *.gif")]
            )
            root.destroy()
            
            if not file_path:
                return "❌ No image selected for text extraction"
            
            image_path = file_path
        
        if not os.path.exists(image_path):
            return f"❌ File not found: {image_path}"
        
        # Extract text using OCR
        img = Image.open(image_path)
        extracted_text = pytesseract.image_to_string(img, lang="eng+hin")
        
        if not extracted_text.strip():
            return "⚠️ No readable text found in the image"
        
        # Save extracted text
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        txt_filename = f"extracted_text_{timestamp}.txt"
        txt_path = os.path.join(CONVERTED_FILES_DIR, txt_filename)
        
        # Save with UTF-16 to support Hindi/Unicode
        with open(txt_path, "w", encoding="utf-16") as f:
            f.write(extracted_text)
        
        # Announce and open the file
        try:
            os.startfile(txt_path)
        except:
            pass  # File will still be created even if can't open
        
        # Return preview of extracted text
        preview = extracted_text[:500] if len(extracted_text) > 500 else extracted_text
        
        return f"✅ Text extraction successful!\n\n📋 Extracted Text:\n{preview}\n\n📁 Full text saved to: {txt_path}"
    
    except Exception as e:
        error_msg = f"❌ OCR extraction error: {str(e)}"
        print(error_msg)
        return error_msg


@function_tool
async def batch_image_to_pdf(folder_path: str = None) -> str:
    """
    Convert all images in a folder to PDF using img2pdf.
    Word-compatible PDF creation.
    
    Args:
        folder_path: Path to folder containing images (optional)
    
    Returns:
        Status message
    """
    try:
        from tkinter import filedialog
        import tkinter as tk
        
        if not folder_path:
            root = tk.Tk()
            root.withdraw()
            root.attributes("-topmost", True)
            
            folder_path = filedialog.askdirectory(
                title="Select Folder with Images"
            )
            root.destroy()
            
            if not folder_path:
                return "❌ No folder selected"
        
        if not os.path.isdir(folder_path):
            return f"❌ Folder not found: {folder_path}"
        
        # Find all images in folder
        image_files = []
        for ext in ['*.jpg', '*.jpeg', '*.png', '*.bmp', '*.gif', '*.tiff']:
            image_files.extend(Path(folder_path).glob(ext))
            image_files.extend(Path(folder_path).glob(ext.upper()))
        
        if not image_files:
            return f"❌ No images found in folder: {folder_path}"
        
        # Sort by filename
        image_files = sorted(image_files)
        
        # Optimize all images first
        optimized_images = []
        for img_file in image_files:
            try:
                opt_path = optimize_image_for_pdf(str(img_file))
                optimized_images.append(opt_path)
            except Exception as e:
                print(f"⚠️ Skipping {img_file}: {e}")
                pass
        
        if not optimized_images:
            return "❌ Could not load any images"
        
        # Generate PDF
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        pdf_filename = f"batch_images_to_pdf_{timestamp}.pdf"
        pdf_path = os.path.join(CONVERTED_FILES_DIR, pdf_filename)
        
        # Try using img2pdf for better compatibility
        try:
            import img2pdf
            
            with open(pdf_path, "wb") as f:
                f.write(img2pdf.convert(optimized_images))
        except ImportError:
            # Fallback to PIL
            image_list = []
            for opt_path in optimized_images:
                image_list.append(Image.open(opt_path).convert('RGB'))
            
            if len(image_list) == 1:
                image_list[0].save(pdf_path, "PDF", optimize=True)
            else:
                image_list[0].save(
                    pdf_path,
                    "PDF",
                    optimize=True,
                    save_all=True,
                    append_images=image_list[1:]
                )
        except Exception as e:
            return f"❌ Error saving batch PDF: {str(e)}"
        
        # Cleanup temp files
        try:
            for opt_path in optimized_images:
                if os.path.exists(opt_path):
                    os.remove(opt_path)
        except:
            pass
        
        # Announce and open the file in Chrome
        try:
            open_pdf_in_chrome(pdf_path)
        except:
            pass
        
        pdf_size_mb = os.path.getsize(pdf_path) / (1024 * 1024)
        return f"✅ Batch PDF created (Word compatible)!\n📁 Location: {pdf_path}\n📄 {len(optimized_images)} image(s) | Size: {pdf_size_mb:.2f} MB"
    
    except Exception as e:
        error_msg = f"❌ Batch conversion error: {str(e)}"
        print(error_msg)
        import traceback
        print(traceback.format_exc())
        return error_msg


if __name__ == "__main__":
    print("Image Converter Tools Loaded")
    print("Available tools:")
    print("  - image_to_pdf_converter()")
    print("  - extract_text_from_image()")
    print("  - batch_image_to_pdf()")
    
