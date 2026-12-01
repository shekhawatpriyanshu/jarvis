import cv2
import turtle
import numpy as np
import time
from tkinter import Tk
from tkinter.filedialog import askopenfilename
from livekit import agents
import threading
import asyncio

positions = []


def find_closest(p):
    if len(positions) > 0:
        nodes = np.array(positions)
        distances = np.sum((nodes - p) ** 2, axis=1)
        i_min = np.argmin(distances)
        return positions[i_min]
    return None


def outline(image_path):
    src_image = cv2.imread(image_path, 0)
    if src_image is None:
        raise ValueError(f"Could not read image from {image_path}")
    blurred = cv2.GaussianBlur(src_image, (7, 7), 0)
    th3 = cv2.adaptiveThreshold(
        blurred, maxValue=255,
        adaptiveMethod=cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        thresholdType=cv2.THRESH_BINARY,
        blockSize=9, C=2
    )
    return th3


def select_image_file():
    file_path = None

    def open_dialog():
        nonlocal file_path
        root = Tk()
        root.withdraw()
        root.attributes('-topmost', True)
        file_path = askopenfilename(
            title="Image select kijiye / Please select an image",
            filetypes=[
                ("Image Files", "*.png *.jpg *.jpeg *.bmp *.gif"),
                ("PNG files", "*.png"),
                ("JPG files", "*.jpg *.jpeg"),
                ("All files", "*.*")
            ]
        )
        root.destroy()

    thread = threading.Thread(target=open_dialog, daemon=True)
    thread.start()
    thread.join(timeout=60)
    return file_path


def create_drawing(image_path):
    try:
        global positions
        im = cv2.imread(image_path, 0)
        if im is None:
            return "❌ Image load nahi hua / Image could not be loaded"

        th3 = outline(image_path)
        WIDTH = im.shape[1]
        HEIGHT = im.shape[0]
        print(f"Image dimensions: {WIDTH}x{HEIGHT}")

        CUTOFF_LEN = ((WIDTH + HEIGHT) / 2) / 60
        iH, iW = np.where(th3 == [0])
        iW = iW - WIDTH / 2
        iH = -1 * (iH - HEIGHT / 2)
        positions = [list(iwh) for iwh in zip(iW, iH)]

        win = turtle.Screen()
        win.bgcolor('white')
        win.title("Myra Drawing - Turtle Graphics")

        t = turtle.Turtle()
        t.color("brown")
        t.shapesize(1)
        t.pencolor("gray30")
        t.speed(0)
        turtle.tracer(0, 0)
        t.penup()

        if len(positions) > 0:
            t.goto(positions[0])
            t.pendown()
            p = positions[0]
            step_count = 0
            while p:
                p = find_closest(p)
                if p:
                    current_pos = np.asarray(t.pos())
                    new_pos = np.asarray(p)
                    length = np.linalg.norm(new_pos - current_pos)
                    if length < CUTOFF_LEN:
                        t.goto(p)
                    else:
                        t.penup()
                        t.goto(p)
                        t.pendown()
                    positions.remove(p)
                    step_count += 1
                    if step_count % 50 == 0:
                        turtle.update()
                else:
                    p = None
            turtle.update()

        turtle.done()
        return "✅ Drawing banai gyi! / Drawing completed successfully!"

    except Exception as e:
        return f"❌ Error: {str(e)}"


@agents.function_tool
async def make_drawing() -> str:
    """
    Interactive drawing tool - creates a drawing from an image using turtle graphics.
    """
    try:
        # FIX: use asyncio.get_running_loop() instead of deprecated asyncio.get_event_loop()
        loop = asyncio.get_running_loop()
        image_path = await loop.run_in_executor(None, select_image_file)

        if not image_path:
            return "❌ Koi image select nahi kiya / No image was selected"

        result = await loop.run_in_executor(None, create_drawing, image_path)
        return result

    except Exception as e:
        return f"❌ Error in drawing creation: {str(e)}"
