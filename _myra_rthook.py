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
            os.environ.setdefault(_k.strip(), _v.strip().strip("'""))
