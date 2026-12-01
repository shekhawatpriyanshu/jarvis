import logging
import asyncio
from typing import Optional
import psutil
from livekit.agents import function_tool

logger = logging.getLogger(__name__)


def _list_processes_sync(filter_name: Optional[str] = None) -> str:
    try:
        processes = []
        for proc in psutil.process_iter(['pid', 'name', 'username']):
            try:
                if filter_name:
                    if filter_name.lower() in (proc.info['name'] or '').lower():
                        processes.append(proc.info)
                else:
                    processes.append(proc.info)
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                pass

        if not processes:
            msg = f"No processes found matching '{filter_name}'" if filter_name else "No processes found."
            return msg

        count = len(processes)
        processes = processes[:20]
        result = [f"Found {count} processes" + (f" matching '{filter_name}'" if filter_name else "") + ":"]
        result.append(f"{'PID':<10} {'Name':<30} {'User'}")
        result.append("-" * 50)
        for p in processes:
            name = p['name'] or "Unknown"
            user = p['username'] or "System"
            result.append(f"{p['pid']:<10} {name[:29]:<30} {user}")
        if count > 20:
            result.append(f"... and {count - 20} more.")
        return "\n".join(result)
    except Exception as e:
        return f"❌ Error listing processes: {str(e)}"


def _kill_process_sync(process_name: str) -> str:
    try:
        killed_count = 0
        errors = 0
        for proc in psutil.process_iter(['pid', 'name']):
            try:
                pname = (proc.info['name'] or '').lower()
                target = process_name.lower()
                if pname == target or pname == target + ".exe":
                    proc.terminate()
                    killed_count += 1
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                errors += 1
        if killed_count > 0:
            return f"✅ Terminated {killed_count} instance(s) of '{process_name}'."
        elif errors > 0:
            return f"⚠️ Found '{process_name}' but could not terminate (Access Denied?)."
        else:
            return f"❌ Process '{process_name}' not found."
    except Exception as e:
        return f"❌ Error terminating process: {str(e)}"


@function_tool
async def list_running_processes(filter_name: str = "") -> str:
    """
    Lists running processes on the system.
    Args:
        filter_name: Optional name to filter processes (e.g. 'chrome'). Leave empty for all.
    """
    # Convert empty string to None for internal logic
    return await asyncio.to_thread(_list_processes_sync, filter_name if filter_name else None)


@function_tool
async def terminate_process(process_name: str) -> str:
    """
    Terminates (kills) a running process by name.
    Args:
        process_name: The name of the process (e.g. 'notepad.exe' or 'notepad').
    """
    return await asyncio.to_thread(_kill_process_sync, process_name)
