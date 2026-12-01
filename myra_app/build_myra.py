#!/usr/bin/env python3
# build_myra.py — MYRA 2.0 Professional EXE Builder
# ═══════════════════════════════════════════════════════════════════════════════
# Run this script ONCE from your project root:
#     python build_myra.py
#
# It will:
#   1. Check/install dependencies
#   2. Generate MYRA.ico (if not present)
#   3. Build MYRA.exe (one-file, no console)
#   4. Create dist/MYRA/ with the final EXE
# ═══════════════════════════════════════════════════════════════════════════════

import os
import sys
import subprocess
 
import shutil
import struct
import time
from pathlib import Path

# ── Colors for terminal output ─────────────────────────────────────────────────
def _c(code, text): return f"\033[{code}m{text}\033[0m"
BLUE  = lambda t: _c("94", t)
GREEN = lambda t: _c("92", t)
RED   = lambda t: _c("91", t)
CYAN  = lambda t: _c("96", t)
BOLD  = lambda t: _c("1",  t)
DIM   = lambda t: _c("2",  t)

def banner():
    print()
    print(BOLD(CYAN("  ╔══════════════════════════════════════════════╗")))
    print(BOLD(CYAN("  ║         MYRA 2.0  —  EXE Builder             ║")))
    print(BOLD(CYAN("  ║     Professional AI Assistant Packager        ║")))
    print(BOLD(CYAN("  ╚══════════════════════════════════════════════╝")))
    print()

def step(n, total, msg):
    print(f"\n  {CYAN(f'[{n}/{total}]')} {BOLD(msg)}")

def ok(msg):   print(f"       {GREEN('✓')} {msg}")
def warn(msg): print(f"       {_c('93','⚠')} {msg}")
def err(msg):  print(f"       {RED('✗')} {msg}")
def info(msg): print(f"       {DIM('→')} {msg}")


# ══════════════════════════════════════════════════════════════════════════════
# 1. Dependency check
# ══════════════════════════════════════════════════════════════════════════════

REQUIRED_PACKAGES = [
    "pyinstaller",
    "PySide6",
]

def check_and_install_deps(total_steps):
    step(1, total_steps, "Checking dependencies")
    for pkg in REQUIRED_PACKAGES:
        try:
            __import__(pkg.replace("-","_").split("[")[0])
            ok(f"{pkg} — found")
        except ImportError:
            warn(f"{pkg} — not found. Installing…")
            result = subprocess.run(
                [sys.executable, "-m", "pip", "install", pkg, "-q"],
                capture_output=True
            )
            if result.returncode == 0:
                ok(f"{pkg} — installed")
            else:
                err(f"Failed to install {pkg}. Please run: pip install {pkg}")
                sys.exit(1)


# ══════════════════════════════════════════════════════════════════════════════
# 2. Generate icon
# ══════════════════════════════════════════════════════════════════════════════

def _make_ico(path: Path):
    """Create a minimal ICO file with a blue hexagon (pure Python, no Pillow needed)."""
    try:
        from PIL import Image, ImageDraw, ImageFont
        # Create 256x256 icon with blue gradient + MYRA text
        for size in [16, 32, 48, 64, 128, 256]:
            pass  # will use PIL method below

        images = []
        for sz in [16, 32, 48, 64, 128, 256]:
            img = Image.new("RGBA", (sz, sz), (0,0,0,0))
            d   = ImageDraw.Draw(img)
            # Background circle
            d.ellipse([0, 0, sz-1, sz-1], fill=(10, 30, 70, 255))
            # Hexagon
            cx, cy, r = sz//2, sz//2, int(sz*0.42)
            import math
            pts = [(cx + r*math.cos(math.radians(60*i-30)),
                    cy + r*math.sin(math.radians(60*i-30))) for i in range(6)]
            d.polygon(pts, outline=(40,160,255,220), fill=(10,50,120,200))
            # "M" letter
            try:
                font_size = max(8, sz//3)
                fnt = ImageFont.truetype("arial.ttf", font_size)
            except Exception:
                fnt = ImageFont.load_default()
            bbox = d.textbbox((0,0), "M", font=fnt)
            tw = bbox[2]-bbox[0]; th = bbox[3]-bbox[1]
            d.text((cx-tw//2, cy-th//2), "M", fill=(180,220,255,255), font=fnt)
            images.append(img)
        images[0].save(str(path), format="ICO",
                       sizes=[(i.width, i.height) for i in images],
                       append_images=images[1:])
        return True
    except ImportError:
        pass

    # Fallback: minimal ICO (16x16 blue square) without Pillow
    # ICO format: header + directory + bitmap
    def _minimal_ico(filepath):
        # 16×16 32-bit ARGB ICO
        width = height = 16
        # ICONDIRHEADER
        header = struct.pack("<HHH", 0, 1, 1)
        # ICONDIRENTRY
        img_data = _bmp_32bpp(width, height, (10, 60, 180))
        entry = struct.pack("<BBBBHHII",
            width, height, 0, 0, 1, 32,
            len(img_data), 6 + 16)  # 6=header, 16=entry
        with open(filepath, "wb") as f:
            f.write(header + entry + img_data)

    def _bmp_32bpp(w, h, color):
        r, g, b = color
        # BITMAPINFOHEADER
        hdr = struct.pack("<IiiHHIIiiII",
            40, w, h*2, 1, 32, 0,
            w*h*4, 0, 0, 0, 0)
        # Pixel data (bottom-up)
        pixels = bytes([b, g, r, 255]) * (w * h)
        # XOR mask + AND mask
        and_mask = bytes(w * h // 8)
        return hdr + pixels + and_mask

    _minimal_ico(path)
    return True


def create_icon(total_steps):
    step(2, total_steps, "Generating icon")
    ico_path = Path("MYRA.ico")
    if ico_path.exists():
        ok("MYRA.ico already exists — using it")
        return ico_path
    try:
        _make_ico(ico_path)
        ok("MYRA.ico created")
    except Exception as e:
        warn(f"Icon creation failed ({e}) — building without icon")
        return None
    return ico_path


# ══════════════════════════════════════════════════════════════════════════════
# 3. Collect hidden imports & data files
# ══════════════════════════════════════════════════════════════════════════════

# All modules that PyInstaller might miss (dynamic imports, plugins, etc.)
HIDDEN_IMPORTS = [
    # LiveKit
    "livekit", "livekit.agents", "livekit.plugins.google",
    "livekit.plugins.noise_cancellation", "livekit.plugins.silero",
    # Google / Gemini
    "google.generativeai", "google.genai", "google.auth",
    "google.api_core", "google.protobuf",
    # PySide6
    "PySide6.QtCore", "PySide6.QtGui", "PySide6.QtWidgets",
    "PySide6.QtMultimedia", "PySide6.QtNetwork",
    # Audio / Video
    "pyaudio", "pyttsx3", "edge_tts",
    "cv2", "mss", "PIL", "PIL.Image",
    # Data
    "psutil", "requests", "dotenv", "fuzzywuzzy",
    "Levenshtein", "rapidfuzz",
    # Windows
    "win32com", "win32com.client", "pythoncom", "win32gui",
    "pycaw", "pycaw.pycaw", "comtypes", "wmi",
    "pynput", "pynput.keyboard", "pynput.mouse",
    # Office
    "openpyxl", "xlrd", "xlwt",
    # Network
    "speedtest", "phonenumbers", "duckduckgo_search",
    "qrcode", "pyperclip", "pygetwindow",
    # PDF / OCR
    "pypdf", "pdf2image", "pytesseract",
    # Other
    "wikipedia", "yt_dlp", "websockets",
    "distro", "typing_inspection",
    "myra_setup", "myra_main",
    "agent", "jarvis_gui",
    "myra_prompt", "memory_interceptor",
]

# Data/resource files to bundle: (src_path, dest_in_exe)
def collect_data_files() -> list:
    """Returns list of (src, dest) tuples for --add-data."""
    pairs = []
    project_root = Path(".")

    # Include all Python source files at root level
    for pyf in project_root.glob("*.py"):
        pairs.append((str(pyf), "."))

    # myra_error_fix package
    errfix = project_root / "myra_error_fix"
    if errfix.exists():
        pairs.append((str(errfix), "myra_error_fix"))

    # memory package
    mem = project_root / "memory"
    if mem.exists():
        pairs.append((str(mem), "memory"))

    # Myra_Scripts package
    scripts = project_root / "Myra_Scripts"
    if scripts.exists():
        pairs.append((str(scripts), "Myra_Scripts"))

    # myra_app package
    myra_app = project_root / "myra_app"
    if myra_app.exists():
        pairs.append((str(myra_app), "myra_app"))

    # Assets / sounds / images
    for folder in ["assets", "sounds", "images", "resources"]:
        fp = project_root / folder
        if fp.exists():
            pairs.append((str(fp), folder))

    return pairs


# ══════════════════════════════════════════════════════════════════════════════
# 4. Build spec & run PyInstaller
# ══════════════════════════════════════════════════════════════════════════════

def build_exe(ico_path, total_steps):
    step(3, total_steps, "Building EXE with PyInstaller")

    data_files = collect_data_files()
    info(f"Bundling {len(data_files)} source packages")

    # Build --add-data arguments
    sep = ";" if sys.platform == "win32" else ":"
    add_data_args = []
    for src, dst in data_files:
        add_data_args += ["--add-data", f"{src}{sep}{dst}"]

    # Build hidden import args
    hidden_args = []
    for hi in HIDDEN_IMPORTS:
        hidden_args += ["--hidden-import", hi]

    # Collect all runtime hooks if any
    runtime_hooks = []
    hook_file = Path("_myra_rthook.py")
    if not hook_file.exists():
        _write_runtime_hook(hook_file)
    runtime_hooks = ["--runtime-hook", str(hook_file)]

    # Final PyInstaller command
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",               # Single EXE
        "--windowed",              # No console window (GUI mode)
        "--name", "MYRA",          # Output name
        "--clean",                 # Clean cache before build
        "--noconfirm",             # Don't ask questions
        "--log-level", "WARN",     # Suppress verbose output
    ]

    if ico_path and ico_path.exists():
        cmd += ["--icon", str(ico_path)]

    # Version info (Windows)
    vfile = Path("version_info.txt")
    _write_version_info(vfile)
    cmd += ["--version-file", str(vfile)]

    cmd += add_data_args
    cmd += hidden_args
    cmd += runtime_hooks

    # Entry point
    cmd.append("myra_main.py")

    info("Running PyInstaller (this takes 2-5 minutes)…")
    print(f"\n  {DIM('Command: ' + ' '.join(cmd[:6]) + ' …')}\n")

    start = time.time()
    result = subprocess.run(cmd, capture_output=False)
    elapsed = time.time() - start

    if result.returncode != 0:
        err("PyInstaller failed! See output above.")
        sys.exit(1)

    ok(f"Build completed in {elapsed:.0f}s")


def _write_runtime_hook(path: Path):
    """Runtime hook: fix sys.path and load config before anything else."""
    path.write_text('''\
# _myra_rthook.py — PyInstaller runtime hook for MYRA
import sys
import os
from pathlib import Path

# Ensure the EXE directory is in sys.path
if getattr(sys, "frozen", False):
    _base = Path(sys.executable).parent
    if str(_base) not in sys.path:
        sys.path.insert(0, str(_base))

# Load MYRA config from %APPDATA%/MYRA/config.env at startup
_cfg = Path(os.environ.get("APPDATA", Path.home())) / "MYRA" / "config.env"
if _cfg.exists():
    for _line in _cfg.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _k, _, _v = _line.partition("=")
            os.environ.setdefault(_k.strip(), _v.strip().strip("\'\""))
''', encoding="utf-8")


def _write_version_info(path: Path):
    """Write Windows version info file for the EXE."""
    path.write_text('''\
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=(2, 0, 0, 0),
    prodvers=(2, 0, 0, 0),
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable(
        u"040904B0",
        [
          StringStruct(u"CompanyName",      u"MYRA AI"),
          StringStruct(u"FileDescription",  u"MYRA 2.0 - AI Personal Assistant"),
          StringStruct(u"FileVersion",      u"2.0.0.0"),
          StringStruct(u"InternalName",     u"MYRA"),
          StringStruct(u"LegalCopyright",   u"2025 MYRA AI"),
          StringStruct(u"OriginalFilename", u"MYRA.exe"),
          StringStruct(u"ProductName",      u"MYRA 2.0"),
          StringStruct(u"ProductVersion",   u"2.0.0.0"),
        ]
      )
    ]),
    VarFileInfo([VarStruct(u"Translation", [0x0409, 1200])])
  ]
)
''', encoding="utf-8")


# ══════════════════════════════════════════════════════════════════════════════
# 5. Post-build cleanup & report
# ══════════════════════════════════════════════════════════════════════════════

def post_build(total_steps):
    step(4, total_steps, "Post-build cleanup")

    dist = Path("dist") / "MYRA.exe"
    if not dist.exists():
        err("dist/MYRA.exe not found — build may have failed.")
        sys.exit(1)

    size_mb = dist.stat().st_size / (1024 * 1024)
    ok(f"MYRA.exe — {size_mb:.1f} MB")

    # Clean up temp files
    for tmp in ["build", "__pycache__", "MYRA.spec",
                "_myra_rthook.py", "version_info.txt"]:
        p = Path(tmp)
        if p.exists():
            if p.is_dir():
                shutil.rmtree(p, ignore_errors=True)
            else:
                p.unlink(missing_ok=True)
    ok("Temporary files cleaned")

    # Final report
    print()
    print(BOLD(GREEN("  ╔══════════════════════════════════════════════╗")))
    print(BOLD(GREEN("  ║              BUILD SUCCESSFUL! 🎉             ║")))
    print(BOLD(GREEN("  ╚══════════════════════════════════════════════╝")))
    print()
    print(f"  {CYAN('EXE location:')}  {BOLD(str(dist.resolve()))}")
    print(f"  {CYAN('File size:   ')}  {size_mb:.1f} MB")
    print()
    print("  " + BOLD("How to distribute:"))
    print(f"  {DIM('1.')} Copy {BOLD('dist/MYRA.exe')} to any Windows PC")
    print(f"  {DIM('2.')} Double-click {BOLD('MYRA.exe')} — Setup UI opens")
    print(f"  {DIM('3.')} Enter Gemini API key + your name")
    print(f"  {DIM('4.')} Click Launch — MYRA starts! ✨")
    print()
    print("  " + DIM("Config is stored per-user in: %APPDATA%\\MYRA\\config.env"))
    print()


# ══════════════════════════════════════════════════════════════════════════════
# Main
# ══════════════════════════════════════════════════════════════════════════════

def main():
    banner()

    # Check we're in the right directory
    if not Path("myra_main.py").exists() or not Path("myra_setup.py").exists():
        err("Run this script from the MYRA project root directory!")
        err("Expected: myra_main.py and myra_setup.py in current folder.")
        sys.exit(1)

    TOTAL = 4
    check_and_install_deps(TOTAL)
    ico   = create_icon(TOTAL)
    build_exe(ico, TOTAL)
    post_build(TOTAL)


if __name__ == "__main__":
    main()