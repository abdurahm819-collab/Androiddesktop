"""Pointer gesture tracking shared by every shell component (mouse and touch-as-mouse)."""
import time

from PyQt6.QtCore import QObject, QPoint, QTimer, pyqtSignal


class PointerGesture(QObject):
    """Tracks one pointer: tap, long-press, axis-locked drag, fling velocity."""
    longPress = pyqtSignal()

    def __init__(self, parent, long_ms=450, slop=12):
        super().__init__(parent)
        self.slop = slop
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(long_ms)
        self._timer.timeout.connect(self._fire)
        self.active = self.moved = self.long_fired = False
        self.target, self.axis = None, None
        self.x0 = self.y0 = self.gx = self.gy = 0
        self._samples = []

    def press(self, x, y, target=None):
        self.active, self.moved, self.long_fired, self.axis, self.target = True, False, False, None, target
        self.x0 = self.gx = x
        self.y0 = self.gy = y
        self._samples = [(time.monotonic(), x, y)]
        self._timer.start()

    def _fire(self):
        if self.active and not self.moved:
            self.long_fired = True
            self.longPress.emit()

    def track(self, x, y):
        self.gx, self.gy = x, y

    def move(self, x, y):
        """Returns True while a (non long-press) drag is in progress."""
        if not self.active:
            return False
        self.gx, self.gy = x, y
        self._samples.append((time.monotonic(), x, y))
        del self._samples[:-8]
        if self.long_fired:
            return False
        dx, dy = x - self.x0, y - self.y0
        if not self.moved and (abs(dx) > self.slop or abs(dy) > self.slop):
            self.moved = True
            self.axis = "x" if abs(dx) >= abs(dy) else "y"
            self._timer.stop()
        return self.moved

    @property
    def dx(self):
        return self.gx - self.x0

    @property
    def dy(self):
        return self.gy - self.y0

    def release(self, x, y):
        self._timer.stop()
        self.gx, self.gy = x, y
        vx = vy = 0.0
        if len(self._samples) >= 2:
            t1, x1, y1 = self._samples[-1]
            t0, xa, ya = next(s for s in self._samples if t1 - s[0] <= 0.12)
            if t1 > t0:
                vx, vy = (x1 - xa) / (t1 - t0), (y1 - ya) / (t1 - t0)
        res = {"moved": self.moved, "axis": self.axis, "dx": self.dx, "dy": self.dy, "vx": vx, "vy": vy,
               "long": self.long_fired, "target": self.target}
        self.active = False
        return res


class TileOwner:
    """Mixin for widgets that own Tile children. Subclasses override the on_* hooks."""

    def init_owner(self, long_ms=450):
        self.pg = PointerGesture(self, long_ms)
        self.pg.longPress.connect(lambda: self.on_long(self.pg.target, QPoint(self.pg.gx, self.pg.gy)))

    def tile_press(self, tile, g):
        self.pg.press(g.x(), g.y(), tile)
        self.on_press(tile, g)

    def tile_move(self, g):
        if self.pg.long_fired:
            self.pg.track(g.x(), g.y())
            self.on_long_move(g)
        elif self.pg.move(g.x(), g.y()):
            self.on_drag(self.pg)

    def tile_release(self, g):
        if not self.pg.active:
            return
        r = self.pg.release(g.x(), g.y())
        if r["long"]:
            self.on_long_end(g)
        elif r["moved"]:
            self.on_drag_end(r)
        elif r["target"] is not None:
            self.on_tap(r["target"])
        else:
            self.on_tap_background()

    # hooks
    def on_press(self, tile, g): pass
    def on_long(self, tile, g): pass
    def on_long_move(self, g): pass
    def on_long_end(self, g): pass
    def on_drag(self, pg): pass
    def on_drag_end(self, res): pass
    def on_tap(self, tile): pass
    def on_tap_background(self): pass
    def tile_menu(self, tile, g): pass
