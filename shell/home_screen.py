"""Home screen window: paged icon grid, folders, edit mode with drag & drop, search."""
from PyQt6.QtCore import QEasingCurve, QPoint, QRectF, Qt, QTimer, QVariantAnimation, pyqtSignal
from PyQt6.QtGui import QCursor, QPainter, QPen
from PyQt6.QtWidgets import QLabel, QLineEdit, QMenu, QWidget

from core.window_manager import SHELL_PREFIX
from modules.gestures import TileOwner
from modules.theme import T
from modules.widgets import AA, AL, NOPEN, PageDots, SearchBox, Tile, draw_glyph, dialog_css
from .app_drawer import AppDrawer
from .dialogs import app_menu, confirm
from .dock import DockView


class HomePager(QWidget, TileOwner):
    changed = pyqtSignal(float, int)

    def __init__(self, home):
        super().__init__(home)
        self.home = home
        self.init_owner()
        self.tiles, self.cols, self.rows, self.page, self.offset, self.icon_px = [], 4, 2, 0, 0.0, 64
        self.hl = None
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(240)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(lambda v: self._set_offset(float(v)))
        self._off0 = 0.0
        self._pg0 = 0
        self._wheel = 0.0

    # ---- content ----
    def set_items(self, entries, keep_page=False):
        for t in self.tiles:
            t.hide()
            t.deleteLater()
        labels = self.home.shell.settings.get("show_labels")
        self.tiles = []
        for en in entries:
            t = Tile(en["kind"], en["data"], self.home.shell.icons, self, labels, self)
            t.index, t.edit = en["index"], self.home.edit
            self.tiles.append(t)
        if not keep_page:
            self.page = 0
        self._relayout()

    def set_edit(self, on):
        for t in self.tiles:
            t.edit = on
            t.update()
        self._relayout()

    def count(self):
        cap, n = max(1, self.cols * self.rows), len(self.tiles)
        pages = max(1, -(-n // cap))
        if self.home.edit and n > 0 and n % cap == 0:
            pages += 1
        return pages

    def _relayout(self):
        W, H, ip = self.width(), self.height(), self.icon_px
        if W < 10 or H < 10:
            return
        st = self.home.shell.settings
        c, r = st.get("grid_cols"), st.get("grid_rows")
        self.cols = c if c > 0 else max(3, min(8, int(W // (ip * 1.75))))
        self.rows = r if r > 0 else max(1, min(6, int(H // (ip * 1.75 + 30))))
        self.page = min(self.page, self.count() - 1)
        self.offset = float(self.page * W)
        for t in self.tiles:
            t.icon_px = ip
        self._place()

    def _place(self):
        W, H = self.width(), self.height()
        if W < 10:
            return
        cw, ch, cap = W / self.cols, H / self.rows, self.cols * self.rows
        for i, t in enumerate(self.tiles):
            pg, rem = divmod(i, cap)
            row, col = divmod(rem, self.cols)
            x = pg * W + col * cw - self.offset
            if t.ghosted:              # dragged tile must stay visible (even off-screen) to keep the mouse grab
                t.setGeometry(round(x), round(row * ch), round(cw), round(ch))
                t.show()
            elif not (-cw < x < W):
                t.hide()
            else:
                t.setGeometry(round(x), round(row * ch), round(cw), round(ch))
                t.show()
        self.changed.emit(self.offset / W, self.count())

    def _set_offset(self, v):
        self.offset = v
        self._place()

    def go_to(self, page, animate=True):
        W = self.width()
        page = max(0, min(page, self.count() - 1))
        self.page = page
        target = float(page * W)
        self._anim.stop()
        if animate and abs(target - self.offset) > 1:
            self._anim.setStartValue(self.offset)
            self._anim.setEndValue(target)
            self._anim.start()
        else:
            self._set_offset(target)

    def drop_target(self, pt, kind, src_index):
        W, H = self.width(), self.height()
        cw, ch, cap = W / self.cols, H / self.rows, self.cols * self.rows
        col = min(self.cols - 1, max(0, int(pt.x() // cw)))
        row = min(self.rows - 1, max(0, int(pt.y() // ch)))
        idx = self.page * cap + row * self.cols + col
        rect = QRectF(col * cw, row * ch, cw, ch)
        n = len(self.tiles)
        if idx >= n:
            return {"mode": "append", "index": n, "rect": rect}
        near = abs(pt.x() - (col + .5) * cw) < cw * .22 and abs(pt.y() - (row + .5) * ch) < ch * .25
        if near and kind == "app" and idx != src_index:
            return {"mode": "merge", "index": idx, "rect": rect}
        return {"mode": "before" if pt.x() < (col + .5) * cw else "after", "index": idx, "rect": rect}

    # ---- owner hooks ----
    def on_press(self, tile, g):
        self._off0, self._pg0 = self.offset, self.page
        self._anim.stop()
        self.home.setFocus()

    def on_drag(self, pg):
        if pg.axis != "x":
            return
        W = self.width()
        lo, hi = 0.0, (self.count() - 1) * W
        off = self._off0 - pg.dx
        if off < lo:
            off = lo + (off - lo) * .35
        elif off > hi:
            off = hi + (off - hi) * .35
        self._set_offset(off)

    def on_drag_end(self, r):
        W = self.width() or 1
        if r["axis"] == "x":
            delta = self.offset - self._pg0 * W
            target = self._pg0
            if r["vx"] < -600 or delta > .2 * W:
                target += 1
            elif r["vx"] > 600 or delta < -.2 * W:
                target -= 1
            self.go_to(target)
        else:
            self.go_to(self.page)
            if r["dy"] < -60 or r["vy"] < -700:
                self.home.open_drawer()
            elif r["dy"] > 60 or r["vy"] > 700:
                self.home.shell.show_shade()

    def on_tap(self, tile):
        self.home.tile_tap(tile)

    def on_long(self, tile, g):
        self.home.long_press(tile, g, "home")

    def on_long_move(self, g):
        if self.home.drag:
            self.home.drag_move(g)

    def on_long_end(self, g):
        if self.home.drag:
            self.home.drop(g)

    def on_tap_background(self):
        self.home.background_tap()

    def tile_menu(self, tile, g):
        self.home.tile_menu(tile, g, "home")

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.tile_press(None, e.globalPosition().toPoint())

    def mouseMoveEvent(self, e):
        self.tile_move(e.globalPosition().toPoint())

    def mouseReleaseEvent(self, e):
        self.tile_release(e.globalPosition().toPoint())

    def wheelEvent(self, e):
        import time
        d = e.angleDelta()
        dy = d.y() or d.x()
        if dy and time.monotonic() - self._wheel > .25:
            self._wheel = time.monotonic()
            self.go_to(self.page + (-1 if dy > 0 else 1))

    def resizeEvent(self, _):
        self._relayout()

    def paintEvent(self, _):
        if not self.hl:
            return
        rect, mode = self.hl
        p = QPainter(self)
        p.setRenderHint(AA)
        if mode == "merge":
            p.setPen(QPen(T("accent"), 3))
            p.setBrush(T("tile"))
            p.drawRoundedRect(rect.adjusted(6, 6, -6, -6), 24, 24)
        elif mode in ("before", "after"):
            x = rect.left() + 3 if mode == "before" else rect.right() - 3
            p.setPen(NOPEN)
            p.setBrush(T("accent"))
            p.drawRoundedRect(QRectF(x - 2, rect.top() + rect.height() * .15, 4, rect.height() * .7), 2, 2)
        else:
            p.setPen(QPen(T("accent"), 2, Qt.PenStyle.DashLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(rect.adjusted(8, 8, -8, -8), 24, 24)


class RemoveZone(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.active = False
        self.hide()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(AA)
        p.setPen(NOPEN)
        p.setBrush(T("danger") if self.active else T("surface"))
        p.drawRoundedRect(QRectF(self.rect()), self.height() / 2, self.height() / 2)
        g = self.height() * .5
        draw_glyph(p, "close", QRectF(self.height() * .3, (self.height() - g) / 2, g, g),
                   T("text") if not self.active else T("accent_text"))
        p.setPen(T("text") if not self.active else T("accent_text"))
        p.drawText(self.rect().adjusted(int(self.height() * .9), 0, 0, 0), AL.AlignVCenter | AL.AlignLeft,
                   "Remove from home screen")


class FolderPopup(QWidget, TileOwner):
    def __init__(self, home):
        super().__init__(home)
        self.home, self.index, self.tiles = home, -1, []
        self.init_owner()
        self.title = QLineEdit(self)
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title.editingFinished.connect(self._rename)
        self.panel = QRectF()
        self.hide()

    def open(self, index):
        self.index = index
        self.setGeometry(0, 0, self.home.width(), self.home.height())
        self.reload()
        self.show()
        self.raise_()

    def close_popup(self):
        self.hide()
        self.index = -1

    def reload(self):
        sh = self.home.shell
        items = sh.layout.items
        if not (0 <= self.index < len(items)) or items[self.index]["t"] != "folder":
            self.close_popup()
            return
        f = items[self.index]
        for t in self.tiles:
            t.hide()
            t.deleteLater()
        self.tiles = []
        for aid in f["apps"]:
            a = sh.apps.get(aid)
            if a:
                self.tiles.append(Tile("app", a, sh.icons, self, True, self))
        m, s = sh.metrics, sh.metrics.s
        cols = min(4, max(2, len(self.tiles)))
        rows = -(-len(self.tiles) // cols)
        cw, ch = int(m.icon_px * 1.9), int(m.icon_px * 1.9 + 10)
        pw, ph = cols * cw + int(40 * s), rows * ch + int(110 * s)
        self.panel = QRectF((self.width() - pw) / 2, (self.height() - ph) / 2.2, pw, ph)
        self.title.setStyleSheet(f"QLineEdit{{background:transparent;color:{T.css('text')};border:none;"
                                 f"font-size:{int(22 * s)}px;font-weight:bold;}}"
                                 f"QLineEdit:focus{{background:{T.css('field')};border-radius:12px;}}")
        self.title.setText(f["name"])
        self.title.setGeometry(int(self.panel.x() + 20 * s), int(self.panel.y() + 14 * s), pw - int(40 * s), int(44 * s))
        for i, t in enumerate(self.tiles):
            t.icon_px = m.icon_px
            t.setGeometry(int(self.panel.x() + 20 * s + (i % cols) * cw), int(self.panel.y() + 70 * s + (i // cols) * ch), cw, ch)
            t.show()

    def _rename(self):
        if self.index >= 0:
            self.home.shell.layout.rename_folder(self.index, self.title.text())
            self.home.refresh(keep_folder=True)

    def on_tap(self, tile):
        self.close_popup()
        self.home.launch(tile.data)

    def on_long(self, tile, g):
        if tile:
            app_menu(self.home.shell, tile.data, g, "folder")

    def tile_menu(self, tile, g):
        app_menu(self.home.shell, tile.data, g, "folder")

    def mousePressEvent(self, e):
        if not self.panel.contains(e.position()):
            self.close_popup()
        else:
            self.setFocus()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(AA)
        p.fillRect(self.rect(), T("overlay"))
        p.setPen(QPen(T("panel_border"), 1))
        p.setBrush(T("surface"))
        p.drawRoundedRect(self.panel, 32, 32)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.close_popup()


class HomeScreen(QWidget):
    def __init__(self, shell):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnBottomHint)
        self.shell = shell
        self.setWindowTitle(SHELL_PREFIX + "Home")
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.edit, self.drag, self._hinted = False, None, False
        self.search = SearchBox(self)
        self.pager = HomePager(self)
        self.dots = PageDots(self)
        self.dock = DockView(shell, self)
        self.remove_zone = RemoveZone(self)
        self.ghost = QLabel(self)
        self.ghost.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.ghost.hide()
        self.folder = FolderPopup(self)
        self.drawer = AppDrawer(shell, self)
        self._flip = QTimer(self, singleShot=True, interval=650)
        self._flip.timeout.connect(self._do_flip)
        self._flip_dir = 0
        self.search.textChanged.connect(lambda _: self.refresh())
        self.search.returnPressed.connect(self._search_enter)
        self.search.escaped.connect(self.handle_back)
        self.pager.changed.connect(self.dots.set_state)
        self.dots.selected.connect(self.pager.go_to)

    # ---- building ----
    def refresh(self, keep_folder=False):
        sh, lay = self.shell, self.shell.layout
        txt = self.search.text().strip()
        entries = []
        if txt:
            restrict = (lay.home_ids() | set(lay.dock)) if sh.settings.get("search_scope") == "home" else None
            entries = [{"kind": "app", "data": a, "index": -1} for a in sh.apps.search(txt, restrict)]
            if self.edit:
                self.exit_edit()
        else:
            for i, it in enumerate(lay.items):
                if it["t"] == "app":
                    a = sh.apps.get(it["id"])
                    if a:
                        entries.append({"kind": "app", "data": a, "index": i})
                else:
                    entries.append({"kind": "folder", "index": i, "data": {
                        "name": it["name"], "apps": [a for a in (sh.apps.get(x) for x in it["apps"]) if a]}})
        if not keep_folder:
            self.folder.close_popup()
        self.pager.set_items(entries, keep_page=True)
        self.dock.refresh()
        self.dots.setVisible(sh.settings.get("show_page_dots"))
        self.relayout()
        if keep_folder:
            self.folder.reload()

    def relayout(self):
        sh = self.shell
        m, s = sh.metrics, sh.metrics.s
        W, H = self.width(), self.height()
        sbh, sbw = int(50 * s), min(int(W * .62), int(720 * s))
        self.search.restyle(sbh, s)
        self.search.setGeometry((W - sbw) // 2, int(10 * s), sbw, sbh)
        dw, dh = self.dock.configure()
        self.dock.setGeometry((W - dw) // 2, H - dh - int(10 * s), dw, dh)
        dots_h = int(22 * s)
        self.dots.setGeometry(0, self.dock.y() - dots_h - int(6 * s), W, dots_h)
        top, mg = self.search.geometry().bottom() + int(16 * s), int(W * .04)
        self.pager.icon_px = m.icon_px
        self.pager.setGeometry(mg, top, W - 2 * mg, max(60, self.dots.y() - top - 2))
        rw = int(300 * s)
        self.remove_zone.setGeometry((W - rw) // 2, int(10 * s), rw, sbh)
        self.drawer.relayout()
        self.folder.setGeometry(0, 0, W, H)
        if self.folder.isVisible():
            self.folder.reload()

    def resizeEvent(self, _):
        self.relayout()

    def paintEvent(self, _):
        sh = self.shell
        sh.wallpaper.ensure(sh.metrics.full.size())
        p = QPainter(self)
        sh.wallpaper.draw(p, sh.metrics.work.x() - sh.metrics.full.x(), sh.metrics.work.y() - sh.metrics.full.y(),
                          self.width(), self.height())

    # ---- actions ----
    def launch(self, app):
        self.shell.launch(app)
        if self.search.text():
            self.search.clear()

    def _search_enter(self):
        if self.search.text().strip() and self.pager.tiles:
            t = self.pager.tiles[0]
            if t.kind == "app":
                self.launch(t.data)

    def tile_tap(self, tile):
        if self.edit and self.pager.tiles and tile in self.pager.tiles:
            self.tile_menu(tile, QCursor.pos(), "home")
        elif tile.kind == "app":
            self.launch(tile.data)
        elif tile.kind == "folder":
            self.folder.open(tile.index)

    def tile_menu(self, tile, g, where):
        if tile.kind == "app":
            app_menu(self.shell, tile.data, g, where)
        elif tile.kind == "folder":
            menu = QMenu()
            menu.setStyleSheet(dialog_css(self.shell.metrics.s))
            a_open = menu.addAction("Open / rename")
            a_ungroup = menu.addAction("Ungroup (keep apps on home screen)")
            a_remove = menu.addAction("Remove folder shortcuts")
            chosen = menu.exec(g)
            lay = self.shell.layout
            if chosen == a_open:
                self.folder.open(tile.index)
            elif chosen == a_ungroup:
                lay.dissolve_folder(tile.index)
                self.refresh()
            elif chosen == a_remove:
                for aid in list(lay.items[tile.index]["apps"]):
                    lay.remove_from_home(aid)
                self.refresh()

    def background_tap(self):
        if self.edit:
            self.exit_edit()

    def folder_changed(self):
        if self.folder.isVisible():
            self.folder.reload()

    # ---- edit mode & drag and drop ----
    def enter_edit(self):
        if self.edit or self.search.text():
            return
        self.edit = True
        self.pager.set_edit(True)
        self.dock.set_edit(True)
        if not self._hinted:
            self._hinted = True
            self.shell.toast("Edit mode: drag icons to move them, tap an icon for options, tap empty space when done")

    def exit_edit(self):
        if not self.edit:
            return
        self.edit = False
        self.pager.set_edit(False)
        self.dock.set_edit(False)

    def long_press(self, tile, g, src):
        if self.search.text() and tile:
            self.tile_menu(tile, g, src)
            return
        self.enter_edit()
        if tile and tile.kind in ("app", "folder"):
            self.begin_drag(tile, g, src)

    def begin_drag(self, tile, g, src):
        pm = tile.grab()
        self.ghost.setPixmap(pm)
        self.ghost.resize(pm.size())
        self._goff = QPoint(pm.width() // 2, pm.height() // 2)
        self.ghost.move(self.mapFromGlobal(g) - self._goff)
        self.ghost.show()
        self.ghost.raise_()
        tile.ghosted = True
        tile.update()
        self.drag = {"tile": tile, "kind": tile.kind, "src": src, "index": getattr(tile, "index", -1),
                     "id": tile.data.id if tile.kind == "app" else None, "drop": None}
        self.remove_zone.show()
        self.remove_zone.raise_()
        self.ghost.raise_()

    def drag_move(self, g):
        d = self.drag
        local = self.mapFromGlobal(g)
        self.ghost.move(local - self._goff)
        self.pager.hl = None
        self.dock.slot_hl = None
        self.remove_zone.active = False
        d["drop"] = None
        if self.remove_zone.geometry().contains(local):
            self.remove_zone.active = True
            d["drop"] = ("remove",)
        elif self.dock.geometry().contains(local) and d["kind"] == "app":
            slot = self.dock.slot_at(self.dock.mapFrom(self, local))
            self.dock.slot_hl = slot
            d["drop"] = ("dock", slot)
        elif self.pager.geometry().contains(local):
            t = self.pager.drop_target(self.pager.mapFrom(self, local), d["kind"], d["index"] if d["src"] == "home" else -1)
            self.pager.hl = (t["rect"], t["mode"])
            d["drop"] = ("home", t)
        W = self.width()
        direction = -1 if local.x() < W * .06 else 1 if local.x() > W * .94 else 0
        if direction != self._flip_dir:
            self._flip_dir = direction
            self._flip.stop()
            if direction:
                self._flip.start()
        self.remove_zone.update()
        self.pager.update()
        self.dock.update()

    def _do_flip(self):
        if self.drag and self._flip_dir:
            self.pager.go_to(self.pager.page + self._flip_dir)
            self._flip.start()

    def drop(self, g):
        d, lay, sh = self.drag, self.shell.layout, self.shell
        self.drag = None
        self._flip.stop()
        self._flip_dir = 0
        self.ghost.hide()
        self.remove_zone.hide()
        self.remove_zone.active = False
        self.pager.hl = None
        self.dock.slot_hl = None
        d["tile"].ghosted = False
        d["tile"].update()
        drop, aid, src, si = d["drop"], d["id"], d["src"], d["index"]
        if drop and drop[0] == "remove":
            if src == "dock":
                lay.dock_remove(aid)
            elif d["kind"] == "app":
                lay.remove_from_home(aid)
            else:
                for x in list(lay.items[si]["apps"]):
                    lay.remove_from_home(x)
        elif drop and drop[0] == "dock":
            slot = drop[1]
            if src == "dock":
                cur = lay.dock.index(aid)
                lay.dock_move(aid, slot - 1 if slot > cur else slot)
            elif lay.dock_add(aid, slot, sh.settings.get("dock_max")):
                lay.remove_from_home(aid)
            else:
                sh.toast("The dock is full - remove an app first")
        elif drop and drop[0] == "home":
            t = drop[1]
            mode, idx = t["mode"], t["index"]
            ins = idx if mode == "before" else idx + 1 if mode == "after" else len(lay.items)
            if src == "home":
                if mode == "merge":
                    lay.merge_into(si, idx)
                else:
                    lay.move_item(si, ins - 1 if ins > si else ins)
            else:
                lay.dock_remove(aid)
                if mode == "merge":
                    lay.add_to_home(aid)
                    lay.merge_into(len(lay.items) - 1, idx)
                else:
                    lay.add_to_home(aid, ins)
        self.refresh()

    # ---- drawer / navigation ----
    def open_drawer(self):
        self.drawer.open()

    def reset_state(self):
        self.drawer.close(animate=False)
        self.folder.close_popup()
        self.exit_edit()
        if self.search.text():
            self.search.clear()
        self.pager.go_to(0)
        self.setFocus()

    def handle_back(self):
        """Consume Back/Escape if the home screen has something to close."""
        if self.drawer.is_open:
            self.drawer.close()
        elif self.folder.isVisible():
            self.folder.close_popup()
        elif self.edit:
            self.exit_edit()
        elif self.search.text():
            self.search.clear()
            self.setFocus()
        elif self.pager.page > 0:
            self.pager.go_to(0)
        else:
            return False
        return True

    def keyPressEvent(self, e):
        k, m, K = e.key(), e.modifiers(), Qt.Key
        if k == K.Key_Escape:
            self.handle_back()
        elif k in (K.Key_Left, K.Key_PageUp):
            self.pager.go_to(self.pager.page - 1)
        elif k in (K.Key_Right, K.Key_PageDown):
            self.pager.go_to(self.pager.page + 1)
        elif k == K.Key_Up:
            self.open_drawer()
        elif k == K.Key_F5:
            self.shell.refresh_apps()
        elif k == K.Key_Q and m & Qt.KeyboardModifier.ControlModifier:
            self.shell.quit()
        elif (e.text() and e.text().isprintable() and e.text() != " " and not
              m & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier | Qt.KeyboardModifier.MetaModifier)):
            self.search.setFocus()
            self.search.setText(self.search.text() + e.text())
        else:
            super().keyPressEvent(e)

    def mousePressEvent(self, e):
        self.setFocus()
