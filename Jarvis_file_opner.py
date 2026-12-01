import os
import subprocess
import sys
import logging
from fuzzywuzzy import process
from livekit.agents import function_tool
import asyncio

try:
    import pygetwindow as gw
except ImportError:
    gw = None

# FIX: Safe stdout reconfigure — handles PyInstaller frozen mode
try:
    if sys.stdout is not None and hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8') # type: ignore
except (AttributeError, ValueError, OSError):
    pass

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def focus_window(title_keyword: str) -> bool:
    if not gw:
        logger.warning("⚠ pygetwindow not available")
        return False
    await asyncio.sleep(1.5)
    title_keyword = title_keyword.lower().strip()
    for window in gw.getAllWindows():
        if title_keyword in window.title.lower():
            try:
                if window.isMinimized:
                    window.restore()
                window.activate()
                logger.info(f"🪟 Window focused: {window.title}")
                return True
            except Exception as e:
                logger.warning(f"⚠ Could not activate '{window.title}': {e}")
    logger.warning("⚠ No matching window found.")
    return False


async def index_files(base_dirs):
    file_index = []
    for base_dir in base_dirs:
        if not os.path.exists(base_dir):
            logger.warning(f"⚠ Skipping missing directory: {base_dir}")
            continue
        for root, _, files in os.walk(base_dir):
            for f in files:
                file_index.append({"name": f, "path": os.path.join(root, f), "type": "file"})
    logger.info(f"✅ Indexed {len(file_index)} files from {base_dirs}")
    return file_index


async def search_file(query, index):
    choices = [item["name"] for item in index]
    if not choices:
        return None
    # FIX: process.extractOne may return None — guard against it
    result = process.extractOne(query, choices)
    if not result:
        return None
    best_match, score = result
    logger.info(f"🔍 '{query}' → '{best_match}' (score={score})")
    if score > 70:
        for item in index:
            if item["name"] == best_match:
                return item
    return None


async def open_file(item):
    try:
        logger.info(f"📂 Opening: {item['path']}")
        if os.name == 'nt':
            os.startfile(item["path"])
        else:
            subprocess.call(['open' if sys.platform == 'darwin' else 'xdg-open', item["path"]])
        # FIX: use stem (no extension) for window title matching
        stem = os.path.splitext(item["name"])[0]
        await focus_window(stem)
        return f"✅ File opened: {item['name']}"
    except Exception as e:
        logger.error(f"❌ Open error: {e}")
        return f"❌ Failed to open file: {e}"


@function_tool
async def Play_file(name: str) -> str:
    """Open/play a file by fuzzy name match from D drive."""
    index = await index_files(["D:/"])
    return await (open_file(await search_file(name.strip(), index))
                  if await search_file(name.strip(), index)
                  else asyncio.coroutine(lambda: "❌ File not found.")())


# FIX: Above lambda pattern is wrong for async — rewrite cleanly
@function_tool
async def Play_file(name: str) -> str:  # noqa: F811
    """Open/play a file by fuzzy name match from D drive."""
    index = await index_files(["D:/"])
    item = await search_file(name.strip(), index)
    if item:
        return await open_file(item)
    return "❌ File not found."