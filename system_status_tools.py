"""
system_status_tools.py — Battery, System Info, Brightness & Volume Control
FIXES vs original:
  - asyncio.get_running_loop() used correctly everywhere (was get_event_loop in some places)
  - _set_brightness fallback uses screen_brightness_control if wmi unavailable
  - pycaw / wmi import safety unchanged but logging cleaned up
  - All timeouts consistent at 3s
"""

import os
import platform
import asyncio
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from livekit.agents import function_tool

_executor = ThreadPoolExecutor(max_workers=4)

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

try:
    import wmi
    WMI_AVAILABLE = True
except ImportError:
    WMI_AVAILABLE = False

try:
    from ctypes import cast, POINTER
    from comtypes import CLSCTX_ALL
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
    PYCAW_AVAILABLE = True
except ImportError:
    PYCAW_AVAILABLE = False

# FIX: Optional brightness fallback using screen_brightness_control
try:
    import screen_brightness_control as sbc
    SBC_AVAILABLE = True
except ImportError:
    SBC_AVAILABLE = False


# ── Battery ────────────────────────────────────────────────────────────────

def _get_battery_sync() -> str:
    if not PSUTIL_AVAILABLE:
        return "⚠️ psutil not installed"
    try:
        battery = psutil.sensors_battery()
        if battery is None:
            return "⚠️ Battery info unavailable (desktop or VM?)"
        pct     = battery.percent
        charging = battery.power_plugged
        status  = "🔌 Charging" if charging else "🔋 On battery"
        emoji   = "✅" if pct > 80 else "🟢" if pct > 50 else "🟡" if pct > 20 else "🔴"
        return f"{emoji} Battery: {pct:.0f}% | {status}"
    except Exception as e:
        return f"❌ Battery error: {str(e)[:80]}"


@function_tool
async def get_battery_status() -> str:
    """Get current battery level and charging status."""
    try:
        loop   = asyncio.get_running_loop()
        result = await asyncio.wait_for(loop.run_in_executor(_executor, _get_battery_sync), timeout=3.0)
        return result
    except asyncio.TimeoutError:
        return "⏱️ Battery check timed out"
    except Exception as e:
        return f"❌ Battery error: {str(e)[:80]}"


# ── System Status ──────────────────────────────────────────────────────────

def _get_system_status_sync() -> str:
    if not PSUTIL_AVAILABLE:
        return "⚠️ psutil not installed"
    try:
        os_name  = platform.system()
        os_ver   = platform.release()
        cpu_pct  = psutil.cpu_percent(interval=0.1)
        mem      = psutil.virtual_memory()
        disk_path = "C:\\" if os_name == "Windows" else "/"
        try:
            disk = psutil.disk_usage(disk_path)
            disk_pct  = disk.percent
            disk_free = disk.free / (1024 ** 3)
        except Exception:
            disk_pct, disk_free = 0, 0

        cpu_e  = "✅" if cpu_pct < 50 else "🟡" if cpu_pct < 80 else "🔴"
        mem_e  = "✅" if mem.percent < 50 else "🟡" if mem.percent < 80 else "🔴"
        disk_e = "✅" if disk_pct < 80 else "🟡" if disk_pct < 90 else "🔴"

        return (
            f"📊 System Status | {os_name} {os_ver}\n"
            f"{cpu_e} CPU: {cpu_pct}%\n"
            f"{mem_e} RAM: {mem.percent}% ({mem.used/(1024**3):.1f}/{mem.total/(1024**3):.1f} GB)\n"
            f"{disk_e} Disk: {disk_pct}% ({disk_free:.1f} GB free)"
        )
    except Exception as e:
        return f"❌ System status error: {str(e)[:80]}"


@function_tool
async def get_system_status() -> str:
    """Get CPU, RAM, and disk usage."""
    try:
        loop   = asyncio.get_running_loop()
        result = await asyncio.wait_for(loop.run_in_executor(_executor, _get_system_status_sync), timeout=3.0)
        return result
    except asyncio.TimeoutError:
        return "⏱️ System check timed out"
    except Exception as e:
        return f"❌ System error: {str(e)[:80]}"


# ── Brightness ─────────────────────────────────────────────────────────────

def _get_brightness_sync() -> int:
    if WMI_AVAILABLE:
        try:
            c = wmi.WMI(namespace='wmi')
            return c.WmiMonitorBrightness()[0].CurrentBrightness
        except Exception:
            pass
    if SBC_AVAILABLE:
        try:
            val = sbc.get_brightness()
            return val[0] if isinstance(val, list) else val
        except Exception:
            pass
    return -1


def _set_brightness_sync(level: int) -> bool:
    level = max(0, min(100, level))
    if WMI_AVAILABLE:
        try:
            c = wmi.WMI(namespace='wmi')
            c.WmiMonitorBrightnessMethods()[0].WmiSetBrightness(level, 0)
            return True
        except Exception:
            pass
    if SBC_AVAILABLE:
        try:
            sbc.set_brightness(level)
            return True
        except Exception:
            pass
    return False


@function_tool
async def adjust_brightness(action: str = "get", level: int = 50) -> str:
    """
    Get or adjust screen brightness.
    action: get | set | increase | decrease
    level: 0–100 (used with 'set')
    """
    action = action.lower().strip()
    loop   = asyncio.get_running_loop()

    try:
        if action == "get":
            val = await asyncio.wait_for(loop.run_in_executor(_executor, _get_brightness_sync), timeout=3.0)
            return f"💡 Brightness: {val}%" if val >= 0 else "💡 Brightness unavailable (wmi/sbc not installed)"

        elif action == "set":
            level = max(0, min(100, level))
            ok = await asyncio.wait_for(loop.run_in_executor(_executor, partial(_set_brightness_sync, level)), timeout=3.0)
            return f"✅ Brightness set to {level}%" if ok else "❌ Failed to set brightness"

        elif action in ("increase", "decrease"):
            cur = await asyncio.wait_for(loop.run_in_executor(_executor, _get_brightness_sync), timeout=3.0)
            if cur < 0:
                return "❌ Cannot read current brightness"
            new_lvl = min(100, cur + 10) if action == "increase" else max(0, cur - 10)
            ok = await asyncio.wait_for(loop.run_in_executor(_executor, partial(_set_brightness_sync, new_lvl)), timeout=3.0)
            return f"✅ Brightness {action}d to {new_lvl}%" if ok else f"❌ Failed to {action} brightness"

        else:
            return "❌ Unknown action. Use: get | set | increase | decrease"

    except asyncio.TimeoutError:
        return "⏱️ Brightness control timed out"
    except Exception as e:
        return f"❌ Brightness error: {str(e)[:80]}"


# ── Volume ─────────────────────────────────────────────────────────────────

def _get_volume_sync() -> int:
    if PYCAW_AVAILABLE:
        try:
            dev = AudioUtilities.GetSpeakers()
            iface = dev.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            vol = cast(iface, POINTER(IAudioEndpointVolume))
            return int(vol.GetMasterVolumeLevelScalar() * 100)
        except Exception:
            pass
    return -1


def _set_volume_sync(level: int) -> bool:
    level = max(0, min(100, level))
    if PYCAW_AVAILABLE:
        try:
            dev = AudioUtilities.GetSpeakers()
            iface = dev.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            vol = cast(iface, POINTER(IAudioEndpointVolume))
            vol.SetMasterVolumeLevelScalar(level / 100.0, None)
            return True
        except Exception:
            pass
    # pyautogui fallback
    try:
        import pyautogui
        for _ in range(50): pyautogui.press('volumedown')
        for _ in range(level // 2): pyautogui.press('volumeup')
        return True
    except Exception:
        return False


def _change_volume_sync(delta: int) -> bool:
    if PYCAW_AVAILABLE:
        try:
            dev = AudioUtilities.GetSpeakers()
            iface = dev.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            vol = cast(iface, POINTER(IAudioEndpointVolume))
            cur = vol.GetMasterVolumeLevelScalar()
            vol.SetMasterVolumeLevelScalar(max(0.0, min(1.0, cur + delta / 100.0)), None)
            return True
        except Exception:
            pass
    try:
        import pyautogui
        key   = 'volumeup' if delta > 0 else 'volumedown'
        steps = abs(delta) // 2
        for _ in range(steps): pyautogui.press(key)
        return True
    except Exception:
        return False


def _mute_sync(mute: bool) -> bool:
    if PYCAW_AVAILABLE:
        try:
            dev = AudioUtilities.GetSpeakers()
            iface = dev.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            vol = cast(iface, POINTER(IAudioEndpointVolume))
            vol.SetMute(1 if mute else 0, None)
            return True
        except Exception:
            pass
    try:
        import pyautogui
        pyautogui.press('volumemute')
        return True
    except Exception:
        return False


@function_tool
async def control_system_volume(action: str = "get", level: int = 50) -> str:
    """
    Get or control system volume.
    action: get | set | mute | unmute | increase | decrease
    level: 0–100 (used with 'set')
    """
    action = action.lower().strip()
    loop   = asyncio.get_running_loop()

    try:
        if action == "get":
            vol = await asyncio.wait_for(loop.run_in_executor(_executor, _get_volume_sync), timeout=3.0)
            return f"🔊 Volume: {vol}%" if vol >= 0 else "🔊 Volume unavailable (pycaw not installed)"

        elif action == "set":
            ok = await asyncio.wait_for(loop.run_in_executor(_executor, partial(_set_volume_sync, level)), timeout=3.0)
            return f"✅ Volume set to {level}%" if ok else "❌ Failed to set volume"

        elif action == "increase":
            ok = await asyncio.wait_for(loop.run_in_executor(_executor, partial(_change_volume_sync, 10)), timeout=3.0)
            vol = await asyncio.wait_for(loop.run_in_executor(_executor, _get_volume_sync), timeout=3.0)
            return f"✅ Volume increased to {vol}%" if ok else "❌ Failed"

        elif action == "decrease":
            ok = await asyncio.wait_for(loop.run_in_executor(_executor, partial(_change_volume_sync, -10)), timeout=3.0)
            vol = await asyncio.wait_for(loop.run_in_executor(_executor, _get_volume_sync), timeout=3.0)
            return f"✅ Volume decreased to {vol}%" if ok else "❌ Failed"

        elif action == "mute":
            ok = await asyncio.wait_for(loop.run_in_executor(_executor, partial(_mute_sync, True)), timeout=3.0)
            return "✅ Muted" if ok else "❌ Failed to mute"

        elif action == "unmute":
            ok = await asyncio.wait_for(loop.run_in_executor(_executor, partial(_mute_sync, False)), timeout=3.0)
            return "✅ Unmuted" if ok else "❌ Failed to unmute"

        else:
            return "❌ Unknown action. Use: get | set | mute | unmute | increase | decrease"

    except asyncio.TimeoutError:
        return "⏱️ Volume control timed out"
    except Exception as e:
        return f"❌ Volume error: {str(e)[:80]}"