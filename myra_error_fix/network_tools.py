import logging
import json
import asyncio
import urllib.request
import phonenumbers
from phonenumbers import geocoder, carrier, timezone
from duckduckgo_search import DDGS
from livekit.agents import function_tool

logger = logging.getLogger(__name__)

def _get_ip_info_sync(target_ip: str = None) -> str:
    """Synchronous helper to get IP info"""
    try:
        # Using ip-api.com (free, no key required for low usage)
        # If target_ip is provided, append it to URL
        url_str = "http://ip-api.com/json/"
        if target_ip:
            url_str += target_ip
            
        with urllib.request.urlopen(url_str) as url:
            data = json.loads(url.read().decode())
            
        if data.get("status") == "fail":
            return f"❌ Could not fetch details for IP: {target_ip or 'Self'}. Reason: {data.get('message')}"
            
        result = (f"🌍 **Network Information** ({'Target' if target_ip else 'Self'})\n"
                  f"🔹 IP: {data.get('query')}\n"
                  f"🔹 ISP: {data.get('isp')}\n"
                  f"🔹 City: {data.get('city')}\n"
                  f"🔹 Region: {data.get('regionName')}\n"
                  f"🔹 Country: {data.get('country')}\n"
                  f"🔹 Timezone: {data.get('timezone')}\n"
                  f"🔹 Lat/Lon: {data.get('lat')}, {data.get('lon')}")
        return result
    except Exception as e:
        logger.error(f"IP info fetch failed: {e}")
        return f"❌ Error fetching network info: {str(e)}"

def _track_phone_number_sync(number: str) -> str:
    """Synchronous helper to track phone number details"""
    try:
        # Parse the number
        # If no country code, assume +91 (India) if starts with 6-9 and length is 10
        if not number.startswith("+"):
            if len(number) == 10 and number.isdigit():
                number = "+91" + number
            else:
                return "❌ Please provide number with Country Code (e.g., +919876543210)"
        
        parsed_number = phonenumbers.parse(number)
        
        if not phonenumbers.is_valid_number(parsed_number):
            return f"❌ Invalid Phone Number: {number}"
            
        # Get location (Region)
        location = geocoder.description_for_number(parsed_number, "en")
        
        # Get Carrier (ISP/Telecom)
        service_provider = carrier.name_for_number(parsed_number, "en")
        
        # Get Timezone
        time_zones = timezone.time_zones_for_number(parsed_number)
        
        # --- Enhanced OSINT Search for Name ---
        possible_name = "Not Found (Publicly)"
        search_results_summary = ""
        
        try:
            # Generate different formats for better search coverage
            # E.g. +919876543210 -> 9876543210, 09876543210
            national_fmt = phonenumbers.format_number(parsed_number, phonenumbers.PhoneNumberFormat.NATIONAL)
            national_cleaned = national_fmt.replace(" ", "").replace("-", "") # 09876543210
            simple_number = str(parsed_number.national_number) # 9876543210
            
            # We try multiple queries to cast a wider net
            queries = [
                f'"{number}" owner name',
                f'"{simple_number}" truecaller',
                f'site:truecaller.com "{simple_number}"',
                f'site:facebook.com "{simple_number}"',
                f'site:linkedin.com "{simple_number}"',
                f'site:instagram.com "{simple_number}"'
            ]
            
            with DDGS() as ddgs:
                for q in queries:
                    # Small delay/randomness not needed for DDGS usually, but good practice if in loop
                    results = list(ddgs.text(q, max_results=1))
                    if results:
                        for res in results:
                            title = res.get('title', '')
                            snippet = res.get('body', '')
                            link = res.get('href', '')
                            
                            # Filter out useless SEO spam sites
                            if any(x in link for x in ['findandtrace', 'mobilenumbertrackr', 'bmobile', 'trace']):
                                continue
                                
                            search_results_summary += f"- **{title}**\n  {snippet[:120]}...\n  [Link]({link})\n"
            
            if search_results_summary:
                possible_name = f"Found potential public records:\n{search_results_summary}"
            else:
                possible_name = "No direct public records found on Truecaller/Social Media."
                
        except Exception as search_err:
            possible_name = f"Search Failed: {str(search_err)}"

        result = (f"📱 **Phone Number Tracking**\n"
                  f"🔹 Number: {number}\n"
                  f"🔹 Location (Registered): {location}\n"
                  f"🔹 Carrier: {service_provider}\n"
                  f"🔹 Timezones: {', '.join(time_zones)}\n"
                  f"🔹 Valid: Yes\n\n"
                  f"🔍 **Public Web Records (Name/ID Search):**\n{possible_name}\n\n"
                  f"⚠️ **Privacy & Legal Limitations:**\n"
                  f"1. **Live Location:** Requires Police/Telecom access (Cell Tower Triangulation).\n"
                  f"2. **ID Card/Exact Address:** Protected by Privacy Laws. No public tool can show this.\n"
                  f"3. **What is shown:** Registered State, Carrier, and Public Internet mentions.")
                  
        return result
    except Exception as e:
        logger.error(f"Phone tracking failed: {e}")
        return f"❌ Error tracking number: {str(e)}"

@function_tool
async def get_public_ip_info(ip_address: str = "") -> str:
    """
    Retrieves IP address and geolocation information.
    
    Args:
        ip_address: (Optional) The specific IP address to track. If not provided, returns self IP info.
    
    Returns:
        Formatted string with network details.
    """
    return await asyncio.to_thread(_get_ip_info_sync, ip_address)

@function_tool
async def track_phone_number(number: str) -> str:
    """
    Tracks phone number details (Location, Carrier, Timezone).
    
    Args:
        number: The phone number to track (preferably with country code, e.g., +91...)
        
    Returns:
        Formatted string with phone details.
    """
    return await asyncio.to_thread(_track_phone_number_sync, number)
