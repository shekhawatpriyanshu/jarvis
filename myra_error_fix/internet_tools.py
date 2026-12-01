import logging
import asyncio
import sys
import io
from livekit.agents import function_tool

# Safe import for speedtest to prevent 'fileno' error in windowed EXE
try:
    import speedtest
except Exception as e:
    logging.error(f"Could not import speedtest library: {e}")
    speedtest = None

logger = logging.getLogger(__name__)

def _run_speedtest_sync():
    """Synchronous helper to run speedtest"""
    if speedtest is None:
        return "❌ Speedtest library not available."

    try:
        logger.info("Starting internet speed test (Sync)... ")
        # secure=True is often more reliable
        st = speedtest.Speedtest(secure=True)
        
        # Get best server
        st.get_best_server()
        
        # Measure speeds
        download_speed = st.download() / 1_000_000  # Convert to Mbps
        upload_speed = st.upload() / 1_000_000      # Convert to Mbps
        ping = st.results.ping
        
        result = (f"🚀 Internet Speed Test Result:\n"
                  f"📥 Download: {download_speed:.2f} Mbps\n"
                  f"📤 Upload: {upload_speed:.2f} Mbps\n"
                  f"📶 Ping: {ping:.2f} ms")
        return result
    except Exception as e:
        logger.error(f"Speed test failed: {e}")
        return f"❌ Could not check internet speed. Error: {str(e)}"

@function_tool
async def check_internet_speed() -> str:
    """
    Checks the current internet connection download and upload speeds using speedtest-cli.
    This operation might take 10-20 seconds to complete.
    
    Returns:
        A formatted string with Download speed, Upload speed, and Ping.
    """
    try:
        # Run the blocking speedtest in a separate thread with a timeout
        # We set a 45s timeout to be safe, as speedtest can be slow
        return await asyncio.wait_for(asyncio.to_thread(_run_speedtest_sync), timeout=45.0)
    except asyncio.TimeoutError:
        return "❌ Internet speed test timed out (took longer than 45s)."
    except Exception as e:
        return f"❌ Error running speed test: {e}"
