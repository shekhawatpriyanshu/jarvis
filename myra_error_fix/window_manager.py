import pygetwindow as gw
import pyautogui
import time
from typing import List, Optional, Tuple
import platform
from livekit.agents import function_tool

class WindowManager:
    def __init__(self):
        self.system = platform.system()
        pyautogui.FAILSAFE = True
        
    def get_all_windows(self) -> List[str]:
        """
        Get list of all window titles
        
        Returns:
            List of window titles
        """
        try:
            windows = gw.getAllWindows()
            return [window.title for window in windows if window.title.strip()]
        except Exception as e:
            print(f"Error getting windows: {e}")
            return []
    
    def get_active_window(self) -> Optional[str]:
        """
        Get the title of the currently active window
        
        Returns:
            Title of active window or None if error
        """
        try:
            active_window = gw.getActiveWindow()
            return active_window.title if active_window else None
        except Exception as e:
            print(f"Error getting active window: {e}")
            return None
    
    def get_window_by_title(self, title: str) -> Optional[gw.Win32Window]:
        """
        Get window object by title
        
        Args:
            title: Window title to search for
            
        Returns:
            Window object or None if not found
        """
        try:
            windows = gw.getWindowsWithTitle(title)
            return windows[0] if windows else None
        except Exception as e:
            print(f"Error finding window '{title}': {e}")
            return None
    
    def activate_window(self, title: str) -> bool:
        """
        Activate and bring a window to the foreground
        
        Args:
            title: Window title to activate
            
        Returns:
            True if successful, False otherwise
        """
        try:
            window = self.get_window_by_title(title)
            if window:
                window.activate()
                time.sleep(0.1)
                return True
            return False
        except Exception as e:
            print(f"Error activating window '{title}': {e}")
            return False
    
    def minimize_window(self, title: str) -> bool:
        """
        Minimize a window
        
        Args:
            title: Window title to minimize
            
        Returns:
            True if successful, False otherwise
        """
        try:
            window = self.get_window_by_title(title)
            if window:
                window.minimize()
                return True
            return False
        except Exception as e:
            print(f"Error minimizing window '{title}': {e}")
            return False
    
    def maximize_window(self, title: str) -> bool:
        """
        Maximize a window
        
        Args:
            title: Window title to maximize
            
        Returns:
            True if successful, False otherwise
        """
        try:
            window = self.get_window_by_title(title)
            if window:
                window.maximize()
                return True
            return False
        except Exception as e:
            print(f"Error maximizing window '{title}': {e}")
            return False
    
    def restore_window(self, title: str) -> bool:
        """
        Restore a window to normal size
        
        Args:
            title: Window title to restore
            
        Returns:
            True if successful, False otherwise
        """
        try:
            window = self.get_window_by_title(title)
            if window:
                window.restore()
                return True
            return False
        except Exception as e:
            print(f"Error restoring window '{title}': {e}")
            return False
    
    def close_window(self, title: str) -> bool:
        """
        Close a window
        
        Args:
            title: Window title to close
            
        Returns:
            True if successful, False otherwise
        """
        try:
            window = self.get_window_by_title(title)
            if window:
                window.close()
                return True
            return False
        except Exception as e:
            print(f"Error closing window '{title}': {e}")
            return False
    
    def move_window(self, title: str, x: int, y: int) -> bool:
        """
        Move a window to specific coordinates
        
        Args:
            title: Window title to move
            x: X coordinate
            y: Y coordinate
            
        Returns:
            True if successful, False otherwise
        """
        try:
            window = self.get_window_by_title(title)
            if window:
                window.moveTo(x, y)
                return True
            return False
        except Exception as e:
            print(f"Error moving window '{title}': {e}")
            return False
    
    def resize_window(self, title: str, width: int, height: int) -> bool:
        """
        Resize a window to specific dimensions
        
        Args:
            title: Window title to resize
            width: New width
            height: New height
            
        Returns:
            True if successful, False otherwise
        """
        try:
            window = self.get_window_by_title(title)
            if window:
                window.resizeTo(width, height)
                return True
            return False
        except Exception as e:
            print(f"Error resizing window '{title}': {e}")
            return False
    
    def get_window_position(self, title: str) -> Optional[Tuple[int, int]]:
        """
        Get the position of a window
        
        Args:
            title: Window title
            
        Returns:
            Tuple of (x, y) coordinates or None if error
        """
        try:
            window = self.get_window_by_title(title)
            if window:
                return (window.left, window.top)
            return None
        except Exception as e:
            print(f"Error getting window position '{title}': {e}")
            return None
    
    def get_window_size(self, title: str) -> Optional[Tuple[int, int]]:
        """
        Get the size of a window
        
        Args:
            title: Window title
            
        Returns:
            Tuple of (width, height) or None if error
        """
        try:
            window = self.get_window_by_title(title)
            if window:
                return (window.width, window.height)
            return None
        except Exception as e:
            print(f"Error getting window size '{title}': {e}")
            return None
    
    def center_window(self, title: str) -> bool:
        """
        Center a window on the screen
        
        Args:
            title: Window title to center
            
        Returns:
            True if successful, False otherwise
        """
        try:
            window = self.get_window_by_title(title)
            if window:
                screen_width, screen_height = pyautogui.size()
                x = (screen_width - window.width) // 2
                y = (screen_height - window.height) // 2
                window.moveTo(x, y)
                return True
            return False
        except Exception as e:
            print(f"Error centering window '{title}': {e}")
            return False
    
    def cascade_windows(self, titles: List[str], offset: int = 30) -> bool:
        """
        Arrange windows in a cascade pattern
        
        Args:
            titles: List of window titles to arrange
            offset: Offset between windows
            
        Returns:
            True if successful, False otherwise
        """
        try:
            for i, title in enumerate(titles):
                window = self.get_window_by_title(title)
                if window:
                    x = i * offset
                    y = i * offset
                    window.moveTo(x, y)
            return True
        except Exception as e:
            print(f"Error cascading windows: {e}")
            return False
    
    def tile_windows_horizontally(self, titles: List[str]) -> bool:
        """
        Tile windows horizontally across the screen
        
        Args:
            titles: List of window titles to tile
            
        Returns:
            True if successful, False otherwise
        """
        try:
            screen_width = pyautogui.size().width
            window_width = screen_width // len(titles)
            
            for i, title in enumerate(titles):
                window = self.get_window_by_title(title)
                if window:
                    x = i * window_width
                    window.moveTo(x, 0)
                    window.resizeTo(window_width, window.height)
            return True
        except Exception as e:
            print(f"Error tiling windows horizontally: {e}")
            return False
    
    def tile_windows_vertically(self, titles: List[str]) -> bool:
        """
        Tile windows vertically across the screen
        
        Args:
            titles: List of window titles to tile
            
        Returns:
            True if successful, False otherwise
        """
        try:
            screen_height = pyautogui.size().height
            window_height = screen_height // len(titles)
            
            for i, title in enumerate(titles):
                window = self.get_window_by_title(title)
                if window:
                    y = i * window_height
                    window.moveTo(0, y)
                    window.resizeTo(window.width, window_height)
            return True
        except Exception as e:
            print(f"Error tiling windows vertically: {e}")
            return False
    
    def get_screen_size(self) -> Tuple[int, int]:
        """
        Get the screen resolution
        
        Returns:
            Tuple of (width, height)
        """
        try:
            return pyautogui.size()
        except Exception as e:
            print(f"Error getting screen size: {e}")
            return (0, 0)

# Global instance
wm = WindowManager()

@function_tool
async def get_all_open_windows() -> List[str]:
    """Get a list of titles of all open windows."""
    return wm.get_all_windows()

@function_tool
async def activate_window_by_title(title: str) -> bool:
    """Activate and focus a window by its title."""
    return wm.activate_window(title)

@function_tool
async def minimize_window_by_title(title: str) -> bool:
    """Minimize a specific window by its title."""
    return wm.minimize_window(title)

@function_tool
async def maximize_window_by_title(title: str) -> bool:
    """Maximize a specific window by its title."""
    return wm.maximize_window(title)

@function_tool
async def close_window_by_title(title: str) -> bool:
    """Close a specific window by its title."""
    return wm.close_window(title)

@function_tool
async def center_window_on_screen(title: str) -> bool:
    """Center a specific window on the screen."""
    return wm.center_window(title)

if __name__ == "__main__":
    print("Window Manager initialized")
    print("Available windows:", get_all_open_windows()[:5])
