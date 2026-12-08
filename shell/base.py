"""Shared shell infrastructure: metrics, dock-type bar windows, overlay windows."""
from PyQt6.QtCore import QRect, Qt, pyqtSignal
from PyQt6.QtGui import QGuiApplication, QPainter
from PyQt6.QtWidgets import QWidget

from core.window_manager import SHELL_PREFIX
from modules.theme import T


class Metrics:
    """Sizes derived from the screen geometry and user settings."""

    def __init__(self, geo, settings):
        W, H = geo.width(), geo.height()
        ui = settings.get("ui_scale")
        self.s = s = max(0.7, min(2.0, H / 800 * ui))
        self.full = geo
        self.status_h = int(34 * s)
        self.nav_h = int(48 * s) if settings.get("nav_bar") else 0
        self.icon_px = int(max(40, min(120, H * {"small": .075, "medium": .09, "large": .105}[
            settings.get("icon_size")] * ui)))
        self.dock_px = int(self.icon_px * {"small": .8, "medium": 1.0, "large": 1.2}[settings.get("dock_size")])
        self.work = QRect(geo.x(), geo.y() + self.status_h, W, H - self.status_h - self.nav_h)
        self.above_nav = QRect(geo.x(), geo.y(), W, H - self.nav_h)


class BarWindow(QWidget):
    """Status/navigation bar: a DOCK window with struts, never takes focus, shows its wallpaper slice."""

    def __init__(self, shell, title, geo, top=0, bottom=0):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.shell, self.geo, self.strut = shell, geo, (top, bottom)
        self.setWindowTitle(SHELL_PREFIX + title)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

    def show_bar(self):
        self.setGeometry(self.geo)
        self.shell.wm.make_dock(int(self.winId()), *self.strut)
        self.show()

    def reposition(self, geo, top, bottom):
        self.geo, self.strut = geo, (top, bottom)
        self.setGeometry(geo)
        self.shell.wm.make_dock(int(self.winId()), top, bottom)
        self.update()

    def paint_bar(self, p):
        self.shell.wallpaper.ensure(self.shell.metrics.full.size())
        self.shell.wallpaper.draw(p, self.geo.x() - self.shell.metrics.full.x(),
                                  self.geo.y() - self.shell.metrics.full.y(), self.width(), self.height())
        p.fillRect(self.rect(), T("bar_tint"))


class OverlayWindow(QWidget):
    """Temporary top-level window (shade, recents, power menu) painted over a darkened screenshot."""
    closed = pyqtSignal()

    def __init__(self, shell, title, kind="work"):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.shell, self.kind, self.backdrop = shell, kind, None
        self.setWindowTitle(SHELL_PREFIX + title)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def geo(self):
        m = self.shell.metrics
        return {"full": m.full, "work": m.work, "above_nav": m.above_nav}[self.kind]

    def present(self):
        self.backdrop = QGuiApplication.primaryScreen().grabWindow(0)     # screen before we cover it
        g = self.geo()
        self.setGeometry(g)
        self.show()
        self.raise_()
        self.activateWindow()
        self.setFocus()
        self.shell.wm.move_resize(int(self.winId()), g.x(), g.y(), g.width(), g.height())

    def dismiss(self):
        if self.isVisible():
            self.hide()
            self.backdrop = None
            self.closed.emit()

    def paint_backdrop(self, p):
        g, full = self.geo(), self.shell.metrics.full
        if self.backdrop is not None and not self.backdrop.isNull():
            p.drawPixmap(0, 0, self.backdrop, g.x() - full.x(), g.y() - full.y(), g.width(), g.height())
        else:
            self.shell.wallpaper.ensure(full.size())
            self.shell.wallpaper.draw(p, g.x() - full.x(), g.y() - full.y(), g.width(), g.height())
        p.fillRect(self.rect(), T("overlay"))

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.dismiss()
        else:
            super().keyPressEvent(e)
