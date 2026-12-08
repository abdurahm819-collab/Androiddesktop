"""Optional lock-screen *interface*. It is NOT a security boundary - use a real screen locker for that."""
from PyQt6.QtCore import QDate, QRectF, Qt, QTime, QTimer
from PyQt6.QtGui import QFont, QPainter

from modules.gestures import PointerGesture
from modules.theme import T
from modules.widgets import AA, AL, draw_glyph
from .base import OverlayWindow


class LockScreen(OverlayWindow):
    def __init__(self, shell):
        super().__init__(shell, "Lock", "full")
        self.pg = PointerGesture(self, long_ms=10 ** 6, slop=10)
        self.lift = 0
        self._t = QTimer(self)
        self._t.timeout.connect(self.update)

    def present(self):
        self.lift = 0
        super().present()
        self._t.start(20000)

    def dismiss(self):
        self._t.stop()
        super().dismiss()

    def mousePressEvent(self, e):
        self.pg.press(int(e.position().x()), int(e.position().y()))

    def mouseMoveEvent(self, e):
        if self.pg.move(int(e.position().x()), int(e.position().y())) and self.pg.axis == "y":
            self.lift = min(0, self.pg.dy)
            self.update()

    def mouseReleaseEvent(self, e):
        r = self.pg.release(int(e.position().x()), int(e.position().y()))
        if r["dy"] < -self.height() * .18 or r["vy"] < -900:
            self.dismiss()
        else:
            self.lift = 0
            self.update()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space, Qt.Key.Key_Up):
            self.dismiss()

    def paintEvent(self, _):
        sh, p = self.shell, QPainter(self)
        p.setRenderHint(AA)
        sh.wallpaper.ensure(sh.metrics.full.size())
        sh.wallpaper.draw(p, 0, 0, self.width(), self.height())
        s, W, H = sh.metrics.s, self.width(), self.height()
        p.translate(0, self.lift * .6)
        f = QFont(self.font())
        f.setPixelSize(int(110 * s))
        f.setBold(False)
        p.setFont(f)
        p.setPen(T("text"))
        t = QTime.currentTime().toString("HH:mm" if sh.settings.get("clock_24h") else "h:mm")
        p.drawText(QRectF(0, H * .18, W, 130 * s), AL.AlignCenter, t)
        f.setPixelSize(int(24 * s))
        p.setFont(f)
        p.drawText(QRectF(0, H * .18 + 130 * s, W, 36 * s), AL.AlignCenter, QDate.currentDate().toString("dddd, d MMMM"))
        draw_glyph(p, "chevron_up", QRectF(W / 2 - 18 * s, H * .84, 36 * s, 36 * s), T("text"))
        f.setPixelSize(int(15 * s))
        p.setFont(f)
        p.setPen(T("text2"))
        p.drawText(QRectF(0, H * .84 + 38 * s, W, 24 * s), AL.AlignCenter, "Swipe up (or press Enter) to unlock")
        f.setPixelSize(int(12 * s))
        p.setFont(f)
        p.drawText(QRectF(0, H - 34 * s, W, 24 * s), AL.AlignCenter,
                   "Display lock only - it does not protect your session. Use a system screen locker for security.")
