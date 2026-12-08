"""Power menu. Nothing is executed without an explicit second confirmation."""
from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QFont, QPainter

from modules.theme import T
from modules.widgets import AA, AL, NOPEN, draw_glyph
from .base import OverlayWindow

ACTIONS = [("lock", "Lock", "lock", "Lock the screen"), ("logout", "Log out", "close", "End this session"),
           ("reboot", "Restart", "refresh", "Restart the computer"),
           ("poweroff", "Shut down", "power", "Turn the computer off")]


class PowerMenu(OverlayWindow):
    def __init__(self, shell):
        super().__init__(shell, "Power", "full")
        self.pending = None

    def present(self):
        self.pending = None
        super().present()

    def _items(self):
        return [a for a in ACTIONS if a[0] != "lock" or self.shell.can_lock()]

    def _rects(self):
        s, W, H = self.shell.metrics.s, self.width(), self.height()
        items = self._items()
        d, gap = 96 * s, 36 * s
        total = len(items) * d + (len(items) - 1) * gap
        return [(a, QRectF((W - total) / 2 + i * (d + gap), H * .38, d, d)) for i, a in enumerate(items)]

    def _confirm_rects(self):
        s, W, H = self.shell.metrics.s, self.width(), self.height()
        return (QRectF(W / 2 - 190 * s, H * .55, 170 * s, 52 * s), QRectF(W / 2 + 20 * s, H * .55, 170 * s, 52 * s))

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(AA)
        self.paint_backdrop(p)
        s, W, H = self.shell.metrics.s, self.width(), self.height()
        f = QFont(self.font())
        if self.pending:
            act = next(a for a in ACTIONS if a[0] == self.pending)
            f.setPixelSize(int(30 * s))
            f.setBold(True)
            p.setFont(f)
            p.setPen(T("text"))
            p.drawText(QRectF(0, H * .36, W, 50 * s), AL.AlignCenter, f"{act[1]} now?")
            f.setPixelSize(int(16 * s))
            f.setBold(False)
            p.setFont(f)
            p.setPen(T("text2"))
            p.drawText(QRectF(0, H * .36 + 54 * s, W, 30 * s), AL.AlignCenter,
                       act[3] + ". Unsaved work in open apps may be lost." if self.pending != "lock" else act[3])
            cancel, ok = self._confirm_rects()
            for r, label, bg, fg in ((cancel, "Cancel", T("field"), T("text")), (ok, act[1], T("danger"), QColorWhite())):
                p.setPen(NOPEN)
                p.setBrush(bg)
                p.drawRoundedRect(r, 26 * s, 26 * s)
                f.setPixelSize(int(17 * s))
                f.setBold(True)
                p.setFont(f)
                p.setPen(fg)
                p.drawText(r, AL.AlignCenter, label)
            return
        f.setPixelSize(int(26 * s))
        f.setBold(True)
        p.setFont(f)
        p.setPen(T("text"))
        p.drawText(QRectF(0, H * .24, W, 44 * s), AL.AlignCenter, "Power")
        for (key, label, glyph, _d), r in self._rects():
            p.setPen(NOPEN)
            p.setBrush(T("danger") if key == "poweroff" else T("field"))
            p.drawEllipse(r)
            draw_glyph(p, glyph, r.adjusted(r.width() * .27, r.height() * .27, -r.width() * .27, -r.height() * .27),
                       T("text") if key != "poweroff" else QColorWhite())
            f.setPixelSize(int(15 * s))
            f.setBold(False)
            p.setFont(f)
            p.setPen(T("text"))
            p.drawText(QRectF(r.x() - 20 * s, r.bottom() + 8 * s, r.width() + 40 * s, 24 * s), AL.AlignCenter, label)
        cancel = QRectF(W / 2 - 80 * s, H * .62, 160 * s, 48 * s)
        p.setBrush(T("field"))
        p.setPen(NOPEN)
        p.drawRoundedRect(cancel, 24 * s, 24 * s)
        p.setPen(T("text"))
        f.setPixelSize(int(16 * s))
        p.setFont(f)
        p.drawText(cancel, AL.AlignCenter, "Cancel")

    def mouseReleaseEvent(self, e):
        pt, s, W, H = e.position(), self.shell.metrics.s, self.width(), self.height()
        if self.pending:
            cancel, ok = self._confirm_rects()
            if ok.contains(pt):
                action, self.pending = self.pending, None
                self.dismiss()
                self.shell.run_power(action)
            elif cancel.contains(pt):
                self.pending = None
                self.update()
            return
        for (key, *_), r in self._rects():
            if r.contains(pt):
                if key == "lock":
                    self.dismiss()
                    self.shell.lock_now()
                else:
                    self.pending = key
                    self.update()
                return
        if QRectF(W / 2 - 80 * s, H * .62, 160 * s, 48 * s).contains(pt):
            self.dismiss()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            if self.pending:
                self.pending = None
                self.update()
            else:
                self.dismiss()


def QColorWhite():
    from PyQt6.QtGui import QColor
    return QColor(255, 255, 255)
