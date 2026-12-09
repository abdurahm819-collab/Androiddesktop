"""Full app drawer: alphabetical, virtualised grid, live search, slide-up animation."""
from PyQt6.QtCore import QEasingCurve, QRect, Qt, QVariantAnimation
from PyQt6.QtGui import QFont, QPainter
from PyQt6.QtWidgets import QWidget

from modules.gestures import TileOwner
from modules.theme import T
from modules.widgets import AL, SearchBox, Tile
from .dialogs import app_menu


class DrawerGrid(QWidget, TileOwner):
    def __init__(self, drawer):
        super().__init__(drawer)
        self.drawer, self.apps, self.rows, self.pool = drawer, [], [], {}
        self.init_owner()
        self.offset, self.total, self.cols, self.cw, self.ch, self._off0 = 0.0, 0, 4, 100, 100, 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.setDuration(380)
        self._anim.valueChanged.connect(lambda v: self._set(float(v)) if v is not None else None)

    def set_apps(self, apps, keep=False):
        self.apps = apps
        if not keep:
            self.offset = 0.0
        self.build()

    def build(self):
        sh = self.drawer.shell
        m, s = sh.metrics, sh.metrics.s
        W = max(1, self.width())
        ip = m.icon_px
        self.cols = max(3, min(10, int(W // (ip * 1.8))))
        self.cw, self.ch, hh = W / self.cols, int(ip * 1.56 + 24 * s), int(44 * s)
        rows, y, letter, line = [], 0, None, []
        for a in self.apps:
            L = a.name[:1].upper()
            L = L if L.isalpha() else "#"
            if L != letter:
                if line:
                    rows.append(("r", line, y))
                    y, line = y + self.ch, []
                rows.append(("h", L, y))
                y, letter = y + hh, L
            line.append(a)
            if len(line) == self.cols:
                rows.append(("r", line, y))
                y, line = y + self.ch, []
        if line:
            rows.append(("r", line, y))
            y += self.ch
        self.rows, self.total = rows, y
        self.offset = max(0.0, min(self.offset, self.max_off()))
        self.place()

    def max_off(self):
        return max(0, self.total - self.height())

    def _tile(self, a):
        t = self.pool.get(a.id)
        if t is None:
            t = Tile("app", a, self.drawer.shell.icons, self, True, self)
            self.pool[a.id] = t
        t.icon_px = self.drawer.shell.metrics.icon_px
        return t

    def place(self):
        H, shown = self.height(), set()
        for kind, data, y in self.rows:
            yy = y - self.offset
            if kind == "r" and -self.ch < yy < H:
                for i, a in enumerate(data):
                    t = self._tile(a)
                    t.setGeometry(int(i * self.cw), int(yy), int(self.cw), self.ch)
                    t.show()
                    shown.add(a.id)
        for k, t in self.pool.items():
            if k not in shown:
                t.hide()
        self.update()

    def _set(self, v):
        self.offset = v
        self.place()

    def paintEvent(self, _):
        p = QPainter(self)
        s = self.drawer.shell.metrics.s
        f = QFont(self.font())
        f.setPixelSize(int(20 * s))
        f.setBold(True)
        p.setFont(f)
        p.setPen(T("accent"))
        for kind, data, y in self.rows:
            yy = y - self.offset
            if kind == "h" and -50 < yy < self.height():
                p.drawText(QRect(int(16 * s), int(yy), 200, int(44 * s)), AL.AlignVCenter | AL.AlignLeft, data)

    # ---- gestures ----
    def on_press(self, tile, g):
        self._anim.stop()
        self._off0 = self.offset

    def on_drag(self, pg):
        if pg.axis != "y":
            return
        raw, mx = self._off0 - pg.dy, self.max_off()
        self._set(raw * .4 if raw < 0 else mx + (raw - mx) * .4 if raw > mx else raw)

    def on_drag_end(self, r):
        if r["axis"] != "y":
            return
        if self._off0 - r["dy"] < -140:
            self.drawer.close()
            return
        target = max(0.0, min(self.max_off(), self.offset - r["vy"] * .35))
        self._anim.setStartValue(self.offset)
        self._anim.setEndValue(target)
        self._anim.start()

    def on_tap(self, tile):
        self.drawer.shell.launch(tile.data)
        self.drawer.close()

    def on_long(self, tile, g):
        if tile:
            app_menu(self.drawer.shell, tile.data, g, "drawer")

    def tile_menu(self, tile, g):
        app_menu(self.drawer.shell, tile.data, g, "drawer")

    def mousePressEvent(self, e):
        self.tile_press(None, e.globalPosition().toPoint())

    def mouseMoveEvent(self, e):
        self.tile_move(e.globalPosition().toPoint())

    def mouseReleaseEvent(self, e):
        self.tile_release(e.globalPosition().toPoint())

    def wheelEvent(self, e):
        d = e.angleDelta().y()
        self._anim.stop()
        self._set(max(0.0, min(self.max_off(), self.offset - d * 1.2)))

    def resizeEvent(self, _):
        self.build()


class AppDrawer(QWidget):
    def __init__(self, shell, home):
        super().__init__(home)
        self.shell, self.home, self.is_open = shell, home, False
        self.search = SearchBox(self)
        self.grid = DrawerGrid(self)
        self.search.textChanged.connect(self._filter)
        self.search.returnPressed.connect(self._enter)
        self.search.escaped.connect(self._esc)
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(220)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(lambda v: self.move(0, int(v)))
        self._anim.finished.connect(self._anim_done)
        self.hide()

    def relayout(self):
        s = self.shell.metrics.s
        W, H = self.home.width(), self.home.height()
        self.resize(W, H)
        if not self.is_open:
            self.move(0, H)
        sbh, sbw = int(50 * s), min(int(W * .62), int(720 * s))
        self.search.restyle(sbh, s)
        self.search.setGeometry((W - sbw) // 2, int(10 * s), sbw, sbh)
        top = sbh + int(24 * s)
        self.grid.setGeometry(int(W * .03), top, W - int(W * .06), H - top)

    def reload(self):
        self._filter()

    def _filter(self, *_):
        self.grid.set_apps(self.shell.apps.search(self.search.text()))

    def open(self):
        if self.is_open:
            return
        self.is_open = True
        self.search.clear()
        self.relayout()
        self._filter()
        self.show()
        self.raise_()
        self._anim.stop()
        self._anim.setStartValue(self.home.height())
        self._anim.setEndValue(0)
        self._anim.start()
        self.setFocus()

    def close(self, animate=True):
        if not self.is_open:
            return
        self.is_open = False
        self._anim.stop()
        if animate:
            self._anim.setStartValue(self.y())
            self._anim.setEndValue(self.home.height())
            self._anim.start()
        else:
            self.hide()

    def _anim_done(self):
        if not self.is_open:
            self.hide()

    def _enter(self):
        if self.search.text().strip() and self.grid.apps:
            self.shell.launch(self.grid.apps[0])
            self.close()

    def _esc(self):
        if self.search.text():
            self.search.clear()
            self.setFocus()
        else:
            self.close()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self._esc()
        elif (e.text() and e.text().isprintable() and e.text() != " " and not
              e.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier)):
            self.search.setFocus()
            self.search.setText(self.search.text() + e.text())
        else:
            super().keyPressEvent(e)

    def paintEvent(self, _):
        sh, p = self.shell, QPainter(self)
        sh.wallpaper.ensure(sh.metrics.full.size())
        sh.wallpaper.draw(p, sh.metrics.work.x() - sh.metrics.full.x(), sh.metrics.work.y() - sh.metrics.full.y(),
                          self.width(), self.height())
        p.fillRect(self.rect(), T("overlay"))
