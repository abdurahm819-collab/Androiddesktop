"""Android navigation bar: Back / Home / Recents (DOCK window at the bottom)."""
from PyQt6.QtCore import QRect
from PyQt6.QtGui import QPainter

from modules.widgets import PaintButton
from .base import BarWindow


class NavBar(BarWindow):
    def __init__(self, shell):
        m = shell.metrics
        super().__init__(shell, "NavBar", self._geo(m), bottom=m.nav_h)
        self.btns = []
        for glyph, cb in (("back", shell.go_back), ("home", shell.go_home), ("recents", shell.show_recents)):
            b = PaintButton(glyph, self, circle=True)
            b.clicked.connect(cb)
            self.btns.append(b)

    @staticmethod
    def _geo(m):
        return QRect(m.full.x(), m.full.y() + m.full.height() - m.nav_h, m.full.width(), m.nav_h)

    def layout_buttons(self):
        h = self.height()
        bw, gap = int(h * 1.5), int(h * 1.6)
        x0 = (self.width() - (3 * bw + 2 * gap)) // 2
        for i, b in enumerate(self.btns):
            b.setGeometry(x0 + i * (bw + gap), 0, bw, h)

    def apply(self):
        m = self.shell.metrics
        self.setVisible(m.nav_h > 0)
        if m.nav_h:
            self.reposition(self._geo(m), 0, m.nav_h)
            self.layout_buttons()

    def show_bar(self):
        if self.shell.metrics.nav_h:
            super().show_bar()
            self.layout_buttons()

    def paintEvent(self, _):
        p = QPainter(self)
        self.paint_bar(p)
