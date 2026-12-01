# jarvis_gui.py — MYRA 2.0 HUD
# Complete rewrite: Sound wave animation, working mic toggle, fast response UI

import sys, math, random, time, os, logging, threading
from datetime import datetime, timedelta
import tempfile
import asyncio

try:
    import edge_tts
except ImportError:
    edge_tts = None

try:
    import psutil
except:
    psutil = None

try:
    import pyttsx3
except Exception:
    pyttsx3 = None

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

cv2 = None

from PySide6.QtCore import (
    Qt, QTimer, QRectF, QPointF, QSize, QObject, Signal,
    QThread, QUrl, QPropertyAnimation, QEasingCurve, Property
)
from PySide6.QtGui import (
    QPainter, QColor, QPen, QFont, QLinearGradient, QRadialGradient,
    QImage, QPixmap, QBrush, QPainterPath, QFontMetrics
)
from PySide6.QtWidgets import (
    QApplication, QWidget, QMainWindow, QLabel, QVBoxLayout, QHBoxLayout,
    QFrame, QSizePolicy, QGridLayout, QPushButton, QListWidget, QTextEdit,
    QSlider, QFileDialog, QMessageBox, QDialog, QFormLayout, QSpinBox
)
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput

# ─────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────
def clamp(v, lo, hi): return max(lo, min(hi, v))
def safe_now_str(): return datetime.now().strftime("%Y%m%d_%H%M%S")

THEMES = {
    "blue":  {"bg": (5, 12, 20),  "accent": (60, 200, 255),  "glow": (60,  200, 255, 180)},
    "red":   {"bg": (18, 6, 8),   "accent": (255, 110, 90),  "glow": (255, 110,  90, 180)},
    "green": {"bg": (6, 18, 12),  "accent": (80, 220, 120),  "glow": (80,  220, 120, 180)},
}
THEME_ORDER = ["blue", "red", "green"]

# ─────────────────────────────────────────────────────
# Sound Wave Widget — plays when AI is speaking
# ─────────────────────────────────────────────────────
class SoundWaveWidget(QWidget):
    """
    Animated equalizer bars that animate when AI is speaking.
    Call set_speaking(True) to start, set_speaking(False) to stop.
    """
    def __init__(self, parent=None, bar_count=28, color=(60, 200, 255)):
        super().__init__(parent)
        self.bar_count = bar_count
        self.color = color
        self.is_speaking = False
        self.is_mic_active = False
        self._phase = 0.0
        self._bars = [0.08] * bar_count      # height ratio 0..1
        self._target = [0.08] * bar_count
        self.setMinimumHeight(56)
        self.setMinimumWidth(bar_count * 7)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._step)
        self._timer.start(30)   # ~33 fps

    def set_color(self, r, g, b):
        self.color = (r, g, b)

    def set_speaking(self, speaking: bool):
        self.is_speaking = speaking
        if not speaking:
            self._target = [0.08] * self.bar_count

    def set_mic_active(self, active: bool):
        self.is_mic_active = active

    def _step(self):
        self._phase += 0.12
        if self.is_speaking:
            for i in range(self.bar_count):
                # Multi-sine creates organic wave
                v = (
                    0.55 * math.sin(self._phase + i * 0.45) +
                    0.25 * math.sin(self._phase * 1.7 + i * 0.9) +
                    0.15 * math.sin(self._phase * 0.6 + i * 1.3) +
                    0.05 * random.random()
                )
                self._target[i] = clamp((v + 1.0) / 2.0 * 0.92 + 0.08, 0.08, 1.0)
        elif self.is_mic_active:
            for i in range(self.bar_count):
                v = 0.15 * math.sin(self._phase * 0.8 + i * 0.6) + 0.08 * random.random()
                self._target[i] = clamp((v + 1.0) / 2.0 * 0.35 + 0.04, 0.04, 0.42)
        else:
            self._target = [0.05 + 0.03 * math.sin(self._phase * 0.3 + i * 0.7) for i in range(self.bar_count)]

        # Smooth toward target
        spd = 0.22 if (self.is_speaking or self.is_mic_active) else 0.10
        for i in range(self.bar_count):
            self._bars[i] += (self._target[i] - self._bars[i]) * spd

        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        total_bars = self.bar_count
        bar_w = max(3, (w - total_bars) / total_bars)
        gap = 1

        r, g, b = self.color
        speaking_boost = 1.0 if self.is_speaking else 0.55

        for i, ratio in enumerate(self._bars):
            x = i * (bar_w + gap)
            bar_h = ratio * h * 0.96
            y = (h - bar_h) / 2

            alpha = int(clamp(160 + ratio * 90, 80, 255) * speaking_boost)
            grad = QLinearGradient(x, y, x, y + bar_h)
            grad.setColorAt(0.0, QColor(r, g, b, alpha))
            grad.setColorAt(0.5, QColor(r, g, b, int(alpha * 0.85)))
            grad.setColorAt(1.0, QColor(r // 2, g // 2, b // 2, int(alpha * 0.4)))

            radius = bar_w / 2
            path = QPainterPath()
            path.addRoundedRect(QRectF(x, y, bar_w, bar_h), radius, radius)
            p.fillPath(path, QBrush(grad))

        p.end()


# ─────────────────────────────────────────────────────
# Mic Button — glows green when active
# ─────────────────────────────────────────────────────
class MicButton(QPushButton):
    mic_toggled = Signal(bool)   # True = ON, False = OFF

    def __init__(self, parent=None):
        super().__init__(parent)
        self._mic_on = True
        self.setFixedSize(52, 52)
        self.setToolTip("Toggle Microphone")
        self.setCursor(Qt.PointingHandCursor) # type: ignore
        self._pulse = 0.0
        self._pulse_dir = 1
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._pulse_step)
        self._timer.start(40)
        self.clicked.connect(self._on_click)
        self._update_style()

    def _on_click(self):
        self._mic_on = not self._mic_on
        self.mic_toggled.emit(self._mic_on)
        self._update_style()

    def is_mic_on(self):
        return self._mic_on

    def set_mic(self, on: bool):
        self._mic_on = on
        self._update_style()
        self.mic_toggled.emit(self._mic_on)

    def _update_style(self):
        if self._mic_on:
            self.setText("🎙️")
            self.setStyleSheet("""
                QPushButton {
                    font-size: 22px;
                    background: qradialgradient(cx:0.5,cy:0.5,radius:0.7,
                        fx:0.5,fy:0.5,stop:0 rgba(50,220,120,200), stop:1 rgba(20,80,40,180));
                    border: 2px solid rgba(80,255,150,200);
                    border-radius: 26px;
                    color: white;
                }
                QPushButton:hover {
                    background: qradialgradient(cx:0.5,cy:0.5,radius:0.7,
                        fx:0.5,fy:0.5,stop:0 rgba(80,255,150,230), stop:1 rgba(30,100,60,200));
                    border: 2px solid rgba(100,255,180,255);
                }
                QPushButton:pressed { background: rgba(20,80,40,200); }
            """)
        else:
            self.setText("🔇")
            self.setStyleSheet("""
                QPushButton {
                    font-size: 22px;
                    background: qradialgradient(cx:0.5,cy:0.5,radius:0.7,
                        fx:0.5,fy:0.5,stop:0 rgba(200,60,60,160), stop:1 rgba(80,20,20,160));
                    border: 2px solid rgba(255,80,80,160);
                    border-radius: 26px;
                    color: white;
                }
                QPushButton:hover {
                    background: rgba(200,60,60,200);
                    border: 2px solid rgba(255,100,100,255);
                }
            """)

    def _pulse_step(self):
        if self._mic_on:
            self._pulse += 0.08 * self._pulse_dir
            if self._pulse >= 1.0: self._pulse_dir = -1
            if self._pulse <= 0.0: self._pulse_dir = 1
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        if self._mic_on:
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            glow_alpha = int(30 + self._pulse * 40)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(80, 255, 150, glow_alpha))
            margin = int(4 + self._pulse * 4)
            p.drawEllipse(margin, margin, self.width() - 2*margin, self.height() - 2*margin)
            p.end()


# ─────────────────────────────────────────────────────
# TTS Thread (edge_tts based)
# ─────────────────────────────────────────────────────
class TTSThread(QThread):
    audio_ready = Signal(str)
    failure = Signal(str)

    def __init__(self, text, voice="en-GB-RyanNeural"):
        super().__init__()
        self.text = text
        self.voice = voice

    def run(self):
        if not edge_tts:
            self.failure.emit("edge_tts not installed")
            return

        async def _gen():
            try:
                communicate = edge_tts.Communicate(self.text, self.voice)
                filename = f"jarvis_tts_{int(time.time())}_{random.randint(1000,9999)}.mp3"
                temp_path = os.path.join(tempfile.gettempdir(), filename)
                await communicate.save(temp_path)
                return temp_path
            except Exception as e:
                return None

        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            result = loop.run_until_complete(_gen())
            loop.close()
            if result:
                self.audio_ready.emit(result)
            else:
                self.failure.emit("TTS generation failed")
        except Exception as e:
            self.failure.emit(str(e))


# ─────────────────────────────────────────────────────
# System Worker (background thread)
# ─────────────────────────────────────────────────────
class SystemWorker(QObject):
    stats_updated = Signal(dict)
    network_updated = Signal(dict)
    processes_updated = Signal(list, str)

    def __init__(self):
        super().__init__()
        self._is_running = True
        self.last_net = None
        self.last_net_time = time.time()

    def stop(self):
        self._is_running = False

    def run(self):
        counter = 0
        while self._is_running:
            if psutil:
                stats = self._get_system_stats()
                self.stats_updated.emit(stats)
                net = self._get_network_stats()
                self.network_updated.emit(net)
                if counter % 3 == 0:
                    procs, uptime = self._get_process_list()
                    self.processes_updated.emit(procs, uptime)
            else:
                self.stats_updated.emit({
                    'cpu': random.uniform(5, 50),
                    'temp': 42.0, 'batt': 80.0,
                    'mem': random.uniform(20, 60), 'disk': 40.0
                })
                self.network_updated.emit({'up': random.random(), 'dn': random.random() * 2})
                if counter % 3 == 0:
                    self.processes_updated.emit([("python.exe", 5.0), ("System", 1.0)], "Uptime: N/A")
            counter += 1
            time.sleep(1)

    def _get_system_stats(self):
        try: cpu = psutil.cpu_percent()
        except: cpu = 0
        try: mem = psutil.virtual_memory().percent
        except: mem = 0
        try: disk = psutil.disk_usage('/').percent
        except: disk = 0
        temp = 42.0
        try:
            temps = psutil.sensors_temperatures()
            if temps:
                temp = next((v[0].current for k, v in temps.items() if v), 42.0)
        except: pass
        batt = 80.0
        try:
            b = psutil.sensors_battery()
            if b: batt = b.percent
        except: pass
        return {'cpu': cpu, 'mem': mem, 'disk': disk, 'temp': temp, 'batt': batt}

    def _get_network_stats(self):
        now = time.time()
        try:
            c = psutil.net_io_counters()
            if self.last_net is None:
                self.last_net, self.last_net_time = c, now
                return {'up': 0, 'dn': 0}
            dt = max(now - self.last_net_time, 0.001)
            up = (c.bytes_sent - self.last_net.bytes_sent) / dt / (1024*1024)
            dn = (c.bytes_recv - self.last_net.bytes_recv) / dt / (1024*1024)
            self.last_net, self.last_net_time = c, now
            return {'up': up, 'dn': dn}
        except:
            return {'up': 0, 'dn': 0}

    def _get_process_list(self):
        try:
            boot = datetime.fromtimestamp(psutil.boot_time())
            uptime = str(timedelta(seconds=int((datetime.now() - boot).total_seconds())))
            procs = sorted(psutil.process_iter(['name', 'cpu_percent']),
                           key=lambda p: p.info['cpu_percent'], reverse=True)
            return [(p.info['name'], p.info['cpu_percent']) for p in procs[:7]], f"Uptime: {uptime}"
        except:
            return [], "Uptime: N/A"


# ─────────────────────────────────────────────────────
# NeonBar
# ─────────────────────────────────────────────────────
class NeonBar(QWidget):
    def __init__(self, label="", style='cyan'):
        super().__init__()
        self.label = label
        self.style = style
        self._value = 0.0
        self.setMinimumHeight(28)

        COLORS = {
            'cyan':  ((60, 200, 255), (0, 80, 120)),
            'pink':  ((255, 140, 200), (100, 0, 60)),
            'green': ((80, 220, 120),  (0, 80, 30)),
            'amber': ((255, 190, 60),  (100, 60, 0)),
        }
        self.fg, self.bg = COLORS.get(style, COLORS['cyan'])

    def setValue(self, v):
        self._value = clamp(float(v), 0.0, 100.0)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        r, g, b = self.fg
        ratio = self._value / 100.0

        # Track
        p.setBrush(QColor(20, 28, 40, 180))
        p.setPen(QPen(QColor(r, g, b, 40), 1))
        p.drawRoundedRect(0, h//2 - 5, w, 10, 5, 5)

        # Fill
        fill_w = int(w * ratio)
        if fill_w > 0:
            grad = QLinearGradient(0, 0, fill_w, 0)
            grad.setColorAt(0, QColor(r//2, g//2, b//2, 200))
            grad.setColorAt(1, QColor(r, g, b, 240))
            p.setBrush(QBrush(grad))
            p.setPen(Qt.NoPen)
            p.drawRoundedRect(0, h//2 - 5, fill_w, 10, 5, 5)

        # Label
        p.setPen(QColor(200, 220, 240))
        p.setFont(QFont("Consolas", 8))
        p.drawText(4, 0, w - 8, h//2 - 6, Qt.AlignLeft | Qt.AlignVCenter, self.label)
        p.drawText(0, 0, w - 4, h//2 - 6, Qt.AlignRight | Qt.AlignVCenter, f"{self._value:.1f}%")
        p.end()


# ─────────────────────────────────────────────────────
# Energy Core (Center Animated Circle)
# ─────────────────────────────────────────────────────
class EnergyCore(QWidget):
    def __init__(self):
        super().__init__()
        self._angle = 0.0
        self._speed = 1.0
        self._glow = 1.0
        self._rings = 5
        self._theme = "blue"
        self._is_speaking = False
        self._speak_pulse = 0.0
        self.setMinimumSize(220, 220)

    def set_speed(self, s): self._speed = s
    def set_glow(self, g): self._glow = g
    def set_rings(self, r): self._rings = r
    def set_theme(self, t): self._theme = t; self.update()
    def set_speaking(self, speaking):
        self._is_speaking = speaking
        self.update()

    def animate_step(self):
        self._angle += 0.8 * self._speed
        if self._angle >= 360: self._angle -= 360
        if self._is_speaking:
            self._speak_pulse = (math.sin(time.time() * 8) + 1) / 2
        else:
            self._speak_pulse = max(0.0, self._speak_pulse - 0.05)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2
        theme = THEMES.get(self._theme, THEMES["blue"])
        r, g, b = theme["accent"]

        # Speaking pulse ring
        if self._speak_pulse > 0:
            for ring_i in range(3):
                offset = ring_i * 0.3
                pulse_r = cx * 0.55 + self._speak_pulse * cx * 0.45 * (1 - offset)
                alpha = int(self._speak_pulse * 120 * (1 - offset * 0.5))
                p.setPen(QPen(QColor(r, g, b, alpha), 2))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(QPointF(cx, cy), pulse_r, pulse_r)

        # Rings
        for i in range(self._rings):
            ring_r = cx * (0.25 + i * 0.14)
            alpha = int(clamp(80 - i * 10, 20, 90) * self._glow)
            pen_w = max(1, 3 - i // 2)
            p.setPen(QPen(QColor(r, g, b, alpha), pen_w))
            p.setBrush(Qt.NoBrush)
            a_start = int((self._angle + i * 45) * 16)
            a_span = int((260 - i * 20) * 16)
            rect = QRectF(cx - ring_r, cy - ring_r, ring_r*2, ring_r*2)
            p.drawArc(rect, a_start, a_span)
            p.drawArc(rect, -a_start, -a_span // 2)

        # Core glow
        glow_r = cx * 0.22
        boost = 1.0 + self._speak_pulse * 0.5
        for i in range(5):
            gl_r = glow_r * (1.0 + i * 0.3) * boost
            gl_a = int(clamp((5 - i) * 18 * self._glow * boost, 0, 120))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(r, g, b, gl_a))
            p.drawEllipse(QPointF(cx, cy), gl_r, gl_r)

        # Core center
        p.setBrush(QColor(r, g, b, 220))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(cx, cy), glow_r * 0.65 * boost, glow_r * 0.65 * boost)

        # MYRA text
        p.setPen(QColor(230, 245, 255))
        p.setFont(QFont("Consolas", 9, QFont.Bold))
        status = "SPEAKING" if self._is_speaking else "READY"
        p.drawText(QRectF(cx - 50, cy + glow_r * 1.1 + 10, 100, 20),
                   Qt.AlignCenter, status)
        p.end()


# ─────────────────────────────────────────────────────
# Animated Grid Background
# ─────────────────────────────────────────────────────
class AnimatedGridBackground(QWidget):
    def __init__(self, theme_key="blue"):
        super().__init__()
        self.theme_key = theme_key
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._particles = []
        self._grid_spacing = 40
        self._grid_opacity = 18
        self._t = 0.0
        self._init_particles(18)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._step)
        self._timer.start(50)

    def _init_particles(self, n):
        self._particles = [
            {'x': random.uniform(0, 1), 'y': random.uniform(0, 1),
             'vx': random.uniform(-0.0002, 0.0002), 'vy': random.uniform(-0.0002, 0.0002),
             'r': random.uniform(1, 3), 'a': random.uniform(0.3, 0.8)}
            for _ in range(n)
        ]

    def set_theme(self, t): self.theme_key = t; self.update()
    def set_particles(self, n): self._init_particles(n)
    def set_grid_spacing(self, s): self._grid_spacing = s
    def set_grid_opacity(self, o): self._grid_opacity = o

    def _step(self):
        self._t += 0.02
        w, h = max(self.width(), 1), max(self.height(), 1)
        for p in self._particles:
            p['x'] = (p['x'] + p['vx']) % 1.0
            p['y'] = (p['y'] + p['vy']) % 1.0
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        theme = THEMES.get(self.theme_key, THEMES["blue"])
        r, g, b = theme["accent"]
        br, bg, bb = theme["bg"]

        # Background
        p.fillRect(0, 0, w, h, QColor(br, bg, bb, 255))

        # Grid
        grid_col = QColor(r, g, b, self._grid_opacity)
        p.setPen(QPen(grid_col, 1))
        for x in range(0, w, self._grid_spacing):
            p.drawLine(x, 0, x, h)
        for y in range(0, h, self._grid_spacing):
            p.drawLine(0, y, w, y)

        # Particles
        for pt in self._particles:
            px, py = int(pt['x'] * w), int(pt['y'] * h)
            alpha = int(pt['a'] * 200)
            p.setBrush(QColor(r, g, b, alpha))
            p.setPen(Qt.NoPen)
            pr = pt['r']
            p.drawEllipse(QPointF(px, py), pr, pr)

        p.end()


# ─────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────
class SectionTitle(QLabel):
    def __init__(self, text):
        super().__init__(text.upper())
        self.setStyleSheet(
            "color:#7FC9FF; font-weight:700; font-size:9px; "
            "letter-spacing:1.2px; margin-bottom:3px; margin-top:2px;"
        )


class ProcessListWidget(QFrame):
    def __init__(self):
        super().__init__()
        self.setStyleSheet("""
            QListWidget { background:transparent; border:none; color:#DCECFB; font-size:10px; font-family:Consolas; }
            QListWidget::item { padding:2px; }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.addWidget(SectionTitle("Top Processes"))
        self.list_widget = QListWidget()
        self.uptime_label = QLabel("Uptime: --")
        self.uptime_label.setStyleSheet("color:#8AB0D0; font-size:10px; margin-top:3px;")
        layout.addWidget(self.list_widget, 1)
        layout.addWidget(self.uptime_label)

    def update_data(self, processes, uptime_str):
        self.list_widget.clear()
        for name, pct in processes:
            self.list_widget.addItem(f"{name[:22]:<22} {pct:.1f}%")
        self.uptime_label.setText(uptime_str)


# ─────────────────────────────────────────────────────
# TitleBar
# ─────────────────────────────────────────────────────
class TitleBar(QFrame):
    def __init__(self, title, on_theme, on_console, on_voice, on_settings, parent_window=None):
        super().__init__()
        self.parent_window = parent_window
        self.setFixedHeight(38)
        self.setStyleSheet("QFrame{background:rgba(8,18,32,220); border-bottom:1px solid rgba(60,200,255,60);}")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 8, 0)
        lay.setSpacing(6)

        lbl = QLabel(title)
        lbl.setStyleSheet("color:#3CC8FF; font-family:Consolas; font-size:12px; font-weight:700; letter-spacing:1px;")
        lay.addWidget(lbl)
        lay.addStretch()

        from PySide6.QtGui import QDesktopServices
        from PySide6.QtCore import QUrl as _QUrl

        for tooltip, char, func in [
            ("Cycle Theme", "🎨", on_theme),
            ("Toggle Console", "💬", on_console),
            ("Voice Mode", "🎙️", on_voice),
            ("Settings", "⚙️", on_settings),
        ]:
            btn = QPushButton(char)
            btn.setToolTip(tooltip)
            btn.clicked.connect(func)
            btn.setFixedSize(32, 26)
            btn.setStyleSheet(
                "QPushButton{border-radius:5px;background:rgba(60,140,200,15);font-size:14px;}"
                "QPushButton:hover{background:rgba(60,200,255,30);}"
            )
            lay.addWidget(btn)

        if self.parent_window:
            lay.addSpacing(6)
            for txt, tip, fn, sty in [
                ("─", "Minimize", parent_window.showMinimized, ""),
                ("⬜", "Maximize", self._toggle_max, ""),
                ("✕", "Close", parent_window.close, "background:rgba(255,50,50,50);"),
            ]:
                b = QPushButton(txt)
                b.setToolTip(tip)
                b.setFixedSize(30, 26)
                b.setStyleSheet(
                    f"QPushButton{{border-radius:5px;{sty}font-size:11px;}}"
                    "QPushButton:hover{background:rgba(255,255,255,30);}"
                )
                b.clicked.connect(fn)
                lay.addWidget(b)
                if txt == "⬜":
                    self._max_btn = b

    def _toggle_max(self):
        if self.parent_window.isMaximized():
            self.parent_window.showNormal()
            self._max_btn.setText("⬜")
        else:
            self.parent_window.showMaximized()
            self._max_btn.setText("❐")

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.parent_window:
            self.parent_window._drag_pos = e.globalPosition().toPoint() - self.parent_window.frameGeometry().topLeft()
            e.accept()

    def mouseMoveEvent(self, e):
        if e.buttons() == Qt.LeftButton and self.parent_window and hasattr(self.parent_window, '_drag_pos'):
            self.parent_window.move(e.globalPosition().toPoint() - self.parent_window._drag_pos)
            e.accept()


# ─────────────────────────────────────────────────────
# Settings Dialog
# ─────────────────────────────────────────────────────
class SettingsDialog(QDialog):
    def __init__(self, parent=None, config=None):
        super().__init__(parent)
        self.setWindowTitle("HUD Settings")
        self.setModal(True)
        self.setFixedSize(360, 300)
        self.config = config or {}
        self.setStyleSheet("""
            QDialog { background: rgb(8,14,22); border:1px solid rgba(60,200,255,100); }
            QSpinBox { background:rgb(18,28,44); border:1px solid rgb(60,120,180);
                       border-radius:4px; color:#EAF6FF; font-size:12px; min-height:24px; padding-left:6px; }
            QSpinBox:hover { border-color:rgb(100,220,255); }
            QSlider::groove:horizontal { background:rgb(20,28,40); border:1px solid rgb(60,120,180);
                                         height:6px; border-radius:3px; }
            QSlider::handle:horizontal { background:rgb(60,200,255); width:16px; height:16px;
                                          margin:-6px 0; border-radius:8px; }
            QPushButton { background:rgba(20,40,70,200); border:1px solid rgb(60,200,255);
                          border-radius:5px; padding:6px 14px; color:#EAF6FF; font-weight:bold; }
            QPushButton:hover { background:rgb(40,80,120); }
            QLabel { color:#A0C0E0; font-size:11px; }
        """)

        ml = QVBoxLayout(self)
        ml.setSpacing(8)
        ml.setContentsMargins(14, 14, 14, 14)
        fw = QWidget()
        fl = QFormLayout(fw)
        fl.setRowWrapPolicy(QFormLayout.WrapAllRows)
        fl.setSpacing(6)

        fl.addRow(SectionTitle("ANIMATION"))
        self.spin_speed = QSpinBox(); self.spin_speed.setRange(1, 300); self.spin_speed.setValue(int(self.config.get('speed', 1.0)*10))
        fl.addRow("Speed (x0.1):", self.spin_speed)
        self.spin_glow = QSpinBox(); self.spin_glow.setRange(1, 30); self.spin_glow.setValue(int(self.config.get('glow', 1.0)*10))
        fl.addRow("Glow Intensity:", self.spin_glow)
        self.spin_rings = QSpinBox(); self.spin_rings.setRange(1, 10); self.spin_rings.setValue(self.config.get('rings', 5))
        fl.addRow("Rings:", self.spin_rings)

        fl.addRow(SectionTitle("BACKGROUND"))
        self.spin_particles = QSpinBox(); self.spin_particles.setRange(0, 100); self.spin_particles.setValue(self.config.get('particles', 18))
        fl.addRow("Particles:", self.spin_particles)
        self.slider_opacity = QSlider(Qt.Horizontal); self.slider_opacity.setRange(0, 100); self.slider_opacity.setValue(self.config.get('grid_opacity', 18))
        fl.addRow("Grid Opacity:", self.slider_opacity)

        ml.addWidget(fw)
        ml.addStretch()

        bb = QHBoxLayout()
        bb.addStretch()
        btn_reset = QPushButton("Reset"); btn_reset.clicked.connect(self.reset_defaults)
        btn_ok = QPushButton("Apply"); btn_ok.clicked.connect(self.accept)
        bb.addWidget(btn_reset); bb.addWidget(btn_ok)
        ml.addLayout(bb)

    def get_values(self):
        return {"speed": self.spin_speed.value()/10.0, "glow": self.spin_glow.value()/10.0,
                "rings": self.spin_rings.value(), "particles": self.spin_particles.value(),
                "grid_spacing": 40, "grid_opacity": self.slider_opacity.value()}

    def reset_defaults(self):
        self.spin_speed.setValue(10); self.spin_glow.setValue(10); self.spin_rings.setValue(5)
        self.spin_particles.setValue(18); self.slider_opacity.setValue(18)


# ─────────────────────────────────────────────────────
# Main HUD Window
# ─────────────────────────────────────────────────────
class NovaHUD(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle("MYRA 2.0")
        self.resize(1300, 820)

        self.settings = {"speed": 1.0, "glow": 1.0, "rings": 5,
                         "particles": 18, "grid_spacing": 40, "grid_opacity": 18}
        self.theme_index = 0
        self.theme_key = THEME_ORDER[self.theme_index]
        self.user_name = os.environ.get("USER_NAME", "").strip() or "sir"
        self._is_speaking = False
        self._mic_muted = False      # track muted state
        self.active_tts_threads = set()

        self.setup_ui()
        self.setup_timers_and_threads()
        self.apply_settings(self.settings)
        self.append_console(f"[MYRA 2.0] Systems online. Welcome back, {self.user_name}.")

    # ── UI Setup ──
    def setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        # Title bar
        title = TitleBar(
            "MYRA 2.0  ·  NEURAL INTERFACE",
            self.cycle_theme, self.toggle_console,
            self.fake_voice, self.open_settings, self
        )
        root.addWidget(title)

        # Animated background
        self.bg_widget = AnimatedGridBackground(self.theme_key)
        self.bg_widget.setParent(central)
        self.bg_widget.lower()

        # Body grid
        body = QGridLayout()
        body.setSpacing(8)
        root.addLayout(body, 1)

        # ── Left Panel ──
        left = QFrame()
        left.setStyleSheet("QFrame{background:rgba(8,14,24,210);border-radius:10px;}")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(8, 8, 8, 8)
        ll.setSpacing(6)
        ll.addWidget(SectionTitle("System Metrics"))
        self.cpu_util = NeonBar("CPU", 'cyan'); ll.addWidget(self.cpu_util)
        self.cpu_temp = NeonBar("TEMP", 'amber'); ll.addWidget(self.cpu_temp)
        self.battery  = NeonBar("BATTERY", 'green'); ll.addWidget(self.battery)
        self.process_list = ProcessListWidget(); ll.addWidget(self.process_list, 1)
        body.addWidget(left, 0, 0, 2, 1)

        # ── Center Panel ──
        center = QFrame()
        center.setStyleSheet("QFrame{background:rgba(8,14,24,180);border-radius:10px;}")
        cl = QVBoxLayout(center)
        cl.setContentsMargins(10, 10, 10, 10)
        cl.setSpacing(8)

        # Energy Core
        self.energy = EnergyCore()
        cl.addWidget(self.energy, 3)

        # ── Sound Wave + Mic Button row ──
        wave_row = QHBoxLayout()
        wave_row.setSpacing(8)

        self.sound_wave = SoundWaveWidget(bar_count=32, color=(60, 200, 255))
        wave_row.addWidget(self.sound_wave, 1)

        # Mic button
        self.mic_btn = MicButton()
        self.mic_btn.mic_toggled.connect(self._on_mic_toggled)
        wave_row.addWidget(self.mic_btn, 0, Qt.AlignVCenter)

        cl.addLayout(wave_row)

        # Status label below wave
        self.status_label = QLabel("● IDLE")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setStyleSheet(
            "color:#3CC8FF; font-family:Consolas; font-size:11px; "
            "font-weight:bold; letter-spacing:1.5px;"
        )
        cl.addWidget(self.status_label)

        body.addWidget(center, 0, 1, 2, 1)

        # ── Right Top Panel ──
        right_top = QFrame()
        right_top.setStyleSheet("QFrame{background:rgba(8,14,24,210);border-radius:10px;}")
        rtl = QVBoxLayout(right_top)
        rtl.setContentsMargins(8, 8, 8, 8)
        rtl.setSpacing(6)
        rtl.addWidget(SectionTitle("Storage & Network"))
        self.mem  = NeonBar("MEMORY", 'pink'); rtl.addWidget(self.mem)
        self.disk = NeonBar("DISK", 'green');  rtl.addWidget(self.disk)

        net_row = QHBoxLayout()
        self.net_up = QLabel("↑ 0.0 MB/s")
        self.net_dn = QLabel("↓ 0.0 MB/s")
        for lbl in (self.net_up, self.net_dn):
            lbl.setStyleSheet("color:#8AB0D0; font-size:10px; font-family:Consolas;")
        net_row.addWidget(self.net_up); net_row.addWidget(self.net_dn)
        rtl.addLayout(net_row)

        self.clockLbl = QLabel("--:--:--")
        self.clockLbl.setStyleSheet(
            "font-size:28px; font-family:Consolas; font-weight:bold; color:#EAF6FF; letter-spacing:2px;"
        )
        self.clockLbl.setAlignment(Qt.AlignRight)
        rtl.addWidget(self.clockLbl)

        self.console = QTextEdit()
        self.console.setReadOnly(True)
        self.console.setFixedHeight(180)
        self.console.setStyleSheet(
            "QTextEdit{background:rgba(4,10,20,180);color:#7FC9FF;border:none;"
            "font-family:Consolas;font-size:10px;border-radius:6px;}"
        )
        self.console.hide()
        rtl.addWidget(self.console)

        body.addWidget(right_top, 0, 2, 1, 1)

        # ── Right Bottom Panel ──
        right_bot = QFrame()
        right_bot.setStyleSheet("QFrame{background:rgba(8,14,24,210);border-radius:10px;}")
        rbl = QVBoxLayout(right_bot)
        rbl.setContentsMargins(8, 8, 8, 8)
        rbl.setSpacing(5)
        rbl.addWidget(SectionTitle("Actions"))

        btn_style = (
            "QPushButton{background:rgba(20,50,90,180);border:1px solid rgba(60,200,255,80);"
            "border-radius:6px;color:#C8E8FF;font-size:11px;font-family:Consolas;}"
            "QPushButton:hover{background:rgba(40,100,160,200);border-color:rgba(60,200,255,180);}"
            "QPushButton:pressed{background:rgba(60,200,255,60);}"
        )

        self.btn_cam_toggle  = QPushButton("▶ Start Camera")
        self.btn_snapshot    = QPushButton("📷 Snapshot")
        self.btn_screenshot  = QPushButton("🖥️ HUD Screenshot")
        self.btn_console_vis = QPushButton("💬 Toggle Console")

        self.btn_cam_toggle.clicked.connect(self.toggle_camera)
        self.btn_snapshot.clicked.connect(self.camera_snapshot)
        self.btn_screenshot.clicked.connect(self.save_screenshot)
        self.btn_console_vis.clicked.connect(self.toggle_console)

        for btn in (self.btn_cam_toggle, self.btn_snapshot,
                    self.btn_screenshot, self.btn_console_vis):
            btn.setFixedHeight(32)
            btn.setStyleSheet(btn_style)
            rbl.addWidget(btn)

        # Camera placeholder
        self.camera_label = QLabel("Camera: Offline")
        self.camera_label.setAlignment(Qt.AlignCenter)
        self.camera_label.setMinimumHeight(100)
        self.camera_label.setStyleSheet("color:#446688; font-size:11px; border:1px dashed rgba(60,200,255,30); border-radius:6px;")
        rbl.addWidget(self.camera_label, 1)

        body.addWidget(right_bot, 1, 2, 1, 1)

        # Column/row weights
        body.setColumnStretch(0, 1)
        body.setColumnStretch(1, 2)
        body.setColumnStretch(2, 1)
        body.setRowStretch(0, 2)
        body.setRowStretch(1, 1)

    # ── Timers & Threads ──
    def setup_timers_and_threads(self):
        self.anim_timer = QTimer(self)
        self.anim_timer.timeout.connect(self.energy.animate_step)
        self.anim_timer.start(16)   # 60 fps

        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(self._tick)
        self.clock_timer.start(1000)

        self.thread = QThread()
        self.worker = SystemWorker()
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.stats_updated.connect(self._update_stats)
        self.worker.network_updated.connect(self._update_net)
        self.worker.processes_updated.connect(self.process_list.update_data)
        self.thread.start()

        # Camera worker
        self._cam_capture = None
        self._cam_timer = QTimer(self)
        self._cam_timer.timeout.connect(self._cam_frame)

        # ── Speaking state file watcher ──────────────────────────────
        # Polls speaking_state.txt every 120ms to sync animation with agent.py
        self._last_speaking_state = None
        self._speaking_state_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "speaking_state.txt")
        self._state_watcher = QTimer(self)
        self._state_watcher.timeout.connect(self._poll_speaking_state)
        self._state_watcher.start(120)   # check every 120ms

    def _tick(self):
        self.clockLbl.setText(datetime.now().strftime("%H:%M:%S"))

    def _poll_speaking_state(self):
        """Reads speaking_state.txt written by agent.py and updates animation."""
        try:
            if not os.path.exists(self._speaking_state_file):
                return
            # Check file modification time — only reread if changed
            mtime = os.path.getmtime(self._speaking_state_file)
            if not hasattr(self, '_last_mtime'):
                self._last_mtime = 0
            if mtime <= self._last_mtime:
                return
            self._last_mtime = mtime

            with open(self._speaking_state_file, "r") as f:
                state = f.read().strip().upper()
            if state == self._last_speaking_state:
                return
            self._last_speaking_state = state
            if state == "SPEAKING":
                self.set_speaking(True)
            else:
                self.set_speaking(False)
        except Exception:
            pass

    def _update_stats(self, s):
        self.cpu_util.setValue(s['cpu'])
        self.cpu_temp.setValue(s['temp'])
        self.battery.setValue(s['batt'])
        self.mem.setValue(s['mem'])
        self.disk.setValue(s['disk'])

    def _update_net(self, n):
        self.net_up.setText(f"↑ {n['up']:.2f} MB/s")
        self.net_dn.setText(f"↓ {n['dn']:.2f} MB/s")

    # ── Speaking State ──
    def set_speaking(self, speaking: bool):
        """Call this when AI starts/stops speaking."""
        self._is_speaking = speaking
        self.energy.set_speaking(speaking)
        self.sound_wave.set_speaking(speaking)
        theme = THEMES.get(self.theme_key, THEMES["blue"])
        r, g, b = theme["accent"]
        self.sound_wave.set_color(r, g, b)

        if speaking:
            self.status_label.setText("◉ SPEAKING")
            self.status_label.setStyleSheet(
                "color:#3CFFA0; font-family:Consolas; font-size:11px; "
                "font-weight:bold; letter-spacing:1.5px;"
            )
            self.energy.set_speed(self.settings['speed'] * 2.2)
            self.energy.set_glow(2.0)
        else:
            self.status_label.setText("● IDLE")
            self.status_label.setStyleSheet(
                "color:#3CC8FF; font-family:Consolas; font-size:11px; "
                "font-weight:bold; letter-spacing:1.5px;"
            )
            self.energy.set_speed(self.settings['speed'])
            self.energy.set_glow(self.settings['glow'])

    # ── Mic Toggle ──
    def _on_mic_toggled(self, is_on: bool):
        self._mic_muted = not is_on
        self.sound_wave.set_mic_active(is_on)
        if is_on:
            self.append_console("[MYRA 2.0] Microphone ENABLED")
            self.status_label.setText("● LISTENING")
        else:
            self.append_console("[MYRA 2.0] Microphone MUTED")
            self.status_label.setText("✕ MIC OFF")

        # Write mic state to a file so agent.py can read it
        try:
            mic_state_file = os.path.join(os.path.dirname(__file__), "mic_state.txt")
            with open(mic_state_file, "w") as f:
                f.write("ON" if is_on else "OFF")
        except:
            pass

    # ── Controls ──
    def apply_settings(self, s):
        self.settings = s
        self.energy.set_speed(s['speed'])
        self.energy.set_glow(s['glow'])
        self.energy.set_rings(s['rings'])
        self.bg_widget.set_particles(s['particles'])
        self.bg_widget.set_grid_spacing(s['grid_spacing'])
        self.bg_widget.set_grid_opacity(s['grid_opacity'])

    def open_settings(self):
        dlg = SettingsDialog(self, config=self.settings)
        if dlg.exec():
            self.apply_settings(dlg.get_values())
            self.append_console("[MYRA 2.0] Settings applied.")

    def cycle_theme(self):
        self.theme_index = (self.theme_index + 1) % len(THEME_ORDER)
        self.theme_key = THEME_ORDER[self.theme_index]
        self.energy.set_theme(self.theme_key)
        self.bg_widget.set_theme(self.theme_key)
        theme = THEMES[self.theme_key]
        r, g, b = theme["accent"]
        self.sound_wave.set_color(r, g, b)
        self.append_console(f"[MYRA 2.0] Theme → {self.theme_key.upper()}")

    def toggle_console(self):
        self.console.setVisible(not self.console.isVisible())

    def fake_voice(self):
        """Demo: show speaking animation for 2.5s"""
        self.set_speaking(True)
        QTimer.singleShot(2500, lambda: self.set_speaking(False))
        self.append_console("[MYRA 2.0] Voice mode test...")

    def append_console(self, text):
        ts = datetime.now().strftime('%H:%M:%S')
        self.console.append(f"[{ts}] {text}")
        # Also handle speaking animation trigger
        if "speaking" in text.lower() or "reply" in text.lower():
            self.set_speaking(True)
        elif "idle" in text.lower() or "done" in text.lower():
            self.set_speaking(False)

    # ── Camera ──
    def toggle_camera(self):
        global cv2
        if cv2 is None:
            try:
                import cv2 as _cv2; cv2 = _cv2
            except:
                QMessageBox.warning(self, "Camera", "opencv-python not installed.")
                return

        if self._cam_timer.isActive():
            self._cam_timer.stop()
            if self._cam_capture:
                self._cam_capture.release()
                self._cam_capture = None
            self.camera_label.setText("Camera: Offline")
            self.btn_cam_toggle.setText("▶ Start Camera")
        else:
            self._cam_capture = cv2.VideoCapture(0)
            if self._cam_capture.isOpened():
                self._cam_timer.start(33)
                self.btn_cam_toggle.setText("■ Stop Camera")
            else:
                self._cam_capture = None
                QMessageBox.warning(self, "Camera", "Could not open camera.")

    def _cam_frame(self):
        if not self._cam_capture:
            return
        ret, frame = self._cam_capture.read()
        if not ret:
            return
        frame = cv2.resize(frame, (280, 180))
        h, w, ch = frame.shape
        img = QImage(frame.data, w, h, ch * w, QImage.Format_BGR888)
        self.camera_label.setPixmap(QPixmap.fromImage(img))

    def camera_snapshot(self):
        if not self._cam_capture:
            QMessageBox.information(self, "Snapshot", "Camera not running.")
            return
        ret, frame = self._cam_capture.read()
        if ret:
            path, _ = QFileDialog.getSaveFileName(self, "Save", f"snap_{safe_now_str()}.png", "PNG (*.png)")
            if path:
                cv2.imwrite(path, frame)
                self.append_console(f"[MYRA 2.0] Snapshot saved.")

    def save_screenshot(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save HUD", f"hud_{safe_now_str()}.png", "PNG (*.png)")
        if path:
            self.grab().save(path)
            self.append_console("[MYRA 2.0] Screenshot saved.")

    # ── TTS / Audio ──
    def speak(self, text: str):
        """External call: make MYRA speak text and show animation."""
        self.set_speaking(True)
        if edge_tts:
            self._speak_edge(text)
        elif pyttsx3:
            threading.Thread(target=self._speak_pyttsx3, args=(text,), daemon=True).start()
        else:
            QTimer.singleShot(len(text) * 60, lambda: self.set_speaking(False))

    def _speak_edge(self, text):
        t = TTSThread(text)
        self.active_tts_threads.add(t)
        t.audio_ready.connect(self._play_audio)
        t.failure.connect(lambda e: (self.set_speaking(False), print(f"TTS err: {e}")))
        t.finished.connect(lambda: self.active_tts_threads.discard(t))
        t.start()

    def _play_audio(self, path):
        if not path:
            self.set_speaking(False)
            return
        if not hasattr(self, 'media_player'):
            self.media_player = QMediaPlayer()
            self.audio_output = QAudioOutput()
            self.media_player.setAudioOutput(self.audio_output)
            self.audio_output.setVolume(1.0)
            self.media_player.playbackStateChanged.connect(self._on_playback_changed)
        self.media_player.setSource(QUrl.fromLocalFile(path))
        self.media_player.play()

    def _on_playback_changed(self, state):
        if state == QMediaPlayer.StoppedState:
            self.set_speaking(False)

    def _speak_pyttsx3(self, text):
        try:
            eng = pyttsx3.init()
            eng.say(text)
            eng.runAndWait()
        except:
            pass
        finally:
            self.set_speaking(False)

    # ── Resize / Close ──
    def resizeEvent(self, event):
        self.bg_widget.setGeometry(self.centralWidget().rect())
        super().resizeEvent(event)

    def closeEvent(self, event):
        self._cam_timer.stop()
        if self._cam_capture:
            self._cam_capture.release()
        self.worker.stop()
        self.thread.quit()
        if not self.thread.wait(2000):
            self.thread.terminate()
        for t in list(self.active_tts_threads):
            if t.isRunning():
                t.quit(); t.wait(400)
        super().closeEvent(event)


# ─────────────────────────────────────────────────────
# Entry Points
# ─────────────────────────────────────────────────────
def exception_hook(exctype, value, tb):
    print("CRITICAL GUI ERROR:")
    sys.__excepthook__(exctype, value, tb)
    logger.error("Uncaught exception", exc_info=(exctype, value, tb))


def run_gui():
    main()


def main():
    sys.excepthook = exception_hook
    try:
        app = QApplication.instance() or QApplication(sys.argv)
        app.setQuitOnLastWindowClosed(False)
        hud = NovaHUD()
        hud.show()
        logger.info("MYRA 2.0 GUI started successfully")
        sys.exit(app.exec())
    except Exception as e:
        logger.error(f"GUI error: {e}", exc_info=True)
        print(f"GUI Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"GUI Error: {e}")
        sys.exit(1)
