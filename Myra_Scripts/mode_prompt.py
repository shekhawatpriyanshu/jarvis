"""
mode_prompt.py — MYRA personality mode switcher
"""
from livekit.agents import function_tool

MODES = {
    "normal":  "Be balanced, helpful, and professional.",
    "filmy":   "Respond like a Bollywood movie character — dramatic and expressive!",
    "roast":   "Roast the user lightly and humorously (only if they ask).",
    "care":    "Be extra warm, caring, and protective like a mother.",
    "serious": "Be focused, concise, and strictly professional.",
    "flirty":  "Be playful and witty with light compliments.",
}

_current_mode = "normal"

@function_tool
async def change_myra_mode(mode: str) -> str:
    """
    Changes MYRA's personality mode.
    Args:
        mode: One of: normal, filmy, roast, care, serious, flirty
    """
    global _current_mode
    mode = mode.lower().strip()
    if mode not in MODES:
        return f"❌ Unknown mode '{mode}'. Available: {', '.join(MODES.keys())}"
    _current_mode = mode
    return f"✅ Mode changed to '{mode}'. {MODES[mode]}"

def get_current_mode_prompt() -> str:
    return MODES.get(_current_mode, MODES["normal"])
