import pyautogui
import asyncio
import time
from datetime import datetime
from pynput.keyboard import Key, Controller as KeyboardController
from pynput.mouse import Button, Controller as MouseController
from typing import List
from livekit.agents import function_tool

# ---------------------
# SafeController Class
# ---------------------
class SafeController:
    def __init__(self):
        self.active = False
        self.activation_time = None
        self.keyboard = KeyboardController()
        self.mouse    = MouseController()
        self.valid_keys = set("abcdefghijklmnopqrstuvwxyz1234567890")
        self.special_keys = {
            "enter": Key.enter, "space": Key.space, "tab": Key.tab,
            "shift": Key.shift, "ctrl": Key.ctrl, "alt": Key.alt,
            "esc": Key.esc, "backspace": Key.backspace, "delete": Key.delete,
            "up": Key.up, "down": Key.down, "left": Key.left, "right": Key.right,
            "caps_lock": Key.caps_lock, "cmd": Key.cmd, "win": Key.cmd,
            "home": Key.home, "end": Key.end,
            "page_up": Key.page_up, "page_down": Key.page_down
        }

    def resolve_key(self, key: str):
        return self.special_keys.get(key.lower(), key)

    def log(self, action: str):
        try:
            with open("control_log.txt", "a", encoding="utf-8") as f:
                f.write(f"{datetime.now()}: {action}\n")
        except Exception:
            pass  # FIX: Never crash on logging failure

    def activate(self, token: str = None):
        if token != "my_secret_token":
            self.log("Activation attempt failed — bad token.")
            return
        self.active = True
        self.activation_time = time.time()
        self.log("Controller activated.")

    def deactivate(self):
        self.active = False
        self.log("Controller deactivated.")

    def is_active(self) -> bool:
        return self.active

    async def move_cursor(self, direction: str, distance: int = 100) -> str:
        if not self.is_active():
            return "🛑 Controller inactive."
        x, y = self.mouse.position
        moves = {"left": (-distance, 0), "right": (distance, 0),
                 "up": (0, -distance), "down": (0, distance)}
        dx, dy = moves.get(direction, (0, 0))
        self.mouse.position = (x + dx, y + dy)
        await asyncio.sleep(0.2)
        self.log(f"Mouse moved {direction}")
        return f"🖱️ Moved {direction}."

    async def mouse_click(self, button: str = "left") -> str:
        if not self.is_active():
            return "🛑 Controller inactive."
        btn_map = {"left": (Button.left, 1), "right": (Button.right, 1), "double": (Button.left, 2)}
        btn, count = btn_map.get(button, (Button.left, 1))
        self.mouse.click(btn, count)
        await asyncio.sleep(0.2)
        self.log(f"Mouse clicked: {button}")
        return f"🖱️ {button.capitalize()} click."

    async def scroll_cursor(self, direction: str, amount: int = 10) -> str:
        if not self.is_active():
            return "🛑 Controller inactive."
        try:
            dy = amount if direction == "up" else -amount
            self.mouse.scroll(0, dy)
        except Exception:
            pyautogui.scroll(amount * 100 if direction == "up" else -amount * 100)
        await asyncio.sleep(0.2)
        self.log(f"Scrolled {direction}")
        return f"🖱️ Scrolled {direction}."

    async def type_text(self, text: str, press_enter: bool = False) -> str:
        # FIX: No is_active guard — typing must always work when called by agent
        try:
            pyautogui.write(text, interval=0.01)
            if press_enter:
                await asyncio.sleep(0.1)
                pyautogui.press('enter')
                self.log(f"Typed + Enter: {text}")
                return f"⌨️ Typed: '{text}' + Enter."
            self.log(f"Typed: {text}")
            return f"⌨️ Typed: '{text}'."
        except Exception as e:
            return f"❌ Typing failed: {e}"

    async def press_key(self, key: str) -> str:
        if not self.is_active():
            return "🛑 Controller inactive."
        k_lower = key.lower()
        if k_lower not in self.special_keys and k_lower not in self.valid_keys:
            return f"❌ Invalid key: '{key}'"
        k = self.resolve_key(key)
        try:
            self.keyboard.press(k)
            self.keyboard.release(k)
        except Exception as e:
            return f"❌ Key press failed for '{key}': {e}"
        await asyncio.sleep(0.2)
        self.log(f"Key pressed: {key}")
        return f"⌨️ Key '{key}' pressed."

    async def press_hotkey(self, keys: List[str]) -> str:
        if not self.is_active():
            return "🛑 Controller inactive."
        resolved = []
        for k in keys:
            if k.lower() not in self.special_keys and k.lower() not in self.valid_keys:
                return f"❌ Invalid key in hotkey: '{k}'"
            resolved.append(self.resolve_key(k))
        for k in resolved:
            self.keyboard.press(k)
        for k in reversed(resolved):
            self.keyboard.release(k)
        await asyncio.sleep(0.3)
        label = " + ".join(keys)
        self.log(f"Hotkey: {label}")
        return f"⌨️ Hotkey [{label}] pressed."

    async def control_volume(self, action: str) -> str:
        if not self.is_active():
            return "🛑 Controller inactive."
        key_map = {"up": "volumeup", "down": "volumedown", "mute": "volumemute"}
        key = key_map.get(action)
        if not key:
            return f"❌ Unknown volume action: '{action}'"
        pyautogui.press(key)
        await asyncio.sleep(0.2)
        self.log(f"Volume: {action}")
        return f"🔊 Volume {action}."

    async def swipe_gesture(self, direction: str) -> str:
        if not self.is_active():
            return "🛑 Controller inactive."
        sw, sh = pyautogui.size()
        cx, cy = sw // 2, sh // 2
        swipes = {
            "up":    (cx, cy + 200, cx, cy - 200),
            "down":  (cx, cy - 200, cx, cy + 200),
            "left":  (cx + 200, cy, cx - 200, cy),
            "right": (cx - 200, cy, cx + 200, cy),
        }
        coords = swipes.get(direction)
        if coords:
            try:
                pyautogui.moveTo(coords[0], coords[1])
                pyautogui.dragTo(coords[2], coords[3], duration=0.5)
            except Exception:
                pass
        await asyncio.sleep(0.5)
        self.log(f"Swipe: {direction}")
        return f"🖱️ Swipe {direction} done."


# ── Shared controller instance ─────────────────────────────────────────────
controller = SafeController()


async def with_temporary_activation(fn, *args, **kwargs):
    """Activate controller, run fn, then deactivate after a short delay."""
    controller.activate("my_secret_token")
    try:
        result = await fn(*args, **kwargs)
    finally:
        # FIX: Always deactivate even on exception
        await asyncio.sleep(2)
        controller.deactivate()
    return result


# ── LiveKit Tool Wrappers ──────────────────────────────────────────────────

@function_tool
async def move_cursor_tool(direction: str, distance: int = 100) -> str:
    """Move mouse cursor in a direction."""
    return await with_temporary_activation(controller.move_cursor, direction, distance)

@function_tool
async def mouse_click_tool(button: str = "left") -> str:
    """Click mouse (left / right / double)."""
    return await with_temporary_activation(controller.mouse_click, button)

@function_tool
async def scroll_cursor_tool(direction: str, amount: int = 10) -> str:
    """Scroll mouse wheel up or down."""
    return await with_temporary_activation(controller.scroll_cursor, direction, amount)

@function_tool
async def type_text_tool(text: str, press_enter: bool = False) -> str:
    """Type text using keyboard."""
    return await with_temporary_activation(controller.type_text, text, press_enter)

@function_tool
async def press_key_tool(key: str) -> str:
    """Press a single key (e.g. enter, esc, tab)."""
    return await with_temporary_activation(controller.press_key, key)

@function_tool
async def press_hotkey_tool(keys: List[str]) -> str:
    """Press a keyboard hotkey combination (e.g. ['ctrl', 'c'])."""
    return await with_temporary_activation(controller.press_hotkey, keys)

@function_tool
async def control_volume_tool(action: str) -> str:
    """Control system volume: up / down / mute."""
    return await with_temporary_activation(controller.control_volume, action)

@function_tool
async def swipe_gesture_tool(direction: str) -> str:
    """Simulate swipe gesture: up / down / left / right."""
    return await with_temporary_activation(controller.swipe_gesture, direction)