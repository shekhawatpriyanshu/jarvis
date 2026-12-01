# myra_setup.py — MYRA 2.0 First-Run Setup
# FIXES:
#   - _start_myra: subprocess se --run-agent launch (correct for frozen EXE)
#   - Error dialogs properly show if launch fails
#   - Config saves LiveKit keys from existing .env if present
#   - UI: Only Name + Gemini API Key

import sys, os, math, subprocess, time
from pathlib import Path
from PySide6.QtCore    import Qt, QTimer, QPointF, QRectF, Signal
from PySide6.QtGui     import (QPainter, QColor, QLinearGradient, QRadialGradient,
                                QPen, QFont, QPainterPath, QBrush)
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout,
                                QLabel, QLineEdit, QPushButton, QFrame,
                                QMessageBox)

# ── Config paths ───────────────────────────────────────────────────────────────
APPDATA_DIR = Path(os.environ.get("APPDATA", Path.home())) / "MYRA"
CONFIG_FILE = APPDATA_DIR / "config.env"
FLAG_FILE   = APPDATA_DIR / "setup_done.flag"

# Also check for .env in project dir (for first-run migration)
_PROJECT_ENV = Path(getattr(sys, "_MEIPASS", ".")) / ".env"
if not _PROJECT_ENV.exists():
    _PROJECT_ENV = Path(".") / ".env"


def load_config() -> dict:
    cfg = {}
    # Load from APPDATA first
    if CONFIG_FILE.exists():
        for line in CONFIG_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                cfg[k.strip()] = v.strip().strip("'\"")
    # Merge from project .env (lower priority — don't overwrite APPDATA)
    if _PROJECT_ENV.exists():
        for line in _PROJECT_ENV.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                cfg.setdefault(k.strip(), v.strip().strip("'\""))
    return cfg


def save_config(name: str, api_key: str):
    """Save config — preserve ALL existing keys, update name + gemini key."""
    APPDATA_DIR.mkdir(parents=True, exist_ok=True)
    existing = load_config()
    existing["USER_NAME"]      = name
    existing["GOOGLE_API_KEY"] = api_key
    existing.setdefault("JARVIS_VOICE",   "Aoede")
    existing.setdefault("JARVIS_PERSONA", "female")
    lines = ["# MYRA 2.0 Configuration\n"]
    for k, v in existing.items():
        lines.append(f"{k}={v}\n")
    CONFIG_FILE.write_text("".join(lines), encoding="utf-8")
    FLAG_FILE.write_text("done", encoding="utf-8")


# ══════════════════════════════════════════════════════════════════════════════
# Animated background
# ══════════════════════════════════════════════════════════════════════════════
class ParticleBg(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._t   = 0
        self._pts = [(50+i*97%540, 50+i*137%440, i*43%360, 0.3+(i%5)*0.14)
                     for i in range(18)]
        QTimer(self, timeout=self._tick, interval=33).start()

    def _tick(self):
        self._t = (self._t + 1) % 360
        self.update()

    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()

        bg = QLinearGradient(0,0,w,h)
        bg.setColorAt(0.0, QColor(4,8,22))
        bg.setColorAt(0.5, QColor(6,12,32))
        bg.setColorAt(1.0, QColor(3,6,18))
        p.fillRect(0,0,w,h,bg)

        cx,cy = w//2, h//2
        glow = QRadialGradient(cx,cy,260)
        pulse = 0.12+0.06*math.sin(math.radians(self._t*2))
        glow.setColorAt(0,   QColor(30,100,255,int(255*pulse)))
        glow.setColorAt(0.5, QColor(10,50,180, int(120*pulse)))
        glow.setColorAt(1,   QColor(0,0,0,0))
        p.fillRect(0,0,w,h,glow)

        p.setPen(Qt.NoPen)
        for (bx,by,phase,ab) in self._pts:
            angle = math.radians(self._t*0.6+phase)
            x = bx+22*math.cos(angle); y = by+14*math.sin(angle*1.3)
            a = int(255*(ab+0.15*math.sin(math.radians(self._t+phase))))
            a = max(20,min(255,a))
            r = 2.0+1.2*math.sin(math.radians(self._t*0.8+phase))
            gr = QRadialGradient(x,y,r*3)
            gr.setColorAt(0,   QColor(80,180,255,a))
            gr.setColorAt(0.5, QColor(40,120,255,a//2))
            gr.setColorAt(1,   QColor(0,0,0,0))
            p.setBrush(gr); p.drawEllipse(QPointF(x,y),r,r)

        ring_r = 110+6*math.sin(math.radians(self._t*1.5))
        pen = QPen(QColor(40,140,255,35)); pen.setWidth(1); p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        path = QPainterPath()
        for i in range(6):
            ang = math.radians(60*i-self._t*0.4)
            px = cx+ring_r*math.cos(ang); py = cy+ring_r*math.sin(ang)
            path.moveTo(px,py) if i==0 else path.lineTo(px,py)
        path.closeSubpath(); p.drawPath(path)
        p.end()


# ══════════════════════════════════════════════════════════════════════════════
# Hex logo
# ══════════════════════════════════════════════════════════════════════════════
class HexLogo(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(88,88)
        self._t = 0
        QTimer(self, timeout=lambda:(setattr(self,'_t',(self._t+1)%360) or self.update()), interval=33).start()

    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        cx=cy=44; r=34

        pulse = 0.5+0.5*math.sin(math.radians(self._t*2))
        glow = QRadialGradient(cx,cy,r+14)
        glow.setColorAt(0, QColor(40,160,255,int(80*pulse)))
        glow.setColorAt(1, QColor(0,0,0,0))
        p.fillRect(0,0,88,88,glow)

        pen_out = QPen(QColor(40,160,255,60)); pen_out.setWidth(1); p.setPen(pen_out); p.setBrush(Qt.NoBrush)
        pts_out = [QPointF(cx+(r+8)*math.cos(math.radians(60*i-self._t*0.5)),
                           cy+(r+8)*math.sin(math.radians(60*i-self._t*0.5))) for i in range(6)]
        po = QPainterPath(); po.moveTo(pts_out[0])
        for pt in pts_out[1:]: po.lineTo(pt)
        po.closeSubpath(); p.drawPath(po)

        pts = [QPointF(cx+r*math.cos(math.radians(60*i-30)),
                       cy+r*math.sin(math.radians(60*i-30))) for i in range(6)]
        path = QPainterPath(); path.moveTo(pts[0])
        for pt in pts[1:]: path.lineTo(pt)
        path.closeSubpath()

        grad = QLinearGradient(cx-r,cy-r,cx+r,cy+r)
        grad.setColorAt(0, QColor(20,80,200)); grad.setColorAt(1, QColor(10,140,255))
        p.setPen(QPen(QColor(60,180,255,180),1.5)); p.setBrush(grad); p.drawPath(path)

        p.setPen(QColor(200,230,255))
        p.setFont(QFont("Segoe UI",20,QFont.Bold))
        p.drawText(QRectF(0,0,88,88), Qt.AlignCenter, "M")
        p.end()


# ══════════════════════════════════════════════════════════════════════════════
# Glowing input
# ══════════════════════════════════════════════════════════════════════════════
class GlowInput(QLineEdit):
    def __init__(self, placeholder="", echo_mode=QLineEdit.Normal, parent=None):
        super().__init__(parent)
        self.setPlaceholderText(placeholder)
        self.setEchoMode(echo_mode)
        self._set_style(False)

    def focusInEvent(self, e):  super().focusInEvent(e);  self._set_style(True)
    def focusOutEvent(self, e): super().focusOutEvent(e); self._set_style(False)

    def _set_style(self, focused):
        border = "rgba(60,160,255,200)" if focused else "rgba(40,100,200,90)"
        bg     = "rgba(8,20,50,210)"    if focused else "rgba(6,14,36,190)"
        self.setStyleSheet(f"""
            QLineEdit {{
                background:{bg}; border:1.5px solid {border}; border-radius:12px;
                color:#d8eeff; padding:12px 18px; font-size:14px;
                font-family:'Segoe UI','Arial',sans-serif; letter-spacing:0.3px;
                selection-background-color:rgba(60,160,255,130);
            }}
            QLineEdit::placeholder {{ color:rgba(100,160,220,100); }}
        """)


# ══════════════════════════════════════════════════════════════════════════════
# Animated launch button
# ══════════════════════════════════════════════════════════════════════════════
class LaunchBtn(QPushButton):
    def __init__(self, text, parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(52)
        self._t = 0; self._hovered = False
        QTimer(self, timeout=self._tick, interval=40).start()

    def _tick(self): self._t=(self._t+2)%360; self.update()
    def enterEvent(self, e): self._hovered=True;  super().enterEvent(e)
    def leaveEvent(self, e): self._hovered=False; super().leaveEvent(e)

    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(0,0,self.width(),self.height())
        shift = self._t/360
        g = QLinearGradient(0,0,self.width(),0)
        g.setColorAt(max(0,shift-0.01), QColor(20,90,220))
        g.setColorAt(min(1,shift+0.5),  QColor(40,160,255))
        g.setColorAt(1.0,               QColor(10,60,190))
        path = QPainterPath(); path.addRoundedRect(r,13,13)
        p.fillPath(path,g)
        if self._hovered:
            sh = QLinearGradient(0,0,0,self.height())
            sh.setColorAt(0,QColor(255,255,255,30)); sh.setColorAt(1,QColor(255,255,255,0))
            p.fillPath(path,sh)
        pen = QPen(QColor(60,180,255,120 if self._hovered else 60)); pen.setWidth(1); p.setPen(pen)
        p.drawPath(path)
        p.setPen(QColor(230,245,255)); p.setFont(QFont("Segoe UI",15,QFont.Bold))
        p.drawText(r,Qt.AlignCenter,self.text()); p.end()


# ══════════════════════════════════════════════════════════════════════════════
# Main Setup Window
# ══════════════════════════════════════════════════════════════════════════════
class SetupWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("MYRA 2.0")
        self.setFixedSize(520,560)
        self.setWindowFlags(Qt.FramelessWindowHint|Qt.Window)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self._drag_pos = None
        self._launching = False
        self._existing = load_config()

        self._bg = ParticleBg(self); self._bg.setGeometry(0,0,520,560); self._bg.lower()

        card = QFrame(self)
        card.setGeometry(16,16,488,528)
        card.setStyleSheet("QFrame{background:rgba(6,12,28,215);border:1px solid rgba(40,130,255,55);border-radius:22px;}")

        self._make_win_btn(card,454,14,"✕","#c04040",self.close)
        self._make_win_btn(card,418,14,"−","#c08020",self.showMinimized)

        lay = QVBoxLayout(card)
        lay.setContentsMargins(44,30,44,30)
        lay.setSpacing(0)

        # Logo
        logo = HexLogo()
        lay.addWidget(logo, alignment=Qt.AlignCenter)
        lay.addSpacing(12)

        title = QLabel("MYRA 2.0")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("color:#d8eeff;font-size:30px;font-weight:700;letter-spacing:10px;font-family:'Segoe UI',sans-serif;")
        lay.addWidget(title)

        tagline = QLabel("AI Personal Assistant")
        tagline.setAlignment(Qt.AlignCenter)
        tagline.setStyleSheet("color:rgba(80,160,255,160);font-size:12px;letter-spacing:3px;")
        lay.addWidget(tagline)

        lay.addSpacing(28)
        self._divider(lay)
        lay.addSpacing(20)

        # Name
        self._label(lay,"👤  Aapka Naam")
        self.name_input = GlowInput("e.g.  Vikash, Rahul, Priya…")
        self.name_input.setText(self._existing.get("USER_NAME",""))
        lay.addWidget(self.name_input)
        self._hint(lay,"AI aapko isi naam se bulayegi")

        lay.addSpacing(18)

        # API Key
        self._label(lay,"🔑  Google Gemini API Key")
        self.api_input = GlowInput("AIza…", echo_mode=QLineEdit.Password)
        self.api_input.setText(self._existing.get("GOOGLE_API_KEY",""))
        lay.addWidget(self.api_input)

        row = QHBoxLayout()
        self.show_btn = QPushButton("👁  Show")
        self.show_btn.clicked.connect(self._toggle_show)
        self.show_btn.setCursor(Qt.PointingHandCursor)
        self.show_btn.setStyleSheet("QPushButton{background:transparent;border:none;color:rgba(80,160,255,160);font-size:12px;padding:0;}QPushButton:hover{color:rgba(120,190,255,220);}")
        row.addWidget(self.show_btn)
        row.addStretch()
        lnk = QLabel('<a href="https://aistudio.google.com/app/apikey" style="color:rgba(60,150,255,160);font-size:12px;">Free key kaise milegi? →</a>')
        lnk.setOpenExternalLinks(True); lnk.setCursor(Qt.PointingHandCursor)
        row.addWidget(lnk)
        lay.addLayout(row)

        lay.addSpacing(24)
        self._divider(lay)
        lay.addSpacing(20)

        # Error label
        self.err_lbl = QLabel("")
        self.err_lbl.setAlignment(Qt.AlignCenter)
        self.err_lbl.setStyleSheet("color:#ff7070;font-size:13px;")
        self.err_lbl.setVisible(False)
        lay.addWidget(self.err_lbl)
        lay.addSpacing(4)

        # Launch button
        self.launch_btn = LaunchBtn("🚀  Launch MYRA")
        self.launch_btn.clicked.connect(self._on_launch)
        lay.addWidget(self.launch_btn)

        lay.addStretch()
        note = QLabel("Your data stays on your PC only")
        note.setAlignment(Qt.AlignCenter)
        note.setStyleSheet("color:rgba(60,100,160,100);font-size:11px;")
        lay.addWidget(note)

    # ── Helpers ───────────────────────────────────────────────────────────────
    def _make_win_btn(self,parent,x,y,text,color,slot):
        btn = QPushButton(text,parent); btn.setGeometry(x,y,28,28)
        btn.clicked.connect(slot); btn.setCursor(Qt.PointingHandCursor)
        btn.setStyleSheet(f"QPushButton{{background:rgba(255,255,255,0);border-radius:14px;color:rgba(255,255,255,60);font-size:12px;border:none;}}QPushButton:hover{{background:{color};color:white;}}")

    def _label(self,lay,text):
        l=QLabel(text); l.setStyleSheet("color:#90c8ff;font-size:13px;font-weight:600;margin-bottom:6px;"); lay.addWidget(l)

    def _hint(self,lay,text):
        l=QLabel(f"  {text}"); l.setStyleSheet("color:rgba(60,120,200,140);font-size:11px;"); lay.addWidget(l)

    def _divider(self,lay):
        f=QFrame(); f.setFixedHeight(1); f.setStyleSheet("background:rgba(40,100,200,40);"); lay.addWidget(f)

    def _toggle_show(self):
        if self.api_input.echoMode()==QLineEdit.Password:
            self.api_input.setEchoMode(QLineEdit.Normal); self.show_btn.setText("🙈  Hide")
        else:
            self.api_input.setEchoMode(QLineEdit.Password); self.show_btn.setText("👁  Show")

    # ── Drag ──────────────────────────────────────────────────────────────────
    def mousePressEvent(self,e):
        if e.button()==Qt.LeftButton: self._drag_pos=e.globalPosition().toPoint()-self.frameGeometry().topLeft()
    def mouseMoveEvent(self,e):
        if self._drag_pos and e.buttons()==Qt.LeftButton: self.move(e.globalPosition().toPoint()-self._drag_pos)
    def mouseReleaseEvent(self,_): self._drag_pos=None

    # ── Launch ────────────────────────────────────────────────────────────────
    def _on_launch(self):
        if self._launching: return
        name    = self.name_input.text().strip()
        api_key = self.api_input.text().strip()
        self.err_lbl.setVisible(False)

        if not name:
            self._shake("⚠  Pehle apna naam likho"); self.name_input.setFocus(); return
        if not api_key or not api_key.startswith("AIza"):
            self._shake("⚠  Valid Gemini API Key chahiye  (AIza… se shuru hoti hai)")
            self.api_input.setFocus(); return

        self._launching = True
        self.launch_btn.setText("Starting…")
        save_config(name, api_key)

        # Set env for current process
        for k,v in load_config().items():
            os.environ[k] = v

        QTimer.singleShot(400, self._do_launch)

    def _shake(self, msg):
        self.err_lbl.setText(msg); self.err_lbl.setVisible(True)
        ox = self.x()
        for delay, dx in [(0,10),(60,-10),(120,8),(180,-5),(240,0)]:
            QTimer.singleShot(delay, lambda d=dx,o=ox: self.move(o+d,self.y()))

    def _do_launch(self):
        try:
            _start_myra()
            self.hide()
        except Exception as e:
            self._launching = False
            self.launch_btn.setText("🚀  Launch MYRA")
            self._shake(f"⚠  Launch failed: {e}")


# ══════════════════════════════════════════════════════════════════════════════
# Launch MYRA — THE FIX
# ══════════════════════════════════════════════════════════════════════════════
def _start_myra():
    """
    Launch the main MYRA process.

    FROZEN EXE mode:
        Re-launch MYRA.exe with --run-agent flag.
        This starts a NEW process that runs agent + GUI.
        The setup window then closes itself.

    SCRIPT mode (development):
        Start agent in thread + run GUI on main thread via jarvis_gui.main()
    """
    if getattr(sys, "frozen", False):
        # ── EXE mode ──────────────────────────────────────────────────────
        exe = sys.executable   # = MYRA.exe
        env = os.environ.copy()

        # Ensure config env vars are passed
        cfg = load_config()
        env.update(cfg)

        proc = subprocess.Popen(
            [exe, "--run-agent"],
            env=env,
            # Don't inherit our window handles
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
                          | subprocess.DETACHED_PROCESS,
        )
        print(f"[Setup] Launched MYRA agent process PID={proc.pid}")

    else:
        # ── Script/dev mode ───────────────────────────────────────────────
        import threading

        def _run_agent():
            try:
                time.sleep(1.5)
                import agent as myra_agent
                myra_agent.run()
            except Exception as e:
                print(f"[Agent] {e}")
                import traceback; traceback.print_exc()

        threading.Thread(target=_run_agent, daemon=True).start()

        # Close setup window — GUI will open from agent.py or jarvis_gui directly
        try:
            import jarvis_gui
            # Get current app instance and close setup, then run GUI
            app = QApplication.instance()
            # Schedule GUI start after setup window hides
            QTimer.singleShot(200, lambda: jarvis_gui.main())
        except Exception as e:
            print(f"[GUI] {e}")


# ══════════════════════════════════════════════════════════════════════════════
# Entry
# ══════════════════════════════════════════════════════════════════════════════
def run_setup():
    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyle("Fusion")
    win = SetupWindow()
    sc  = app.primaryScreen().geometry()
    win.move((sc.width()-win.width())//2, (sc.height()-win.height())//2)
    win.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    run_setup()