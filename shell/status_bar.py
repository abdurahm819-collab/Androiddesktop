"""Android-style status bar (DOCK window at the top; reserves screen space)."""
from PyQt6.QtCore import QDate, QRect, QRectF, Qt, QTime, QTimer
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen

from core import system_control, system_info
from modules.gestures import PointerGesture
from modules.theme import T
from modules.widgets import AA, NOPEN, AL, draw_glyph
from .base import BarWindow


class StatusBar(BarWindow):
    def __init__(self, shell):
        m = shell.metrics
        super().__init__(shell, "StatusBar", QRect(m.full.x(), m.full.y(), m.full.width(), m.status_h), top=m.status_h)
        self.volume = system_control.Volume()
        self.vol = self.batt = self.net = None
        self.pg = PointerGesture(self, long_ms=100000, slop=8)
        self._clock = QTimer(self)
        self._clock.setSingleShot(True)
        self._clock.timeout.connect(self._tick_clock)
        self._slow = QTimer(self)
        self._slow.timeout.connect(self.refresh)
        self._slow.start(30000)          # battery/network/volume: one cheap pass every 30 s
        self.refresh()
        self._tick_clock()

    def _tick_clock(self):
        self.update()
        now = QTime.currentTime()
        self._clock.start(((60 - now.second()) * 1000 - now.msec()) + 50)   # wake exactly at the next minute

    def refresh(self):
        self.batt, self.net = system_info.battery(), system_info.network()
        self.vol = self.volume.get() if self.volume.available() else None
        self.update()

    def mousePressEvent(self, e):
        self.pg.press(int(e.position().x()), int(e.position().y()))

    def mouseMoveEvent(self, e):
        self.pg.move(int(e.position().x()), int(e.position().y()))

    def mouseReleaseEvent(self, e):
        r = self.pg.release(int(e.position().x()), int(e.position().y()))
        expanded = r["dy"] > self.height() * 2 or e.position().x() > self.width() * 0.6
        self.shell.show_shade(expanded=bool(expanded))

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(AA)
        self.paint_bar(p)
        w, h = self.width(), self.height()
        col = T("bar_text")
        f = QFont(self.font())
        f.setBold(True)
        f.setPixelSize(int(h * 0.56))
        p.setFont(f)
        p.setPen(col)
        t = QTime.currentTime().toString("HH:mm" if self.shell.settings.get("clock_24h") else "h:mm AP")
        pad = int(h * 0.45)
        p.drawText(QRect(pad, 0, w, h), AL.AlignLeft | AL.AlignVCenter, t)
        tw = QFontMetrics(f).horizontalAdvance(t)
        f.setBold(False)
        f.setPixelSize(int(h * 0.38))
        p.setFont(f)
        c2 = T("text2")
        p.setPen(c2)
        p.drawText(QRect(pad + tw + int(h * 0.3), 0, w, h), AL.AlignLeft | AL.AlignVCenter,
                   QDate.currentDate().toString("ddd, d MMM"))
        fm = QFontMetrics(f)
        x, g = w - pad, int(h * 0.62)
        p.setPen(col)
        if self.batt:
            pct, chg = self.batt["percent"], self.batt["charging"]
            txt = f"{pct}%"
            tw2 = fm.horizontalAdvance(txt)
            p.drawText(QRect(int(x - tw2), 0, int(tw2), int(h)), AL.AlignVCenter | AL.AlignRight, txt)
            x -= tw2 + 6
            bw, bh = h * 0.5, h * 0.26
            body = QRectF(x - bw, (h - bh) / 2, bw, bh)
            p.setPen(QPen(col, 1.3))
            p.drawRoundedRect(body, 2, 2)
            p.setPen(NOPEN)
            p.setBrush(QColor(T("ok")) if chg or pct > 20 else QColor(T("danger")))
            p.drawRect(QRectF(body.x() + 1.5, body.y() + 1.5, (bw - 3) * pct / 100, bh - 3))
            p.setBrush(col)
            p.drawRect(QRectF(body.right() + 1, h / 2 - bh * 0.2, 2, bh * 0.4))
            x -= bw + int(h * 0.5)
        if self.net:
            glyph = "wifi" if self.net == "Wi-Fi" else None
            p.setPen(col if self.net != "Offline" else T("danger"))
            label = self.net
            tw3 = fm.horizontalAdvance(label)
            p.drawText(QRect(int(x - tw3), 0, int(tw3), int(h)), AL.AlignVCenter | AL.AlignRight, label)
            x -= tw3 + 4
            if glyph:
                draw_glyph(p, glyph, QRectF(x - g, (h - g) / 2, g, g), col)
                x -= g
            x -= int(h * 0.45)
        if self.vol is not None:
            draw_glyph(p, "mute" if self.vol[1] or self.vol[0] == 0 else "volume", QRectF(x - g, (h - g) / 2, g, g), col)
            x -= g + int(h * 0.45)
        n = len(self.shell.notifs.items)
        if n:
            draw_glyph(p, "bell", QRectF(x - g, (h - g) / 2, g, g), col)
            p.setPen(NOPEN)
            p.setBrush(QColor(T("accent")))
            p.drawEllipse(QRectF(x - g * 0.25, h * 0.2, h * 0.28, h * 0.28))
