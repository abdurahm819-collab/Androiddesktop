"""Heads-up notification banner shown above whatever application is open (never takes focus)."""
from PyQt6.QtCore import QRect, QRectF, Qt, QTimer
from PyQt6.QtGui import QFont, QFontMetrics, QPainter
from PyQt6.QtWidgets import QWidget

from core.window_manager import SHELL_PREFIX
from modules.theme import T
from modules.widgets import AA, AL, NOPEN


class HeadsUp(QWidget):
    def __init__(self, shell):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint |
                         Qt.WindowType.WindowDoesNotAcceptFocus)
        self.shell, self.note = shell, None
        self.setWindowTitle(SHELL_PREFIX + "HeadsUp")
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self._t = QTimer(self)
        self._t.setSingleShot(True)
        self._t.timeout.connect(self.hide)

    def show_notification(self, n):
        self.note = n
        m = self.shell.metrics
        w, h = min(int(m.full.width() * .6), int(560 * m.s)), int(84 * m.s)
        self.setGeometry(m.full.x() + (m.full.width() - w) // 2, m.work.y() + int(8 * m.s), w, h)
        self.shell.wm.set_type(int(self.winId()), "NOTIFICATION")
        self.show()
        self.raise_()
        self._t.start(max(3000, n.timeout) if n.timeout > 0 else 5000)

    def mousePressEvent(self, e):
        self.hide()
        self.shell.show_shade()

    def paintEvent(self, _):
        if not self.note:
            return
        n, s = self.note, self.shell.metrics.s
        p = QPainter(self)
        p.setRenderHint(AA)
        p.setPen(NOPEN)
        p.setBrush(T("surface"))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 20 * s, 20 * s)
        ic = int(44 * s)
        pm = self.shell.icons.by_name(n.icon or "", ic, n.app)
        p.drawPixmap(int(16 * s), (self.height() - ic) // 2, pm)
        x = int(16 * s) + ic + int(14 * s)
        f = QFont(self.font())
        f.setPixelSize(int(12 * s))
        p.setFont(f)
        p.setPen(T("text2"))
        p.drawText(QRect(x, int(10 * s), self.width() - x - 10, int(16 * s)), AL.AlignLeft, n.app)
        f.setPixelSize(int(16 * s))
        f.setBold(True)
        p.setFont(f)
        p.setPen(T("text"))
        fm = QFontMetrics(f)
        p.drawText(QRect(x, int(28 * s), self.width() - x - 10, int(22 * s)), AL.AlignLeft,
                   fm.elidedText(n.summary, Qt.TextElideMode.ElideRight, self.width() - x - 10))
        f.setBold(False)
        f.setPixelSize(int(13 * s))
        p.setFont(f)
        p.setPen(T("text2"))
        p.drawText(QRect(x, int(52 * s), self.width() - x - 10, int(20 * s)), AL.AlignLeft,
                   QFontMetrics(f).elidedText(n.body.replace("\n", " "), Qt.TextElideMode.ElideRight, self.width() - x - 10))
