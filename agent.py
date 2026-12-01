

from dotenv import load_dotenv
import os, sys, asyncio, logging, json

# ── Load env first ────────────────────────────────────────────────────────────
def ensure_env_loaded():
    if os.getenv("LIVEKIT_URL"):
        return
    if getattr(sys, 'frozen', False):
        for d in [os.path.dirname(sys.executable),
                  os.path.dirname(os.path.dirname(sys.executable))]:
            p = os.path.join(d, ".env")
            if os.path.exists(p):
                load_dotenv(p)
                return
    load_dotenv()

ensure_env_loaded()

# ── Logging: WARNING only — reduces I/O latency ───────────────────────────────
logging.basicConfig(level=logging.WARNING)
for noisy in ["comtypes","websockets","google.generativeai",
              "google_genai","httpcore","httpx","urllib3","asyncio"]:
    logging.getLogger(noisy).setLevel(logging.ERROR)
logger = logging.getLogger(__name__)

# ── LiveKit ───────────────────────────────────────────────────────────────────
from livekit import agents
from livekit.agents import AgentSession, Agent, RoomInputOptions
from livekit.plugins import google, noise_cancellation

# ── Prompt ────────────────────────────────────────────────────────────────────
from myra_prompt import get_myra_instructions, get_myra_reply_prompts, behavior_prompts

# ── Root-level tools ──────────────────────────────────────────────────────────
from Jarvis_screenshot      import screenshot_tool
from Jarvis_google_search   import google_search, get_current_datetime
from jarvis_get_whether     import get_weather
from Jarvis_file_opner      import Play_file
from keyboard_mouse_CTRL    import (
    move_cursor_tool, mouse_click_tool, scroll_cursor_tool, type_text_tool,
    press_key_tool, press_hotkey_tool, control_volume_tool, swipe_gesture_tool,
)
from system_status_tools    import (
    get_battery_status, get_system_status, adjust_brightness, control_system_volume
)
from memory.jarvis_memory   import (
    load_memory, save_memory, get_recent_conversations, add_memory_entry
)
from memory_interceptor     import MEMORY_KEYWORDS
from Jarvis_window_CTRL     import (
    open_app, close_app, folder_file, make_whatsapp_call,
    send_whatsapp_message, shutdown_pc, calibrate_whatsapp_call,
)
from screen_read_v2         import (
    start_screen_reader, stop_screen_reader, get_screen_text,
    get_selected_text, get_visual_context, get_visual_monitor,
    read_screen_content_visually,
)
from application_contol     import JarvisAutomation

# ── myra_error_fix tools ──────────────────────────────────────────────────────
from myra_error_fix.advanced_features       import (
    find_file, open_camera, download_youtube_video,
    search_wikipedia, get_news_headlines, take_screenshot,
)
from myra_error_fix.automation_tools        import play_on_youtube, search_on_google, system_control
from myra_error_fix.clipboard_tools         import get_clipboard_content, copy_to_clipboard
from myra_error_fix.coding_tools            import create_and_run_python_script, schedule_script_execution
from myra_error_fix.desktop_features        import (
    switch_window, minimize_window, close_window, show_desktop,
    sleep_system, get_system_uptime_seconds, get_network_info,
)
from myra_error_fix.digital_tools           import generate_secure_password, create_qr_code
from myra_error_fix.drowing                 import make_drawing
from myra_error_fix.excel_automation        import (
    get_excel_context, excel_write_data, excel_control, excel_add_multiple_columns
)
from myra_error_fix.extra_desktop_features  import (
    toggle_desktop_icons, toggle_taskbar, empty_recycle_bin, set_system_theme,
    control_media, zoom_screen, open_system_folder, snap_active_window,
    execute_windows_shortcut, manage_virtual_desktop, edit_text_selection,
)
from myra_error_fix.file_organizer          import organize_files
from myra_error_fix.internet_tools          import check_internet_speed
from myra_error_fix.network_tools           import get_public_ip_info, track_phone_number
from myra_error_fix.note_tools              import create_quick_note, read_latest_note
from myra_error_fix.notification_tools      import send_desktop_notification
from myra_error_fix.pc_automation           import get_wifi_passwords, abort_shutdown, record_voice, record_screen
from myra_error_fix.pdf_tools               import (
    convert_folder_images_to_pdf, read_pdf_text, merge_pdfs_in_folder,
    read_active_pdf, scan_active_folder,
)
from myra_error_fix.process_tools           import list_running_processes, terminate_process
from myra_error_fix.ppt_automation          import create_ppt_presentation, add_ppt_slide, control_ppt_slideshow
from myra_error_fix.system_cleaner          import clean_system_junk
from myra_error_fix.timer_tools             import set_timer, list_active_timers
from myra_error_fix.wallpaper               import change_wallpaper
from myra_error_fix.window_manager          import (
    get_all_open_windows, activate_window_by_title, minimize_window_by_title,
    maximize_window_by_title, close_window_by_title, center_window_on_screen,
)

# ── Optional tools (safe import) ─────────────────────────────────────────────
_optional_tools = []

def _try_import(fn):
    """Run fn(); if it fails log warning and return empty list."""
    try:
        return fn()
    except Exception as e:
        logger.warning(f"Optional import skipped: {e}")
        return []

_optional_tools += _try_import(lambda: __import__(
    'myra_error_fix.security_mode', fromlist=['start_security_mode','stop_security_mode']
).__dict__[k] for k in ['start_security_mode','stop_security_mode'])

# Simpler pattern for the rest
try:
    from myra_error_fix.security_mode  import start_security_mode, stop_security_mode
    _optional_tools += [start_security_mode, stop_security_mode]
except ImportError: pass

try:
    from myra_error_fix.voice_tools    import apply_voice_effect
    _optional_tools += [apply_voice_effect]
except ImportError: pass

try:
    from image_converter_tools         import image_to_pdf_converter, extract_text_from_image, batch_image_to_pdf
    _optional_tools += [image_to_pdf_converter, extract_text_from_image, batch_image_to_pdf]
except ImportError: pass

try:
    from whatsapp_features             import read_last_whatsapp_message, send_reply_in_current_chat, wait_for_new_message
    _optional_tools += [read_last_whatsapp_message, send_reply_in_current_chat, wait_for_new_message]
except ImportError: pass

try:
    from Myra_Scripts.mode_prompt      import change_myra_mode
    _optional_tools += [change_myra_mode]
except ImportError: pass

try:
    from myra_error_fix.myra_song_finder import identify_song
    _optional_tools += [identify_song]
except ImportError:
    try:
        from myra_song_finder          import identify_song
        _optional_tools += [identify_song]
    except ImportError: pass

try:
    from myra_app.src.voice_identity   import VoiceIdentity
    _HAS_VOICE_ID = True
except ImportError:
    _HAS_VOICE_ID = False

# ── Application controller ────────────────────────────────────────────────────
_jarvis_automation = JarvisAutomation()

@agents.function_tool
async def control_application(command: str) -> str:
    """Control YouTube, Spotify, Instagram, Facebook, Telegram, Discord, etc."""
    try:
        asyncio.create_task(asyncio.to_thread(_jarvis_automation.process_command, command))
        return f"✅ Executing: {command}"
    except Exception as e:
        return f"❌ Error: {str(e)}"


# ── GUI speaking state ─────────────────────────────────────────────────────────
def _notify_gui_speaking(speaking: bool):
    try:
        state_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "speaking_state.txt")
        tmp = state_file + ".tmp"
        with open(tmp, "w") as f:
            f.write("SPEAKING" if speaking else "IDLE")
            f.flush(); os.fsync(f.fileno())
        os.replace(tmp, state_file)
    except Exception:
        pass


# ══════════════════════════════════════════════════════════════════════════════
# Gemini WebSocket Bridge (persistent low-latency path)
# ══════════════════════════════════════════════════════════════════════════════

_GEMINI_API_KEY = os.getenv("GOOGLE_API_KEY", "")
_GEMINI_WS_URL  = (
    "wss://generativelanguage.googleapis.com/ws/"
    "google.ai.generativelanguage.v1beta."
    "GenerativeService.BidiGenerateContent"
)
_GEMINI_MODEL = "models/gemini-2.5-flash-native-audio-preview-12-2025"


class GeminiWebSocketBridge:
    def __init__(self, system_prompt: str):
        self._prompt    = system_prompt
        self._ws        = None
        self._connected = asyncio.Event()
        self._lock      = asyncio.Lock()
        self._closed    = False
        self._listener  = None

    def _setup(self) -> dict:
        return {
            "setup": {
                "model": _GEMINI_MODEL,
                "generation_config": {
                    "temperature": 0.7,
                    "response_modalities": ["AUDIO"],
                    "speech_config": {
                        "voice_config": {
                            "prebuilt_voice_config": {"voice_name": "Aoede"}
                        }
                    }
                },
                "system_instruction": {"parts": [{"text": self._prompt}]}
            }
        }

    async def connect(self):
        if not _GEMINI_API_KEY:
            return
        try:
            import websockets as _ws
        except ImportError:
            logger.warning("websockets not installed — WS bridge disabled.")
            return
        for attempt in range(5):
            try:
                url = f"{_GEMINI_WS_URL}?key={_GEMINI_API_KEY}"
                self._ws = await _ws.connect(
                    url, ping_interval=20, ping_timeout=10,
                    close_timeout=5, max_size=10*1024*1024,
                )
                await self._ws.send(json.dumps(self._setup()))
                resp = await asyncio.wait_for(self._ws.recv(), timeout=10)
                if "setupComplete" in json.loads(resp):
                    self._connected.set()
                    self._listener = asyncio.create_task(self._listen(_ws))
                    print("✅ Gemini WS bridge ready.")
                    return
            except Exception as e:
                await asyncio.sleep(2 ** attempt)

    async def _listen(self, _ws):
        try:
            async for raw in self._ws:
                if self._closed: break
        except Exception:
            self._connected.clear()
            if not self._closed:
                await asyncio.sleep(2)
                await self.connect()

    async def send_text(self, text: str):
        if not self._connected.is_set(): return
        async with self._lock:
            await self._ws.send(json.dumps({
                "client_content": {
                    "turns": [{"role":"user","parts":[{"text":text}]}],
                    "turn_complete": True
                }
            }))

    async def close(self):
        self._closed = True
        if self._listener: self._listener.cancel()
        if self._ws:
            try: await self._ws.close()
            except Exception: pass


# ══════════════════════════════════════════════════════════════════════════════
# System Prompt
# ══════════════════════════════════════════════════════════════════════════════

def _build_instructions(user_name: str) -> str:
    persona = get_myra_instructions()
    style   = get_myra_reply_prompts("2.O")
    return f"""{persona}
{style}
---
{behavior_prompts}
---
User: {user_name} — Address as "shekhawat sir" or "Boss".

╔══════════════════════════════════════════╗
║  ⚡ SPEED RULES — HIGHEST PRIORITY       ║
╠══════════════════════════════════════════╣
║ • User ke bolte hi TURANT reply do.      ║
║ • Koi "Sure!", "Of course!", "Bilkul!"   ║
║   mat bolo — direct action/answer pehle. ║
║ • Reply: MAX 1-2 sentences, tab tak jab  ║
║   user ne detail na maanga ho.           ║
║ • Tool call: IMMEDIATELY on clear cmnd.  ║
║ • Tool result ke baad: 1 line confirm.   ║
║ • Greeting: SIRF 1 punchy line. Fast.    ║
╚══════════════════════════════════════════╝

TOOL TRIGGER RULES (mandatory):
- screenshot / स्क्रीनशॉट  → screenshot_tool()
- weather / मौसम            → get_weather()
- volume up/down/mute       → control_system_volume()
- yaad hai / history        → get_recent_conversations()
- file kholo / play         → Play_file()
- google / search           → google_search()
- brightness                → adjust_brightness()
- battery                   → get_battery_status()
- system status             → get_system_status()
- note likho                → create_quick_note()
- timer                     → set_timer()
- password                  → generate_secure_password()
- qr code                   → create_qr_code()
- wifi password             → get_wifi_passwords()
- speed test                → check_internet_speed()

PPT: Always include slides_content JSON for create_ppt_presentation.
"""


# ══════════════════════════════════════════════════════════════════════════════
# Agent
# ══════════════════════════════════════════════════════════════════════════════

def _all_tools() -> list:
    core = [
        google_search, get_current_datetime, get_weather,
        open_app, close_app, shutdown_pc, folder_file,
        calibrate_whatsapp_call, make_whatsapp_call, send_whatsapp_message,
        control_application, Play_file, find_file, organize_files,
        load_memory, save_memory, get_recent_conversations, add_memory_entry,
        screenshot_tool, take_screenshot,
        move_cursor_tool, mouse_click_tool, scroll_cursor_tool, type_text_tool,
        press_key_tool, press_hotkey_tool, control_volume_tool, swipe_gesture_tool,
        get_battery_status, get_system_status, adjust_brightness, control_system_volume,
        start_screen_reader, stop_screen_reader, get_screen_text,
        get_selected_text, get_visual_context, read_screen_content_visually,
        switch_window, minimize_window, close_window, show_desktop,
        sleep_system, get_system_uptime_seconds, get_network_info,
        toggle_desktop_icons, toggle_taskbar, empty_recycle_bin,
        set_system_theme, control_media, zoom_screen, open_system_folder,
        snap_active_window, execute_windows_shortcut,
        manage_virtual_desktop, edit_text_selection,
        get_all_open_windows, activate_window_by_title, minimize_window_by_title,
        maximize_window_by_title, close_window_by_title, center_window_on_screen,
        get_public_ip_info, track_phone_number,
        get_clipboard_content, copy_to_clipboard,
        list_running_processes, terminate_process,
        create_quick_note, read_latest_note, send_desktop_notification,
        set_timer, list_active_timers,
        generate_secure_password, create_qr_code,
        play_on_youtube, search_on_google, system_control,
        get_wifi_passwords, abort_shutdown, record_voice, record_screen,
        convert_folder_images_to_pdf, read_pdf_text, merge_pdfs_in_folder,
        read_active_pdf, scan_active_folder,
        get_excel_context, excel_write_data, excel_control, excel_add_multiple_columns,
        create_ppt_presentation, add_ppt_slide, control_ppt_slideshow,
        make_drawing, change_wallpaper, open_camera,
        download_youtube_video, search_wikipedia, get_news_headlines,
        clean_system_junk, check_internet_speed,
        create_and_run_python_script, schedule_script_execution,
    ]
    return core + _optional_tools


class Assistant(Agent):
    def __init__(self, user_name: str = "sir"):
        super().__init__(
            instructions=_build_instructions(user_name),
            tools=_all_tools(),
        )


# ══════════════════════════════════════════════════════════════════════════════
# Entrypoint
# ══════════════════════════════════════════════════════════════════════════════

async def entrypoint(ctx: agents.JobContext):
    print("🚀 [MYRA] Starting…")
    user_name = os.environ.get("USER_NAME", "").strip() or "sir"

    await ctx.connect()
    print("✅ LiveKit room connected")

    # WS bridge (background — non-blocking)
    ws_bridge = GeminiWebSocketBridge(_build_instructions(user_name))
    if _GEMINI_API_KEY:
        asyncio.create_task(ws_bridge.connect())

    pusher_task = None

    while True:
        try:
            if pusher_task and not pusher_task.done():
                pusher_task.cancel()

            monitor = get_visual_monitor()
            monitor.start()

            authorized = asyncio.Event()
            authorized.set()

            # ── ULTRA-FAST SESSION ─────────────────────────────────────────
            session = AgentSession(
                llm=google.beta.realtime.RealtimeModel(
                    model="gemini-2.5-flash-native-audio-preview-09-2025",
                    voice="Charon",
                ),
                min_endpointing_delay=0.005,
                max_endpointing_delay=0.2,        # ↓ from 0.3
                min_interruption_duration=0.005,
                allow_interruptions=True,
            )
            # ────────────────────────────────────────────────────────────────

            _reply_lock = asyncio.Lock()

            async def safe_reply(instructions: str):
                if not authorized.is_set(): return
                async with _reply_lock:
                    try:
                        _notify_gui_speaking(True)
                        await session.generate_reply(instructions=instructions)
                    except Exception as e:
                        print(f"⚠️ Reply error: {e}")
                    finally:
                        _notify_gui_speaking(False)

            @session.on("agent_speech_started")
            def _ss1(*a, **k): _notify_gui_speaking(True)
            @session.on("agent_speech_stopped")
            def _ss2(*a, **k): _notify_gui_speaking(False)
            @session.on("agent_started_speaking")
            def _ss3(*a, **k): _notify_gui_speaking(True)
            @session.on("agent_stopped_speaking")
            def _ss4(*a, **k): _notify_gui_speaking(False)

            async def visual_pusher():
                last = ""; last_spk = False
                while ctx.room.connection_state == "connected":
                    try:
                        d = monitor.get_context()
                        if d and d != last: last = d
                        try:
                            spk = getattr(session,'speaking',False) or \
                                  str(getattr(session,'agent_state','')).lower() \
                                  in ('speaking','generating')
                            if spk != last_spk:
                                last_spk = spk; _notify_gui_speaking(spk)
                        except Exception: pass
                    except asyncio.CancelledError: break
                    except Exception: pass
                    await asyncio.sleep(5)

            async def on_started():
                await asyncio.sleep(0.2)   # ↓ from 0.3 — faster first word
                authorized.set()
                nonlocal pusher_task
                pusher_task = asyncio.create_task(visual_pusher())
                await safe_reply(
                    f"Greet {user_name} in exactly ONE short confident sentence. "
                    f"No intro, no fluff — just ready."
                )

            asyncio.create_task(on_started())

            await session.start(
                room=ctx.room,
                agent=Assistant(user_name),
                room_input_options=RoomInputOptions(
                    noise_cancellation=noise_cancellation.BVC(),
                    video_enabled=False,
                ),
            )

            if ctx.room.connection_state != "connected":
                break

        except Exception as e:
            err = str(e).lower()
            if any(x in err for x in ["1006","1011","keepalive","timeout",
                                       "connectionclosed","winerror 64"]):
                print(f"⚠️ Reconnect in 3s… ({e})")
                await asyncio.sleep(3)
                continue
            raise

    await ws_bridge.close()
    print("✅ Done.")


# ══════════════════════════════════════════════════════════════════════════════
# Runner
# ══════════════════════════════════════════════════════════════════════════════

def run():
    import multiprocessing, time as _t
    multiprocessing.freeze_support()
    if getattr(sys,'frozen',False) and len(sys.argv)==1: sys.argv.append("console")
    if not os.getenv("LIVEKIT_URL"):
        print("ERROR: LIVEKIT_URL missing in .env"); sys.exit(1)
    try:
        agents.cli.run_app(agents.WorkerOptions(entrypoint_fnc=entrypoint))
    except Exception as e:
        print(f"CRITICAL: {e}")
        import traceback; traceback.print_exc()
        if not getattr(sys,'frozen',False): input("Press Enter…")
        else: _t.sleep(5)


if __name__ == "__main__":
    if os.environ.get("MYRA_GUI_MANAGED") != "1" and "--nogui" not in sys.argv:
        try:
            import multiprocessing; multiprocessing.freeze_support()
            import jarvis_gui
            ctx = multiprocessing.get_context('spawn')
            ctx.Process(target=jarvis_gui.run_gui, daemon=True).start()
            print("✅ GUI launched.")
        except Exception as e:
            print(f"⚠️ GUI: {e}")
    run()
    