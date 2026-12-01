import ctypes
import os
import requests
import random
import time
from typing import Optional
from livekit.agents import function_tool

# List of futuristic/tech/abstract wallpapers
WALLPAPERS = [
    "https://images.unsplash.com/photo-1518770660439-4636190af475?ixlib=rb-4.0.3&auto=format&fit=crop&w=1920&q=80", # Technology
    "https://images.unsplash.com/photo-1535868463750-c78d9543614f?ixlib=rb-4.0.3&auto=format&fit=crop&w=1920&q=80", # Cyberpunk city
    "https://images.unsplash.com/photo-1526374965328-7f61d4dc18c5?ixlib=rb-4.0.3&auto=format&fit=crop&w=1920&q=80", # Matrix code
    "https://images.unsplash.com/photo-1550751827-4bd374c3f58b?ixlib=rb-4.0.3&auto=format&fit=crop&w=1920&q=80", # Cyberpunk
    "https://images.unsplash.com/photo-1451187580459-43490279c0fa?ixlib=rb-4.0.3&auto=format&fit=crop&w=1920&q=80", # Earth from space
    "https://images.unsplash.com/photo-1519608487953-e999c9dc296f?ixlib=rb-4.0.3&auto=format&fit=crop&w=1920&q=80", # Abstract lights
]

def download_wallpaper(url: str, save_path: str) -> bool:
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        response = requests.get(url, headers=headers, timeout=10, allow_redirects=True)
        if response.status_code == 200:
            with open(save_path, 'wb') as f:
                f.write(response.content)
            return True
        else:
            print(f"Failed to download from {url}. Status code: {response.status_code}")
    except Exception as e:
        print(f"Error downloading wallpaper from {url}: {e}")
    return False

@function_tool
async def change_wallpaper(image_path: str = "") -> bool:
    """
    Changes the desktop wallpaper.
    If image_path is None, downloads a random futuristic wallpaper.
    """
    try:
        if not image_path:
            # Create wallpapers directory in user's Pictures folder (more reliable in EXE than project root)
            try:
                # Use standard Windows Pictures folder
                user_profile = os.environ.get('USERPROFILE')
                if user_profile:
                    wallpaper_dir = os.path.join(user_profile, "Pictures", "JarvisWallpapers")
                else:
                    # Fallback to current working directory/wallpapers if USERPROFILE is missing (unlikely)
                    wallpaper_dir = os.path.join(os.getcwd(), "wallpapers")
            except Exception:
                 wallpaper_dir = os.path.join(os.getcwd(), "wallpapers")
            
            os.makedirs(wallpaper_dir, exist_ok=True)
            
            # Pick a random wallpaper URL
            random.shuffle(WALLPAPERS)
            filename = f"wallpaper_{int(time.time())}.jpg"
            image_path = os.path.join(wallpaper_dir, filename)
            
            success = False
            # Try URLs from list
            for url in WALLPAPERS:
                print(f"Downloading wallpaper from {url}...")
                if download_wallpaper(url, image_path):
                    success = True
                    break
            
            # Fallback
            if not success:
                print("Trying fallback to picsum...")
                if download_wallpaper("https://picsum.photos/1920/1080", image_path):
                    success = True

            if not success:
                print("Failed to download wallpaper from all sources.")
                return False
                
        # Normalize path
        image_path = os.path.abspath(image_path)
        
        if not os.path.exists(image_path):
            print(f"Wallpaper file not found: {image_path}")
            return False
            
        # SPI_SETDESKWALLPAPER = 20
        # SPIF_UPDATEINIFILE = 0x01
        # SPIF_SENDWININICHANGE = 0x02
        # SystemParametersInfoW is for Unicode (Python 3 uses unicode strings by default)
        ctypes.windll.user32.SystemParametersInfoW(20, 0, image_path, 3)
        print(f"Wallpaper changed to {image_path}")
        return True
        
    except Exception as e:
        print(f"Error changing wallpaper: {e}")
        return False

if __name__ == "__main__":
    change_wallpaper()
