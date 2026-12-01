import os
import logging
import asyncio
import json
from typing import Annotated, Optional, List
from livekit import agents
import win32com.client
import pythoncom

logger = logging.getLogger(__name__)

# --- Helper Functions ---

def _get_active_ppt():
    """Gets the active PowerPoint application and presentation, or opens a new one."""
    try:
        # Initialize COM in the current thread
        pythoncom.CoInitialize()
        
        try:
            ppt_app = win32com.client.GetActiveObject("PowerPoint.Application")
        except Exception:
            ppt_app = win32com.client.Dispatch("PowerPoint.Application")
            ppt_app.Visible = True

        # Try to get active presentation
        if ppt_app.Presentations.Count > 0:
            presentation = ppt_app.ActivePresentation
        else:
            presentation = ppt_app.Presentations.Add()
        
        return ppt_app, presentation
    except Exception as e:
        logger.error(f"Error connecting to PowerPoint: {e}")
        return None, None

# --- PowerPoint Automation Tools ---

@agents.function_tool
async def create_ppt_presentation(
    topic: Annotated[str, "The topic of the presentation"],
    slides_content: Annotated[str, "JSON string of slide data. Example: '[{\"title\": \"Intro\", \"content\": \"Bullet 1\"}, ...]'"] = None,
    num_slides: Annotated[int, "Fallback number of slides if content not provided"] = 5,
    title: Annotated[str, "Title for the first slide"] = None
) -> str:
    """
    Creates a new PowerPoint presentation.
    IMPORTANT: Provide 'slides_content' as a JSON string to populate specific titles and bullet points.
    If 'slides_content' is missing, it creates generic placeholder slides.
    """
    try:
        def _create_ppt_task():
            ppt_app, presentation = _get_active_ppt()
            if not ppt_app or not presentation:
                return "❌ Could not open PowerPoint."

            # Slide Layout Constants
            ppLayoutTitle = 1
            ppLayoutText = 2
            
            # --- 1. Create Title Slide ---
            slide1 = presentation.Slides.Add(1, ppLayoutTitle)
            slide1.Shapes(1).TextFrame.TextRange.Text = title if title else topic
            slide1.Shapes(2).TextFrame.TextRange.Text = f"A presentation about {topic}"

            # --- 2. Create Content Slides ---
            
            # Strategy A: Use provided detailed content (Preferred)
            if slides_content:
                try:
                    slides_data = json.loads(slides_content)
                    for i, slide_data in enumerate(slides_data):
                        # Add slide (index starts at 2 because of title slide)
                        slide = presentation.Slides.Add(i + 2, ppLayoutText)
                        
                        # Set Title
                        slide_title = slide_data.get("title", f"Slide {i+1}")
                        slide.Shapes(1).TextFrame.TextRange.Text = slide_title
                        
                        # Set Content (Bullet points)
                        content_text = slide_data.get("content", "")
                        # Ensure content is string
                        if isinstance(content_text, list):
                            content_text = "\n".join(content_text)
                            
                        slide.Shapes(2).TextFrame.TextRange.Text = content_text
                        
                    return f"✅ Created presentation with {len(slides_data)} custom slides on '{topic}'."
                except json.JSONDecodeError:
                    return "⚠️ Error: Invalid JSON in 'slides_content'. Falling back to generic slides."
                except Exception as e:
                    return f"❌ Error adding custom slides: {str(e)}"

            # Strategy B: Fallback to generic placeholders
            else:
                for i in range(2, num_slides + 2):
                    slide = presentation.Slides.Add(i, ppLayoutText)
                    slide.Shapes(1).TextFrame.TextRange.Text = f"{topic} - Section {i-1}"
                    slide.Shapes(2).TextFrame.TextRange.Text = f"• Point 1 for Section {i-1}\n• Point 2 for Section {i-1}\n• Details regarding {topic}"
                
                return f"✅ Created generic presentation with {num_slides} slides. (Tip: Provide 'slides_content' for specific details)"

        return await asyncio.to_thread(_create_ppt_task)
    except Exception as e:
        return f"❌ Error creating presentation: {str(e)}"

@agents.function_tool
async def add_ppt_slide(
    title: Annotated[str, "Title of the slide"],
    content: Annotated[str, "Bullet points or text content for the slide"],
    slide_layout: Annotated[str, "Layout type: 'title', 'text', 'blank'"] = "text"
) -> str:
    """
    Adds a new slide to the active PowerPoint presentation.
    """
    try:
        def _add_slide_task():
            ppt_app, presentation = _get_active_ppt()
            if not presentation:
                return "❌ No active presentation found."

            # Map layout names to constants
            layouts = {
                "title": 1,       # ppLayoutTitle
                "text": 2,        # ppLayoutText
                "two_content": 3, # ppLayoutTwoColumnText
                "blank": 12       # ppLayoutBlank
            }
            layout_code = layouts.get(slide_layout.lower(), 2)

            # Add slide at the end
            slide_index = presentation.Slides.Count + 1
            slide = presentation.Slides.Add(slide_index, layout_code)

            try:
                # Set Title
                if layout_code != 12: # Not blank
                    slide.Shapes(1).TextFrame.TextRange.Text = title
                
                # Set Content
                if layout_code == 2: # Text layout
                    slide.Shapes(2).TextFrame.TextRange.Text = content
            except Exception as e:
                return f"⚠️ Slide added but failed to set text: {e}"

            return f"✅ Added slide '{title}' (Slide {slide_index})."

        return await asyncio.to_thread(_add_slide_task)
    except Exception as e:
        return f"❌ Error adding slide: {str(e)}"

@agents.function_tool
async def control_ppt_slideshow(
    command: Annotated[str, "Command: 'start', 'next', 'previous', 'end'"]
) -> str:
    """
    Controls the PowerPoint slideshow (Start, Next Slide, Previous Slide, End).
    """
    try:
        def _control_task():
            ppt_app, presentation = _get_active_ppt()
            if not presentation:
                return "❌ No active presentation."

            cmd = command.lower().strip()
            
            if cmd == "start":
                presentation.SlideShowSettings.Run()
                return "✅ Slideshow started."
            
            # For navigation, we need the SlideShowWindows object
            if ppt_app.SlideShowWindows.Count > 0:
                ss_window = ppt_app.SlideShowWindows(1)
                if cmd == "next":
                    ss_window.View.Next()
                    return "⏩ Next slide."
                elif cmd == "previous":
                    ss_window.View.Previous()
                    return "⏪ Previous slide."
                elif cmd == "end":
                    ss_window.View.Exit()
                    return "⏹️ Slideshow ended."
            else:
                return "⚠️ Slideshow is not running. Use 'start' first."
            
            return f"❓ Unknown command: {command}"

        return await asyncio.to_thread(_control_task)
    except Exception as e:
        return f"❌ Error controlling slideshow: {str(e)}"