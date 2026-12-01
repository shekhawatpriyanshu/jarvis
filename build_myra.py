#!/usr/bin/env python3
# build_myra.py - MYRA 2.0 EXE Builder (Fixed)
# Run from project root: python build_myra.py
#
# FIXES vs previous:
#   1. PyQt5 conflict - excluded via spec file (more reliable than --exclude-module)
#   2. torch excluded - reduces size by ~1 GB, not needed in agent
#   3. --console used during debug (switch to --windowed for release)
#   4. Proper MYRA.spec generated with all excludes
#   5. Runtime hook loads config before any import

import os, sys, subprocess, shutil, struct, time
from pathlib import Path

def _c(code,t): return f"\033[{code}m{t}\033[0m"
G=lambda t:_c("92",t); R=lambda t:_c("91",t); C=lambda t:_c("96",t)
B=lambda t:_c("1",t);  D=lambda t:_c("2",t);  Y=lambda t:_c("93",t)

def banner():
    print(B(C("""
  +-------------------------------------------+
  |       MYRA 2.0  --  EXE Builder           |
  +-------------------------------------------+""")))
    print()

def step(n,t,msg): print(f"\n  {C(f'[{n}/{t}]')} {B(msg)}")
def ok(m):   print(f"       {G('[OK]')} {m}")
def warn(m): print(f"       {Y('[WARN]')} {m}")
def err(m):  print(f"       {R('[ERROR]')} {m}")
def info(m): print(f"       {D('-->')} {m}")

TOTAL = 4

# ==============================================================================
# Step 1 - Deps
# ==============================================================================
def check_deps():
    step(1,TOTAL,"Checking dependencies")
    for pkg in ["pyinstaller","PySide6"]:
        try:
            __import__(pkg.replace("-","_"))
            ok(f"{pkg} found")
        except ImportError:
            warn(f"{pkg} installing...")
            r = subprocess.run([sys.executable,"-m","pip","install",pkg,"-q"])
            if r.returncode==0: ok(f"{pkg} installed")
            else: err(f"pip install {pkg} failed"); sys.exit(1)

# ==============================================================================
# Step 2 - Icon
# ==============================================================================
def create_icon() -> Path:
    step(2,TOTAL,"Creating icon")
    ico = Path("MYRA.ico")
    if ico.exists(): ok("MYRA.ico exists"); return ico
    try:
        from PIL import Image, ImageDraw, ImageFont
        import math
        imgs=[]
        for sz in [16,32,48,64,128,256]:
            img=Image.new("RGBA",(sz,sz),(0,0,0,0))
            d=ImageDraw.Draw(img)
            d.ellipse([0,0,sz-1,sz-1],fill=(8,18,50,255))
            cx=cy=sz//2; r=int(sz*.40)
            pts=[(cx+r*math.cos(math.radians(60*i-30)),cy+r*math.sin(math.radians(60*i-30))) for i in range(6)]
            d.polygon(pts,outline=(50,160,255,220),fill=(12,45,130,210))
            try: fnt=ImageFont.truetype("arial.ttf",max(8,sz//3))
            except: fnt=ImageFont.load_default()
            bb=d.textbbox((0,0),"M",font=fnt)
            d.text((cx-(bb[2]-bb[0])//2,cy-(bb[3]-bb[1])//2),"M",fill=(180,225,255,255),font=fnt)
            imgs.append(img)
        imgs[0].save(str(ico),format="ICO",sizes=[(i.width,i.height) for i in imgs],append_images=imgs[1:])
        ok("MYRA.ico created"); return ico
    except ImportError:
        pass

    # Minimal fallback
    def _bmp(w,h,r,g,b):
        return struct.pack("<IiiHHIIiiII",40,w,h*2,1,32,0,w*h*4,0,0,0,0)+bytes([b,g,r,255])*(w*h)+bytes(w*h//8)
    data=_bmp(16,16,10,50,180)
    with open(ico,"wb") as f:
        f.write(struct.pack("<HHH",0,1,1)); f.write(struct.pack("<BBBBHHII",16,16,0,0,1,32,len(data),22)); f.write(data)
    ok("MYRA.ico created (minimal)"); return ico

# ==============================================================================
# Step 3 - Build via SPEC file (most reliable method)
# ==============================================================================

HIDDEN = [
    "livekit","livekit.agents","livekit.plugins.google",
    "livekit.plugins.noise_cancellation","livekit.plugins.silero",
    "google.generativeai","google.genai","google.auth","google.api_core",
    "PySide6.QtCore","PySide6.QtGui","PySide6.QtWidgets",
    "PySide6.QtMultimedia","PySide6.QtNetwork",
    "pyaudio","pyttsx3","edge_tts",
    "cv2","mss","PIL","PIL.Image","PIL.ImageDraw",
    "psutil","requests","dotenv",
    "fuzzywuzzy","rapidfuzz",
    "win32com","win32com.client","pythoncom","win32gui",
    "pycaw","pycaw.pycaw","comtypes","wmi",
    "pynput","pynput.keyboard","pynput.mouse",
    "speedtest","phonenumbers","duckduckgo_search",
    "qrcode","pyperclip","pygetwindow",
    "pypdf","pdf2image","pytesseract",
    "wikipedia","yt_dlp","websockets",
    "distro","typing_inspection","openpyxl",
    "myra_setup","myra_main","agent","jarvis_gui",
    "myra_prompt","memory_interceptor",
]

# Packages to fully EXCLUDE (fixes conflicts + reduces size)
EXCLUDES = [
    # Qt conflicts
    "PyQt5","PyQt5.QtCore","PyQt5.QtGui","PyQt5.QtWidgets",
    "PyQt5.QtNetwork","PyQt5.QtMultimedia","PyQt5.QtSvg","PyQt5.sip",
    "PyQt6","PyQt6.QtCore","PyQt6.QtGui","PyQt6.QtWidgets","PySide2",
    # Torch — huge, not needed for runtime (only used at install time)
    "torch","torchvision","torchaudio",
    "torch.utils.tensorboard","torch.distributed",
    # ML not needed
    "tensorflow","keras","sklearn","scipy","matplotlib",
    "IPython","notebook","jupyter","numba",
    # tkinter
    "tkinter","_tkinter","turtle",
]

def collect_data():
    pairs=[]
    root=Path(".")
    for f in root.glob("*.py"):
        pairs.append((str(f),"."))
    for folder in ["myra_error_fix","memory","Myra_Scripts","myra_app","assets","sounds","images","resources"]:
        fp=root/folder
        if fp.exists(): pairs.append((str(fp),folder))
    return pairs

def write_runtime_hook() -> Path:
    p = Path("_rthook.py")
    p.write_text('''\
import sys, os
from pathlib import Path
if getattr(sys,"frozen",False):
    base=Path(sys.executable).parent
    mei=getattr(sys,"_MEIPASS",None)
    for d in filter(None,[str(base),str(mei) if mei else None]):
        if d not in sys.path: sys.path.insert(0,d)
cfg=Path(os.environ.get("APPDATA",str(Path.home())))/"MYRA"/"config.env"
if cfg.exists():
    for line in cfg.read_text(encoding="utf-8").splitlines():
        line=line.strip()
        if line and not line.startswith("#") and "=" in line:
            k,_,v=line.partition("=")
            os.environ[k.strip()]=v.strip().strip("\'\\\"")
''', encoding="utf-8")
    return p

def write_spec(ico: Path, data_files: list, hook: Path) -> Path:
    """Write a proper MYRA.spec that handles excludes via Analysis."""
    sep     = ";" if sys.platform=="win32" else ":"
    ico_str = ico.resolve().as_posix() if ico and ico.exists() else ""

    hidden_str  = ",\n    ".join(f"'{h}'" for h in HIDDEN)
    exclude_str = ",\n    ".join(f"'{e}'" for e in EXCLUDES)

    data_lines = []
    for src, dst in data_files:
        src_abs = Path(src).resolve().as_posix()
        data_lines.append(f"    ('{src_abs}', '{dst}'),")
    data_str = "\n".join(data_lines)

    spec_content = f"""# -*- mode: python ; coding: utf-8 -*-
# MYRA 2.0 — Auto-generated spec file

block_cipher = None

a = Analysis(
    ['myra_main.py'],
    pathex=['.'],
    binaries=[],
    datas=[
{data_str}
    ],
    hiddenimports=[
    {hidden_str}
    ],
    hookspath=[],
    hooksconfig={{}},
    runtime_hooks=['{hook.resolve().as_posix()}'],
    excludes=[
    {exclude_str}
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='MYRA',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,            # No black console window
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon={repr(ico_str) if ico_str else 'None'},
    version='_ver.txt',
)
"""
    spec_path = Path("MYRA.spec")
    spec_path.write_text(spec_content, encoding="utf-8")
    return spec_path

def write_version():
    p = Path("_ver.txt")
    p.write_text('''\
VSVersionInfo(
  ffi=FixedFileInfo(filevers=(2,0,0,0),prodvers=(2,0,0,0),
    mask=0x3f,flags=0x0,OS=0x40004,fileType=0x1,subtype=0x0,date=(0,0)),
  kids=[
    StringFileInfo([StringTable(u"040904B0",[
      StringStruct(u"CompanyName",     u"MYRA AI"),
      StringStruct(u"FileDescription", u"MYRA 2.0 - AI Personal Assistant"),
      StringStruct(u"FileVersion",     u"2.0.0.0"),
      StringStruct(u"ProductName",     u"MYRA 2.0"),
      StringStruct(u"OriginalFilename",u"MYRA.exe"),
    ])]),
    VarFileInfo([VarStruct(u"Translation",[0x0409,1200])])
  ]
)
''', encoding="utf-8")
    return p

def build_exe(ico: Path):
    step(3,TOTAL,"Building MYRA.exe")

    data_files = collect_data()
    info(f"Bundling {len(data_files)} source packages")

    hook = write_runtime_hook()
    ver  = write_version()
    spec = write_spec(ico, data_files, hook)

    info("PyInstaller running via spec file...")
    info("(torch + PyQt5 excluded -> faster build, smaller EXE)")
    print()

    t0 = time.time()
    result = subprocess.run([sys.executable, "-m", "PyInstaller", "--clean", "--noconfirm", str(spec)])
    elapsed = time.time()-t0

    for f in [hook,ver]:
        f.unlink(missing_ok=True)

    if result.returncode!=0:
        print()
        err("Build failed! Common fixes:")
        print(f"""
  {Y('1. PyQt5 still installed?')}
     pip uninstall PyQt5 PyQt5-Qt5 PyQt5-sip -y

  {Y('2. Missing module at runtime?')}
     Check %APPDATA%\\MYRA\\crash.log  after running MYRA.exe

  {Y('3. Re-run build:')}
     python build_myra.py
""")
        sys.exit(1)

    ok(f"Build done in {elapsed:.0f}s")

# ==============================================================================
# Step 4 — Report
# ==============================================================================
def report():
    step(4,TOTAL,"Finalizing")
    exe = Path("dist")/"MYRA.exe"
    if not exe.exists(): err("dist/MYRA.exe not found!"); sys.exit(1)

    size_mb = exe.stat().st_size/(1024**2)
    ok(f"MYRA.exe  --  {size_mb:.1f} MB")

    for d in ["build","__pycache__","MYRA.spec"]:
        p=Path(d)
        if p.is_dir(): shutil.rmtree(p,ignore_errors=True)
        elif p.exists(): p.unlink(missing_ok=True)
    ok("Temp files cleaned")

    appdata = Path(os.environ.get("APPDATA","."))/"MYRA"
    print(B(G(f"""
  +-------------------------------------------+
  |          BUILD SUCCESSFUL!                |
  +-------------------------------------------+""")))
    print(f"""
  {C('EXE:')}   {B(str(exe.resolve()))}
  {C('Size:')}  {size_mb:.1f} MB

  {B('Distribute:')}
  1. dist/MYRA.exe  kisi bhi Windows 10/11 PC pe copy karo
  2. Double-click   -> Setup UI khulega (naam + API key)
  3. Launch click   -> MYRA shuru!

  {B('Debug log:')}  {appdata}\\myra.log
  {B('Crash log:')}  {appdata}\\crash.log
  {B('Config:')}     {appdata}\\config.env
""")

# ══════════════════════════════════════════════════════════════════════════════
# Main
# ══════════════════════════════════════════════════════════════════════════════
def main():
    banner()
    missing=[f for f in ["myra_main.py","myra_setup.py","agent.py"] if not Path(f).exists()]
    if missing:
        err(f"Missing: {missing}")
        err("Project root mein build_myra.py run karo (jahaan agent.py hai)!")
        sys.exit(1)

    check_deps()
    ico = create_icon()
    build_exe(ico)
    report()

if __name__=="__main__":
    main()