# myra_setup.py
# ═══════════════════════════════════════════════════════════════════════════
# MYRA 2.0 — First-Run Setup UI
# Shows on first launch (or if config missing).
# Collects: User Name, Google Gemini API Key, and other optional keys.
# Saves to %APPDATA%\MYRA\config.env  (persists across runs)
# After saving, launches the main agent + GUI automatically.
# ═══════════════════════════════════════════════════════════════════════════

import sys
import os
import subprocess
import json
import re
from pathlib import Path

# ── Qt imports ────────────────────────────────────────────────────────────────
from PySide6.QtCore    import Qt, QTimer, QThread, Signal, QPropertyAnimation, QEasingCurve, QRect
from PySide6.QtGui     import (QColor, QPainter, QLinearGradient, QFont,
                                QPixmap, QPainterPath, QPen, QBrush, QIcon)
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QLineEdit, QFrame, QGraphicsOpacityEffect,
    QStackedWidget, QScrollArea, QMessageBox, QCheckBox,
)

# ── Config path ───────────────────────────────────────────────────────────────
APP_NAME    = "MYRA"
APPDATA_DIR = Path(os.environ.get("APPDATA", Path.home())) / APP_NAME
CONFIG_FILE = APPDATA_DIR / "config.env"
FLAG_FILE   = APPDATA_DIR / "setup_done.flag"


def load_existing_config() -> dict:
    cfg = {}
    if CONFIG_FILE.exists():
        for line in CONFIG_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                cfg[k.strip()] = v.strip().strip("'\"")
    return cfg


def save_config(data: dict):
    APPDATA_DIR.mkdir(parents=True, exist_ok=True)
    lines = [f"# MYRA Configuration — auto-generated\n"]
    for k, v in data.items():
        lines.append(f"{k}={v}\n")
    CONFIG_FILE.write_text("".join(lines), encoding="utf-8")


# ══════════════════════════════════════════════════════════════════════════════
# Animated background widget
# ══════════════════════════════════════════════════════════════════════════════

class AnimatedBg(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._t = 0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(50)

    def _tick(self):
        self._t = (self._t + 1) % 360
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()

        # Deep dark background
        p.fillRect(0, 0, w, h, QColor(4, 8, 18))

        # Subtle gradient overlay
        grad = QLinearGradient(0, 0, w, h)
        grad.setColorAt(0, QColor(0, 30, 60, 80))
        grad.setColorAt(1, QColor(0, 10, 30, 40))
        p.fillRect(0, 0, w, h, grad)

        # Animated glow circles
        import math
        p.setPen(Qt.NoPen)
        for i, (cx_ratio, cy_ratio, radius, base_alpha) in enumerate([
            (0.15, 0.2,  180, 18),
            (0.85, 0.8,  220, 14),
            (0.5,  0.5,  140, 10),
        ]):
            phase = self._t + i * 120
            alpha = int(base_alpha + 8 * math.sin(math.radians(phase)))
            cx = int(cx_ratio * w)
            cy = int(cy_ratio * h)
            grad2 = QLinearGradient(cx - radius, cy - radius, cx + radius, cy + radius)
            grad2.setColorAt(0, QColor(40, 160, 255, alpha))
            grad2.setColorAt(1, QColor(0,   80, 200,  0))
            p.setBrush(grad2)
            p.drawEllipse(cx - radius, cy - radius, radius * 2, radius * 2)

        # Scan line effect
        pen = QPen(QColor(40, 160, 255, 6))
        pen.setWidth(1)
        p.setPen(pen)
        for y in range(0, h, 4):
            p.drawLine(0, y, w, y)

        p.end()


# ══════════════════════════════════════════════════════════════════════════════
# Styled Input Field
# ══════════════════════════════════════════════════════════════════════════════

class StyledInput(QLineEdit):
    def __init__(self, placeholder="", password=False, parent=None):
        super().__init__(parent)
        self.setPlaceholderText(placeholder)
        if password:
            self.setEchoMode(QLineEdit.Password)
        self.setStyleSheet("""
            QLineEdit {
                background: rgba(10, 25, 50, 180);
                border: 1.5px solid rgba(40, 160, 255, 80);
                border-radius: 10px;
                color: #e8f4ff;
                padding: 10px 16px;
                font-size: 14px;
                font-family: 'Segoe UI', sans-serif;
                selection-background-color: rgba(40,160,255,120);
            }
            QLineEdit:focus {
                border: 1.5px solid rgba(40, 160, 255, 220);
                background: rgba(10, 30, 65, 200);
            }
            QLineEdit:hover {
                border: 1.5px solid rgba(40, 160, 255, 140);
            }
        """)
        self.setMinimumHeight(44)


class FieldLabel(QLabel):
    def __init__(self, text, required=True, parent=None):
        super().__init__(parent)
        req = ' <span style="color:#ff6b6b;">*</span>' if required else \
              ' <span style="color:#888;">(optional)</span>'
        self.setText(f'<span style="color:#90caf9;font-weight:600;">{text}</span>{req}')
        self.setTextFormat(Qt.RichText)
        self.setStyleSheet("font-size:13px; margin-bottom:2px;")


# ══════════════════════════════════════════════════════════════════════════════
# Page 1: Welcome
# ══════════════════════════════════════════════════════════════════════════════

class WelcomePage(QWidget):
    next_clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TranslucentBackground)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(60, 50, 60, 40)
        lay.setSpacing(0)

        # Logo area
        logo_lbl = QLabel("⬡")
        logo_lbl.setAlignment(Qt.AlignCenter)
        logo_lbl.setStyleSheet("""
            font-size: 72px;
            color: qlineargradient(x1:0,y1:0,x2:1,y2:1,
                stop:0 #40c8ff, stop:1 #0066cc);
        """)
        lay.addWidget(logo_lbl)
        lay.addSpacing(12)

        title = QLabel("MYRA 2.0")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("""
            font-size: 42px;
            font-weight: 700;
            color: #e8f4ff;
            letter-spacing: 8px;
            font-family: 'Segoe UI', sans-serif;
        """)
        lay.addWidget(title)

        sub = QLabel("AI Personal Assistant")
        sub.setAlignment(Qt.AlignCenter)
        sub.setStyleSheet("font-size:16px; color:#5090c0; letter-spacing:3px;")
        lay.addWidget(sub)

        lay.addSpacing(30)

        # Feature pills
        features = [
            "🎙️  Voice Control",  "🖥️  Screen Reader",
            "🤖  Gemini AI",      "⚡  Instant Response",
            "📊  Excel & PPT",    "🌐  Google Search",
        ]
        grid_frame = QFrame()
        grid_frame.setAttribute(Qt.WA_TranslucentBackground)
        grid = QHBoxLayout(grid_frame)
        grid.setSpacing(10)

        # Two rows
        col1 = QVBoxLayout(); col1.setSpacing(8)
        col2 = QVBoxLayout(); col2.setSpacing(8)
        for i, feat in enumerate(features):
            pill = QLabel(feat)
            pill.setAlignment(Qt.AlignCenter)
            pill.setStyleSheet("""
                background: rgba(40,160,255,20);
                border: 1px solid rgba(40,160,255,60);
                border-radius: 20px;
                color: #90caf9;
                padding: 6px 16px;
                font-size: 13px;
            """)
            (col1 if i % 2 == 0 else col2).addWidget(pill)
        grid.addLayout(col1)
        grid.addLayout(col2)
        lay.addWidget(grid_frame)

        lay.addStretch()

        desc = QLabel(
            "Yeh ek powerful AI assistant hai jo aapke PC ko "
            "voice commands se control karta hai.\n"
            "Setup mein sirf 1 minute lagega."
        )
        desc.setAlignment(Qt.AlignCenter)
        desc.setWordWrap(True)
        desc.setStyleSheet("color:#6080a0; font-size:13px; line-height:1.5;")
        lay.addWidget(desc)
        lay.addSpacing(24)

        btn = self._make_btn("Get Started  →", self.next_clicked.emit)
        lay.addWidget(btn)

    def _make_btn(self, text, slot):
        btn = QPushButton(text)
        btn.clicked.connect(slot)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setMinimumHeight(50)
        btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 #1a6fc4, stop:1 #0d4a8a);
                border: 1px solid rgba(40,160,255,150);
                border-radius: 12px;
                color: white;
                font-size: 16px;
                font-weight: 600;
                letter-spacing: 1px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 #2080d8, stop:1 #1060aa);
                border: 1px solid rgba(80,180,255,200);
            }
            QPushButton:pressed { background: #0d4a8a; }
        """)
        return btn


# ══════════════════════════════════════════════════════════════════════════════
# Page 2: Configuration
# ══════════════════════════════════════════════════════════════════════════════

class ConfigPage(QWidget):
    finish_clicked = Signal(dict)
    back_clicked   = Signal()

    def __init__(self, existing: dict, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TranslucentBackground)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        # Scrollable form
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { border:none; background:transparent; }")
        outer.addWidget(scroll)

        container = QWidget()
        container.setAttribute(Qt.WA_TranslucentBackground)
        scroll.setWidget(container)

        lay = QVBoxLayout(container)
        lay.setContentsMargins(50, 30, 50, 10)
        lay.setSpacing(14)

        # Header
        hdr = QLabel("⚙  Configuration")
        hdr.setStyleSheet("font-size:26px;font-weight:700;color:#e8f4ff;letter-spacing:2px;")
        lay.addWidget(hdr)

        sub = QLabel("Apni details bharein — yeh sirf aapke PC pe save hogi.")
        sub.setStyleSheet("color:#5080a0;font-size:13px;")
        lay.addWidget(sub)

        self._add_divider(lay)

        # ── Section 1: Identity ──────────────────────────────────────────
        self._section(lay, "👤  Your Identity")

        lay.addWidget(FieldLabel("Aapka Naam (AI isse aapko bulayegi)", required=True))
        self.name_input = StyledInput("e.g. Vikash, Rahul, Priya...")
        self.name_input.setText(existing.get("USER_NAME", ""))
        lay.addWidget(self.name_input)

        # ── Section 2: Required API Keys ─────────────────────────────────
        self._add_divider(lay)
        self._section(lay, "🔑  API Keys  (Required)")

        # Google Gemini
        lay.addWidget(FieldLabel("Google Gemini API Key", required=True))
        self.gemini_input = StyledInput("AIza...", password=True)
        self.gemini_input.setText(existing.get("GOOGLE_API_KEY", ""))
        lay.addWidget(self.gemini_input)
        self._hint(lay, "Get it free from: console.cloud.google.com → AI Studio")

        # LiveKit
        lay.addWidget(FieldLabel("LiveKit URL", required=True))
        self.lk_url = StyledInput("wss://your-app.livekit.cloud")
        self.lk_url.setText(existing.get("LIVEKIT_URL", ""))
        lay.addWidget(self.lk_url)

        lay.addWidget(FieldLabel("LiveKit API Key", required=True))
        self.lk_key = StyledInput("API...")
        self.lk_key.setText(existing.get("LIVEKIT_API_KEY", ""))
        lay.addWidget(self.lk_key)

        lay.addWidget(FieldLabel("LiveKit API Secret", required=True))
        self.lk_sec = StyledInput("Secret...", password=True)
        self.lk_sec.setText(existing.get("LIVEKIT_API_SECRET", ""))
        lay.addWidget(self.lk_sec)

        # ── Section 3: Optional Keys ─────────────────────────────────────
        self._add_divider(lay)
        self._section(lay, "🔧  Optional Features")

        lay.addWidget(FieldLabel("OpenWeather API Key", required=False))
        self.weather_input = StyledInput("For weather commands...")
        self.weather_input.setText(existing.get("OPENWEATHER_API_KEY", ""))
        lay.addWidget(self.weather_input)

        lay.addWidget(FieldLabel("Google Search API Key", required=False))
        self.gsearch_input = StyledInput("For web search...")
        self.gsearch_input.setText(existing.get("GOOGLE_SEARCH_API_KEY", ""))
        lay.addWidget(self.gsearch_input)

        lay.addWidget(FieldLabel("Google Search Engine ID", required=False))
        self.gse_input = StyledInput("Search Engine ID...")
        self.gse_input.setText(existing.get("SEARCH_ENGINE_ID", ""))
        lay.addWidget(self.gse_input)

        lay.addWidget(FieldLabel("Mem0 API Key", required=False))
        self.mem0_input = StyledInput("For persistent memory...")
        self.mem0_input.setText(existing.get("MEM0_API_KEY", ""))
        lay.addWidget(self.mem0_input)

        lay.addSpacing(20)

        # ── Buttons ──────────────────────────────────────────────────────
        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)

        back_btn = QPushButton("← Back")
        back_btn.clicked.connect(self.back_clicked.emit)
        back_btn.setCursor(Qt.PointingHandCursor)
        back_btn.setMinimumHeight(46)
        back_btn.setStyleSheet("""
            QPushButton {
                background: rgba(20,40,80,180);
                border: 1px solid rgba(40,160,255,80);
                border-radius: 10px;
                color: #5090c0;
                font-size: 14px;
            }
            QPushButton:hover { border-color: rgba(40,160,255,160); color:#90caf9; }
        """)

        launch_btn = QPushButton("🚀  Launch MYRA")
        launch_btn.clicked.connect(self._on_finish)
        launch_btn.setCursor(Qt.PointingHandCursor)
        launch_btn.setMinimumHeight(46)
        launch_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 #1a6fc4, stop:1 #0d4a8a);
                border: 1px solid rgba(40,160,255,150);
                border-radius: 10px;
                color: white;
                font-size: 15px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 #2080d8, stop:1 #1060aa);
            }
        """)

        btn_row.addWidget(back_btn)
        btn_row.addWidget(launch_btn, 2)
        lay.addLayout(btn_row)
        lay.addSpacing(20)

    def _section(self, lay, text):
        lbl = QLabel(text)
        lbl.setStyleSheet("font-size:15px;font-weight:700;color:#40c8ff;margin-top:4px;")
        lay.addWidget(lbl)

    def _hint(self, lay, text):
        lbl = QLabel(f"ℹ  {text}")
        lbl.setStyleSheet("font-size:11px;color:#3a6080;margin-top:-8px;")
        lay.addWidget(lbl)

    def _add_divider(self, lay):
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet("background:rgba(40,160,255,30);max-height:1px;margin:8px 0;")
        lay.addWidget(line)

    def _on_finish(self):
        name   = self.name_input.text().strip()
        gemini = self.gemini_input.text().strip()
        lk_url = self.lk_url.text().strip()
        lk_key = self.lk_key.text().strip()
        lk_sec = self.lk_sec.text().strip()

        errors = []
        if not name:
            errors.append("• Aapka naam zaroori hai.")
        if not gemini or not gemini.startswith("AIza"):
            errors.append("• Valid Gemini API key chahiye (AIza se shuru honi chahiye).")
        if not lk_url or not lk_url.startswith("wss://"):
            errors.append("• Valid LiveKit URL chahiye (wss:// se shuru honi chahiye).")
        if not lk_key:
            errors.append("• LiveKit API Key zaroori hai.")
        if not lk_sec:
            errors.append("• LiveKit API Secret zaroori hai.")

        if errors:
            msg = QMessageBox(self)
            msg.setWindowTitle("Missing Information")
            msg.setText("Kuch zaroori fields khali hain:\n\n" + "\n".join(errors))
            msg.setIcon(QMessageBox.Warning)
            msg.setStyleSheet("""
                QMessageBox { background:#0a1428; color:#e8f4ff; }
                QLabel { color:#e8f4ff; }
                QPushButton { background:#1a4a8a; color:white; border-radius:6px;
                              padding:6px 20px; }
            """)
            msg.exec()
            return

        data = {
            "USER_NAME":            name,
            "GOOGLE_API_KEY":       gemini,
            "LIVEKIT_URL":          lk_url,
            "LIVEKIT_API_KEY":      lk_key,
            "LIVEKIT_API_SECRET":   lk_sec,
            "OPENWEATHER_API_KEY":  self.weather_input.text().strip(),
            "GOOGLE_SEARCH_API_KEY":self.gsearch_input.text().strip(),
            "SEARCH_ENGINE_ID":     self.gse_input.text().strip(),
            "MEM0_API_KEY":         self.mem0_input.text().strip(),
            "JARVIS_VOICE":         "Aoede",
            "JARVIS_PERSONA":       "female",
        }
        self.finish_clicked.emit(data)


# ══════════════════════════════════════════════════════════════════════════════
# Page 3: Launching
# ══════════════════════════════════════════════════════════════════════════════

class LaunchingPage(QWidget):
    def __init__(self, user_name="", parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self._user_name = user_name
        self._dots = 0

        lay = QVBoxLayout(self)
        lay.setContentsMargins(60, 60, 60, 60)
        lay.setAlignment(Qt.AlignCenter)
        lay.setSpacing(16)

        icon = QLabel("⬡")
        icon.setAlignment(Qt.AlignCenter)
        icon.setStyleSheet("font-size:64px;color:#40c8ff;")
        lay.addWidget(icon)

        self.status_lbl = QLabel("Initializing MYRA…")
        self.status_lbl.setAlignment(Qt.AlignCenter)
        self.status_lbl.setStyleSheet("font-size:20px;color:#e8f4ff;font-weight:600;")
        lay.addWidget(self.status_lbl)

        self.detail_lbl = QLabel("Loading modules…")
        self.detail_lbl.setAlignment(Qt.AlignCenter)
        self.detail_lbl.setStyleSheet("font-size:13px;color:#5090c0;")
        lay.addWidget(self.detail_lbl)

        # Progress bar (fake animated)
        self.prog_frame = QFrame()
        self.prog_frame.setFixedHeight(6)
        self.prog_frame.setStyleSheet("""
            background: rgba(40,160,255,30);
            border-radius: 3px;
        """)
        self._prog_inner = QFrame(self.prog_frame)
        self._prog_inner.setGeometry(0, 0, 0, 6)
        self._prog_inner.setStyleSheet("background:#40c8ff;border-radius:3px;")
        lay.addWidget(self.prog_frame)

        self._prog_val = 0
        self._prog_timer = QTimer(self)
        self._prog_timer.timeout.connect(self._tick_prog)
        self._prog_timer.start(80)

        self._dot_timer = QTimer(self)
        self._dot_timer.timeout.connect(self._tick_dots)
        self._dot_timer.start(500)

    def set_detail(self, text: str):
        self.detail_lbl.setText(text)

    def _tick_prog(self):
        if self._prog_val < 90:
            self._prog_val += 1
            w = int(self.prog_frame.width() * self._prog_val / 100)
            self._prog_inner.setFixedWidth(max(0, w))

    def finish_progress(self):
        self._prog_val = 100
        w = self.prog_frame.width()
        self._prog_inner.setFixedWidth(w)
        self.status_lbl.setText(f"Welcome, {self._user_name}! 🎉")
        self.detail_lbl.setText("MYRA is ready. Opening interface…")

    def _tick_dots(self):
        self._dots = (self._dots + 1) % 4
        dots = "." * self._dots
        if self._prog_val < 90:
            self.status_lbl.setText(f"Initializing MYRA{dots}")


# ══════════════════════════════════════════════════════════════════════════════
# Main Setup Window
# ══════════════════════════════════════════════════════════════════════════════

class SetupWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("MYRA 2.0 — Setup")
        self.setFixedSize(640, 680)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
        self.setAttribute(Qt.WA_TranslucentBackground)

        # Drag support
        self._drag_pos = None

        # Existing config
        self._existing = load_existing_config()

        # Animated background (full window)
        self._bg = AnimatedBg(self)
        self._bg.setGeometry(0, 0, 640, 680)

        # Card frame on top
        self._card = QFrame(self)
        self._card.setGeometry(20, 20, 600, 640)
        self._card.setStyleSheet("""
            QFrame {
                background: rgba(6, 14, 30, 210);
                border: 1px solid rgba(40,160,255,60);
                border-radius: 20px;
            }
        """)

        # Close + minimize buttons (top-right)
        close_btn = QPushButton("✕", self._card)
        close_btn.setGeometry(556, 12, 32, 32)
        close_btn.clicked.connect(self.close)
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setStyleSheet("""
            QPushButton { background:rgba(255,60,60,80); border-radius:16px;
                          color:#ff9090; font-size:13px; border:none; }
            QPushButton:hover { background:rgba(255,60,60,160); }
        """)

        min_btn = QPushButton("−", self._card)
        min_btn.setGeometry(516, 12, 32, 32)
        min_btn.clicked.connect(self.showMinimized)
        min_btn.setCursor(Qt.PointingHandCursor)
        min_btn.setStyleSheet("""
            QPushButton { background:rgba(255,200,40,60); border-radius:16px;
                          color:#ffd080; font-size:16px; border:none; }
            QPushButton:hover { background:rgba(255,200,40,120); }
        """)

        # Stacked pages inside card
        card_layout = QVBoxLayout(self._card)
        card_layout.setContentsMargins(0, 50, 0, 0)

        self._stack = QStackedWidget()
        card_layout.addWidget(self._stack)

        self._welcome_page = WelcomePage()
        self._config_page  = ConfigPage(self._existing)
        self._launch_page  = LaunchingPage()

        self._stack.addWidget(self._welcome_page)   # 0
        self._stack.addWidget(self._config_page)    # 1
        self._stack.addWidget(self._launch_page)    # 2

        # Signals
        self._welcome_page.next_clicked.connect(lambda: self._stack.setCurrentIndex(1))
        self._config_page.back_clicked.connect(lambda: self._stack.setCurrentIndex(0))
        self._config_page.finish_clicked.connect(self._on_config_done)

        # If already configured — skip to config page for review
        if self._existing.get("GOOGLE_API_KEY") and self._existing.get("USER_NAME"):
            self._stack.setCurrentIndex(1)

    # ── Drag ──────────────────────────────────────────────────────────────────
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag_pos = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag_pos and e.buttons() == Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, _):
        self._drag_pos = None

    # ── Config done ───────────────────────────────────────────────────────────
    def _on_config_done(self, data: dict):
        save_config(data)
        FLAG_FILE.write_text("done", encoding="utf-8")

        self._launch_page._user_name = data["USER_NAME"]
        self._stack.setCurrentIndex(2)

        # Set env vars for current process too
        for k, v in data.items():
            os.environ[k] = v

        # Sequence of launch steps
        steps = [
            (400,  "Loading AI modules…"),
            (900,  "Connecting to LiveKit…"),
            (1500, "Starting voice engine…"),
            (2100, "Warming up Gemini…"),
            (2700, "Almost ready…"),
        ]
        for delay, msg in steps:
            QTimer.singleShot(delay, lambda m=msg: self._launch_page.set_detail(m))

        QTimer.singleShot(3100, self._finish_launch)

    def _finish_launch(self):
        self._launch_page.finish_progress()
        QTimer.singleShot(800, self._start_main_app)

    def _start_main_app(self):
        """Launch the main MYRA agent + GUI and close setup."""
        try:
            _launch_myra()
        except Exception as e:
            QMessageBox.critical(self, "Launch Error", f"Could not start MYRA:\n{e}")
            return
        self.close()


# ══════════════════════════════════════════════════════════════════════════════
# Launch MYRA main process
# ══════════════════════════════════════════════════════════════════════════════

def _launch_myra():
    """
    Starts the main MYRA agent.
    When running as EXE: re-launches self with --run-agent flag.
    When running as script: imports and runs directly.
    """
    if getattr(sys, 'frozen', False):
        # Running as PyInstaller EXE — relaunch with flag
        exe = sys.executable
        subprocess.Popen([exe, "--run-agent"], close_fds=True)
    else:
        # Running as script — import and start in thread
        import threading
        def _run():
            try:
                # Make sure env is loaded
                cfg = load_existing_config()
                for k, v in cfg.items():
                    os.environ[k] = v
                import agent as myra_agent
                myra_agent.run()
            except Exception as e:
                print(f"[MYRA] Agent error: {e}")
        t = threading.Thread(target=_run, daemon=True)
        t.start()

        # Also start GUI
        try:
            import jarvis_gui
            jarvis_gui.main()
        except Exception as e:
            print(f"[MYRA] GUI error: {e}")


# ══════════════════════════════════════════════════════════════════════════════
# Entry point
# ══════════════════════════════════════════════════════════════════════════════

def run_setup():
    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyle("Fusion")
    win = SetupWindow()
    win.show()
    # Center on screen
    screen = app.primaryScreen().geometry()
    win.move(
        (screen.width()  - win.width())  // 2,
        (screen.height() - win.height()) // 2,
    )
    sys.exit(app.exec())


if __name__ == "__main__":
    run_setup()