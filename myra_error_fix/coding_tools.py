import os
import subprocess
import logging
import asyncio
from typing import Annotated
from livekit import agents

logger = logging.getLogger(__name__)

SCRIPTS_DIR = os.path.join(os.getcwd(), "Myra_Scripts")
os.makedirs(SCRIPTS_DIR, exist_ok=True)

@agents.function_tool
async def create_and_run_python_script(
    script_name: Annotated[str, "Name of the script (e.g., 'weather_check')"],
    code_content: Annotated[str, "The complete Python code to execute"],
    run_now: Annotated[bool, "Whether to execute the script immediately"] = True
) -> str:
    """
    Creates a Python script with the given code and optionally runs it.
    The script is saved in the 'Myra_Scripts' folder.
    """
    try:
        if not script_name.endswith(".py"):
            script_name += ".py"
            
        file_path = os.path.join(SCRIPTS_DIR, script_name)
        
        # Write the code to file
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(code_content)
            
        result_msg = f"✅ Script saved to: {file_path}"
        
        if run_now:
            # Run the script in a subprocess
            try:
                # Using sys.executable to ensure we use the same python interpreter
                import sys
                process = await asyncio.create_subprocess_exec(
                    sys.executable, file_path,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE
                )
                stdout, stderr = await process.communicate()
                
                output = stdout.decode().strip()
                error = stderr.decode().strip()
                
                result_msg += "\n\n🚀 **Execution Result:**\n"
                if output:
                    result_msg += f"Output:\n```\n{output}\n```"
                if error:
                    result_msg += f"\nErrors:\n```\n{error}\n```"
            except Exception as e:
                result_msg += f"\n❌ Failed to run script: {e}"
                
        return result_msg
    except Exception as e:
        return f"❌ Error handling script: {str(e)}"

@agents.function_tool
async def schedule_script_execution(
    script_name: Annotated[str, "Name of the script to schedule (must exist in Myra_Scripts)"],
    time_24h: Annotated[str, "Time in HH:mm format (e.g., '09:00')"],
    frequency: Annotated[str, "Frequency: 'DAILY', 'WEEKLY', 'ONCE'"] = "DAILY"
) -> str:
    """
    Schedules a Python script to run at a specific time using Windows Task Scheduler.
    """
    try:
        if not script_name.endswith(".py"):
            script_name += ".py"
            
        file_path = os.path.join(SCRIPTS_DIR, script_name)
        
        if not os.path.exists(file_path):
            return f"❌ Script not found: {script_name}. Please create it first."
            
        task_name = f"Myra_{script_name.replace('.py', '')}"
        
        # Construct schtasks command
        # running pythonw.exe to avoid popping up a terminal window, or python.exe if output needed.
        # For simplicity, we use python.exe
        import sys
        python_exe = sys.executable
        
        # /F forces overwrite if task exists
        cmd = [
            "schtasks", "/Create", "/F",
            "/TN", task_name,
            "/TR", f'"{python_exe} \"{file_path}\""',
            "/SC", frequency,
            "/ST", time_24h
        ]
        
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        stdout, stderr = await process.communicate()
        
        if process.returncode == 0:
            return f"✅ Scheduled '{script_name}' to run {frequency} at {time_24h}."
        else:
            return f"❌ Scheduling failed: {stderr.decode().strip()}"
            
    except Exception as e:
        return f"❌ Error scheduling task: {str(e)}"
