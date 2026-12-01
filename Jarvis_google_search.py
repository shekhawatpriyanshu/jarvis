import os
import requests
import logging
import asyncio
from dotenv import load_dotenv
from livekit.agents import function_tool
from datetime import datetime

load_dotenv()

# FIX: Only log errors — search results flood INFO
logging.basicConfig(level=logging.ERROR)
logger = logging.getLogger(__name__)


@function_tool
async def google_search(query: str) -> str:
    """Search Google Custom Search API and return top 3 results."""
    api_key          = os.getenv("GOOGLE_SEARCH_API_KEY")
    search_engine_id = os.getenv("SEARCH_ENGINE_ID")

    if not api_key or not search_engine_id:
        return "Google Search API key or Search Engine ID missing from environment."

    url    = "https://www.googleapis.com/customsearch/v1"
    params = {"key": api_key, "cx": search_engine_id, "q": query, "num": 3}

    try:
        # FIX: asyncio.to_thread is correct here — requests is blocking
        response = await asyncio.to_thread(requests.get, url, params=params, timeout=8)
    except Exception as e:
        return f"Network error during search: {e}"

    if response.status_code != 200:
        return f"Google Search API error {response.status_code}: {response.text[:200]}"

    results = response.json().get("items", [])
    if not results:
        return "No results found."

    formatted = ""
    for i, item in enumerate(results, 1):
        title   = item.get("title", "No title")
        link    = item.get("link", "")
        snippet = item.get("snippet", "")
        formatted += f"{i}. {title}\n{link}\n{snippet}\n\n"

    return formatted.strip()


@function_tool
async def get_current_datetime() -> str:
    """Return the current local date and time as ISO string."""
    return datetime.now().isoformat()