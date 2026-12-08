"""Fixed bottom dock: customisable favourites + the app-drawer button."""
from PyQt6.QtCore import QPoint, QRectF, Qt
from PyQt6.QtGui import QPainter, QPen
from PyQt6.QtWidgets import QWidget

from modules.gestures import TileOwner
from modules.theme import T
from modules.widgets import AA, NOPEN, Tile
from .dialogs import app_menu


class DockView(QWidget, TileOwner):
    def __init__(self, shell, home):
        super().__init__(home)
        self.shell, self.home = shell, home
        self.init_owner()
        self.tiles, self.slot_hl = [], None

    def refresh(self):
        for t in self.tiles:
            t.hide()
            t.deleteLater()
        self.tiles = []
        for i in self.shell.layout.dock:
            a = self.shell.apps.get(i)
            if a:
                t = Tile("app", a, self.shell.icons, self, False, self)
                t.edit = self.home.edit
                self.tiles.append(t)
        self.tiles.append(Tile("drawer", None, self.shell.icons, self, False, self))
        self.configure()

    def set_edit(self, on):
        for t in self.tiles:
            t.edit = on
            t.update()

    def configure(self):
        m = self.shell.metrics
        s, tile = m.s, int(m.dock_px * 1.4)
        gap, pad = int(10 * s), int(18 * s)
        n = len(self.tiles)
        w, h = n * tile + (n - 1) * gap + 2 * pad, tile + int(20 * s)
        for i, t in enumerate(self.tiles):
            t.icon_px = m.dock_px
            t.setGeometry(pad + i * (tile + gap), (h - tile) // 2, tile, tile)
            t.show()
        return w, h

    def slot_at(self, local):
        """Insertion slot (0..number of apps) for a point in dock coordinates."""
        return sum(1 for t in self.tiles if t.kind == "app" and t.geometry().center().x() < local.x())

    def slot_rect(self, slot):
        apps = [t for t in self.tiles if t.kind == "app"]
        s = self.shell.metrics.s
        if slot < len(apps):
            x = apps[slot].x() - int(5 * s)
        elif apps:
            x = apps[-1].geometry().right() + int(5 * s)
        else:
            x = int(10 * s)
        return QRectF(x - 2, self.height() * .2, 4, self.height() * .6)

    # ---- owner hooks ----
    def on_tap(self, tile):
        if self.home.edit:
            self.home.tile_menu(tile, self.cursor().pos(), "dock")
        elif tile.kind == "drawer":
            self.home.open_drawer()
        else:
            self.home.launch(tile.data)

    def on_long(self, tile, g):
        if tile and tile.kind == "app":
            self.home.long_press(tile, g, "dock")

    def on_long_move(self, g):
        if self.home.drag:
            self.home.drag_move(g)

    def on_long_end(self, g):
        if self.home.drag:
            self.home.drop(g)

    def on_tap_background(self):
        self.home.background_tap()

    def tile_menu(self, tile, g):
        self.home.tile_menu(tile, g, "dock")

    def mousePressEvent(self, e):
        self.tile_press(None, e.globalPosition().toPoint())

    def mouseMoveEvent(self, e):
        self.tile_move(e.globalPosition().toPoint())

    def mouseReleaseEvent(self, e):
        self.tile_release(e.globalPosition().toPoint())

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(AA)
        r = QRectF(self.rect()).adjusted(.5, .5, -.5, -.5)
        p.setBrush(T("panel"))
        p.setPen(QPen(T("panel_border"), 1))
        p.drawRoundedRect(r, r.height() * .36, r.height() * .36)
        if self.slot_hl is not None:
            p.setPen(NOPEN)
            p.setBrush(T("accent"))
            p.drawRoundedRect(self.slot_rect(self.slot_hl), 2, 2)
