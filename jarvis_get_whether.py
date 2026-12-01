import os
import requests
import logging
from dotenv import load_dotenv
from livekit.agents import function_tool

load_dotenv()

# FIX: Silence noisy logs correctly — set level on root AND this logger
logging.basicConfig(level=logging.ERROR)
logger = logging.getLogger(__name__)
logger.setLevel(logging.ERROR)

_CITY_CACHE: str | None = None


def detect_city_by_ip() -> str:
    global _CITY_CACHE
    if _CITY_CACHE:
        return _CITY_CACHE

    # FIX: Try multiple providers with proper timeout + error isolation
    providers = [
        ("http://ip-api.com/json/", "city"),
        ("https://ipapi.co/json/",  "city"),
    ]
    for url, key in providers:
        try:
            response = requests.get(url, timeout=5)
            if response.status_code == 200:
                city = response.json().get(key)
                if city:
                    _CITY_CACHE = city
                    return city
        except Exception:
            continue

    return "Delhi"  # safe fallback


@function_tool
async def get_weather(city: str = "") -> str:
    """Get current weather for a city (auto-detects if empty)."""
    api_key = os.getenv("OPENWEATHER_API_KEY")
    if not api_key:
        return "OpenWeather API key not found in environment variables."

    if not city or not city.strip():
        city = detect_city_by_ip()

    city = city.strip()
    url = "https://api.openweathermap.org/data/2.5/weather"
    params = {"q": city, "appid": api_key, "units": "metric"}

    try:
        # FIX: Use timeout on weather request too
        response = requests.get(url, params=params, timeout=8)
        if response.status_code != 200:
            return f"Error fetching weather for '{city}'. Please check the city name."

        data = response.json()
        weather   = data["weather"][0]["description"].title()
        temp      = data["main"]["temp"]
        humidity  = data["main"]["humidity"]
        wind      = data["wind"]["speed"]

        return (
            f"Weather in {city}:\n"
            f"- Condition: {weather}\n"
            f"- Temperature: {temp}°C\n"
            f"- Humidity: {humidity}%\n"
            f"- Wind Speed: {wind} m/s"
        )
    except Exception as e:
        return f"Error while fetching weather: {e}"