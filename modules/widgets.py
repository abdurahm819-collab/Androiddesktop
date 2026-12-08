"""Reusable painted widgets: vector glyphs, Tile, Slider, PageDots, SearchBox, PaintButton."""
import math
import time

from PyQt6.QtCore import QPointF, QRect, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import (QAction, QColor, QFont, QFontMetrics, QIcon, QPainter, QPainterPath, QPalette,
                         QPen, QPixmap, QPolygonF)
from PyQt6.QtWidgets import QLineEdit, QWidget

from .theme import T

AA = QPainter.RenderHint.Antialiasing
SM = QPainter.RenderHint.SmoothPixmapTransform
NOPEN, NOBRUSH = Qt.PenStyle.NoPen, Qt.BrushStyle.NoBrush
AL = Qt.AlignmentFlag


def poly(*pts):
    return QPolygonF([QPointF(x, y) for x, y in pts])


def draw_glyph(p, kind, r, col):
    """Vector icons for system UI (no external icon files needed)."""
    p.save()
    p.setRenderHint(AA)
    s = min(r.width(), r.height()) / 2
    cx, cy = r.center().x(), r.center().y()
    pen = QPen(col, max(1.6, s * 0.17), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(NOBRUSH)
    fill = lambda: (p.setBrush(col), p.setPen(NOPEN))
    arc = lambda rect, a, b: p.drawArc(rect, int(a * 16), int(b * 16))
    if kind == "back":
        fill(); p.drawPolygon(poly((cx + s * .5, cy - s * .7), (cx + s * .5, cy + s * .7), (cx - s * .6, cy)))
    elif kind == "home":
        p.drawEllipse(QPointF(cx, cy), s * .6, s * .6)
    elif kind == "recents":
        p.drawRoundedRect(QRectF(cx - s * .55, cy - s * .55, s * 1.1, s * 1.1), s * .2, s * .2)
    elif kind == "wifi":
        for rad in (.95, .62, .3):
            arc(QRectF(cx - s * rad, cy + s * .55 - s * rad, 2 * s * rad, 2 * s * rad), 45, 90)
        fill(); p.drawEllipse(QPointF(cx, cy + s * .55), s * .1, s * .1)
    elif kind == "bluetooth":
        p.drawPolyline(poly((cx - s * .5, cy - s * .45), (cx + s * .5, cy + s * .45), (cx, cy + s * .9),
                            (cx, cy - s * .9), (cx + s * .5, cy - s * .45), (cx - s * .5, cy + s * .45)))
    elif kind in ("volume", "mute"):
        fill(); p.drawPolygon(poly((cx - s * .85, cy - s * .3), (cx - s * .45, cy - s * .3), (cx, cy - s * .75),
                                   (cx, cy + s * .75), (cx - s * .45, cy + s * .3), (cx - s * .85, cy + s * .3)))
        p.setPen(pen); p.setBrush(NOBRUSH)
        if kind == "volume":
            arc(QRectF(cx - s * .35, cy - s * .45, s * .9, s * .9), -50, 100)
            arc(QRectF(cx - s * .45, cy - s * .8, s * 1.4, s * 1.6), -50, 100)
        else:
            p.drawLine(QPointF(cx + s * .2, cy - s * .35), QPointF(cx + s * .8, cy + s * .35))
            p.drawLine(QPointF(cx + s * .2, cy + s * .35), QPointF(cx + s * .8, cy - s * .35))
    elif kind in ("sun", "gear"):
        p.drawEllipse(QPointF(cx, cy), s * (.34 if kind == "sun" else .38), s * (.34 if kind == "sun" else .38))
        for i in range(8):
            a = i * math.pi / 4
            p.drawLine(QPointF(cx + math.cos(a) * s * .6, cy + math.sin(a) * s * .6),
                       QPointF(cx + math.cos(a) * s * .9, cy + math.sin(a) * s * .9))
    elif kind == "moon":
        a, b = QPainterPath(), QPainterPath()
        a.addEllipse(QPointF(cx, cy), s * .75, s * .75)
        b.addEllipse(QPointF(cx + s * .45, cy - s * .3), s * .65, s * .65)
        fill(); p.drawPath(a.subtracted(b))
    elif kind == "plane":
        half = [(0, -.95), (.18, -.25), (.95, .2), (.95, .4), (.18, .15), (.12, .65), (.4, .85), (.4, .95), (0, .85)]
        fill(); p.drawPolygon(poly(*[(cx + x * s, cy + y * s) for x, y in half],
                                   *[(cx - x * s, cy + y * s) for x, y in reversed(half)]))
    elif kind == "power":
        arc(QRectF(cx - s * .65, cy - s * .55, s * 1.3, s * 1.3), 120, 300)
        p.drawLine(QPointF(cx, cy - s * .85), QPointF(cx, cy - s * .1))
    elif kind == "lock":
        p.drawRoundedRect(QRectF(cx - s * .55, cy - s * .1, s * 1.1, s * .85), s * .15, s * .15)
        arc(QRectF(cx - s * .35, cy - s * .8, s * .7, s * .9), 0, 180)
    elif kind == "bell":
        arc(QRectF(cx - s * .55, cy - s * .8, s * 1.1, s * 1.1), 0, 180)
        p.drawLine(QPointF(cx - s * .55, cy - s * .25), QPointF(cx - s * .75, cy + s * .4))
        p.drawLine(QPointF(cx + s * .55, cy - s * .25), QPointF(cx + s * .75, cy + s * .4))
        p.drawLine(QPointF(cx - s * .75, cy + s * .4), QPointF(cx + s * .75, cy + s * .4))
        p.drawPoint(QPointF(cx, cy + s * .7))
    elif kind == "refresh":
        d = s * 1.4
        arc(QRectF(cx - d / 2, cy - d / 2, d, d), 60, 270)
        th = math.radians(330)
        px, py = cx + d / 2 * math.cos(th), cy - d / 2 * math.sin(th)
        tx, ty, nx, ny, k = -math.sin(th), -math.cos(th), math.cos(th), -math.sin(th), d * .3
        fill(); p.drawPolygon(poly((px + tx * k, py + ty * k), (px + nx * k * .8, py + ny * k * .8),
                                   (px - nx * k * .8, py - ny * k * .8)))
    elif kind == "close":
        p.drawLine(QPointF(cx - s * .55, cy - s * .55), QPointF(cx + s * .55, cy + s * .55))
        p.drawLine(QPointF(cx - s * .55, cy + s * .55), QPointF(cx + s * .55, cy - s * .55))
    elif kind == "clear":
        for i, wd in enumerate((.9, .65, .4)):
            p.drawLine(QPointF(cx - s * wd, cy - s * .55 + i * s * .55), QPointF(cx + s * wd, cy - s * .55 + i * s * .55))
    elif kind == "chevron":
        p.drawPolyline(poly((cx - s * .6, cy - s * .25), (cx, cy + s * .35), (cx + s * .6, cy - s * .25)))
    elif kind == "chevron_up":
        p.drawPolyline(poly((cx - s * .6, cy + s * .25), (cx, cy - s * .35), (cx + s * .6, cy + s * .25)))
    elif kind == "grid":
        fill()
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                p.drawEllipse(QPointF(cx + i * s * .55, cy + j * s * .55), s * .17, s * .17)
    elif kind == "search":
        p.drawEllipse(QRectF(cx - s * .7, cy - s * .7, s * 1.1, s * 1.1))
        p.drawLine(QPointF(cx + s * .15, cy + s * .15), QPointF(cx + s * .8, cy + s * .8))
    elif kind == "info":
        p.drawEllipse(QPointF(cx, cy), s * .8, s * .8)
        p.drawLine(QPointF(cx, cy - s * .05), QPointF(cx, cy + s * .4))
        p.drawPoint(QPointF(cx, cy - s * .38))
    p.restore()


def shadow_text(p, rect, flags, text, col=None):
    p.setPen(QColor(0, 0, 0, 150))
    p.drawText(rect.translated(1, 1), flags, text)
    p.setPen(col or T("text"))
    p.drawText(rect, flags, text)


class Tile(QWidget):
    """App / folder / drawer-button icon with label. All pointer logic is delegated to `owner`."""

    def __init__(self, kind, data, icons, owner, labeled=True, parent=None):
        super().__init__(parent)
        self.kind, self.data, self.icons, self.owner, self.labeled = kind, data, icons, owner, labeled
        self.icon_px, self.down, self.edit, self.pressed, self.ghosted = 64, False, False, False, False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        if not labeled and kind == "app":
            self.setToolTip(data.name)

    @property
    def title(self):
        return self.data.name if self.kind == "app" else self.data["name"] if self.kind == "folder" else "Apps"

    def mousePressEvent(self, e):
        g = e.globalPosition().toPoint()
        if e.button() == Qt.MouseButton.LeftButton:
            self.pressed = self.down = True          # `pressed`: keep forwarding events; `down`: visual only
            self.update()
            self.owner.tile_press(self, g)
        elif e.button() == Qt.MouseButton.RightButton:
            self.owner.tile_menu(self, g)

    def mouseMoveEvent(self, e):
        if self.pressed:
            self.owner.tile_move(e.globalPosition().toPoint())
            if self.down and (self.owner.pg.moved or self.owner.pg.long_fired):
                self.down = False
                self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.pressed:
            self.pressed = self.down = False
            self.update()
            self.owner.tile_release(e.globalPosition().toPoint())

    def paintEvent(self, _):
        if self.ghosted:          # being dragged: stay alive (keeps the mouse grab) but draw nothing
            return
        p = QPainter(self)
        p.setRenderHints(AA | SM)
        w, h, isz = self.width(), self.height(), self.icon_px
        back = int(isz * 1.12)
        lab_h = int(isz * 0.34) if self.labeled else 0
        gap = int(isz * 0.1) if self.labeled else 0
        top = max(0, (h - (back + gap + lab_h)) // 2)
        x = (w - back) / 2
        rect = QRectF(x, top, back, back)
        p.setPen(NOPEN)
        p.setBrush(T("tile_press") if self.down else T("tile_edit") if self.edit else T("tile"))
        if self.kind == "drawer":
            p.drawEllipse(rect)
            draw_glyph(p, "grid", rect.adjusted(back * .22, back * .22, -back * .22, -back * .22), T("text"))
            return
        p.drawRoundedRect(rect, back * 0.28, back * 0.28)
        if self.kind == "app":
            pm = self.icons.pixmap(self.data, int(isz * 0.8))
            p.drawPixmap(int(x + (back - pm.width()) / 2), int(top + (back - pm.height()) / 2), pm)
        else:                                            # folder: 2x2 preview
            mini = int(back * 0.36)
            for i, a in enumerate(self.data["apps"][:4]):
                px = x + back * 0.1 + (i % 2) * (mini + back * 0.08)
                py = top + back * 0.1 + (i // 2) * (mini + back * 0.08)
                p.drawPixmap(int(px), int(py), self.icons.pixmap(a, mini))
        if self.labeled:
            f = QFont(self.font())
            f.setPixelSize(max(11, int(isz * 0.19)))
            p.setFont(f)
            txt = QFontMetrics(f).elidedText(self.title, Qt.TextElideMode.ElideRight, w - 8)
            shadow_text(p, QRect(4, top + back + gap, w - 8, lab_h), AL.AlignHCenter | AL.AlignTop, txt)


class Slider(QWidget):
    valueChanged = pyqtSignal(int)      # throttled while dragging
    released = pyqtSignal(int)

    def __init__(self, glyph, parent=None):
        super().__init__(parent)
        self.glyph, self._v, self._last, self.enabled_ = glyph, 0, 0.0, True
        self.setMinimumHeight(40)

    def set_value(self, v):
        self._v = max(0, min(100, int(v)))
        self.update()

    def value(self):
        return self._v

    def set_enabled(self, on):
        self.enabled_ = on
        self.setEnabled(on)
        self.update()

    def _set_from(self, x):
        self._v = max(0, min(100, round(100 * x / max(1, self.width()))))
        self.update()

    def mousePressEvent(self, e):
        self._set_from(e.position().x())
        self.valueChanged.emit(self._v)

    def mouseMoveEvent(self, e):
        self._set_from(e.position().x())
        if time.monotonic() - self._last > 0.1:
            self._last = time.monotonic()
            self.valueChanged.emit(self._v)

    def mouseReleaseEvent(self, e):
        self._set_from(e.position().x())
        self.released.emit(self._v)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(AA)
        h, w = self.height(), self.width()
        p.setPen(NOPEN)
        p.setBrush(T("field"))
        p.drawRoundedRect(QRectF(0, 0, w, h), h / 2, h / 2)
        if self.enabled_ and self._v > 0:
            p.setBrush(T("accent"))
            p.save()
            path = QPainterPath()
            path.addRoundedRect(QRectF(0, 0, w, h), h / 2, h / 2)
            p.setClipPath(path)
            p.drawRect(QRectF(0, 0, w * self._v / 100, h))
            p.restore()
        col = T("accent_text") if self.enabled_ and self._v > 8 else T("text")
        draw_glyph(p, self.glyph, QRectF(h * .25, h * .25, h * .5, h * .5), col)


class PaintButton(QWidget):
    clicked = pyqtSignal()

    def __init__(self, glyph, parent=None, circle=False):
        super().__init__(parent)
        self.glyph, self.circle, self.down, self.col = glyph, circle, False, None
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, e):
        self.down = True
        self.update()

    def mouseReleaseEvent(self, e):
        was, self.down = self.down, False
        self.update()
        if was and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(AA)
        r = QRectF(self.rect())
        if self.down:
            p.setPen(NOPEN)
            p.setBrush(T("tile_press"))
            p.drawEllipse(r.adjusted(2, 2, -2, -2)) if self.circle else p.drawRoundedRect(r, 14, 14)
        draw_glyph(p, self.glyph, r.adjusted(r.width() * .28, r.height() * .28, -r.width() * .28, -r.height() * .28),
                   self.col or T("bar_text"))


class PageDots(QWidget):
    selected = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.n, self.pos = 1, 0.0

    def set_state(self, pos, n):
        self.pos, self.n = pos, n
        self.update()

    def _geo(self):
        r = self.height() * 0.17
        gap = r * 3.4
        return r, gap, self.width() / 2 - (self.n - 1) * gap / 2

    def paintEvent(self, _):
        if self.n <= 1:
            return
        p = QPainter(self)
        p.setRenderHint(AA)
        p.setPen(NOPEN)
        r, gap, x0 = self._geo()
        base = T("text")
        for i in range(self.n):
            k = 1 - min(1.0, abs(i - self.pos))
            p.setBrush(QColor(base.red(), base.green(), base.blue(), int(110 + 145 * k)))
            rad = r * (1 + 0.45 * k)
            p.drawEllipse(QPointF(x0 + i * gap, self.height() / 2), rad, rad)

    def mousePressEvent(self, e):
        if self.n > 1:
            _, gap, x0 = self._geo()
            self.selected.emit(max(0, min(self.n - 1, round((e.position().x() - x0) / gap))))


def _magnifier(size):
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    draw_glyph(p, "search", QRectF(0, 0, size, size), T("text2"))
    p.end()
    return pm


class SearchBox(QLineEdit):
    escaped = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setPlaceholderText("Search apps")
        self._act = QAction(QIcon(_magnifier(22)), "", self)
        self.addAction(self._act, QLineEdit.ActionPosition.LeadingPosition)
        self.restyle(48, 1.0)

    def restyle(self, h, s):
        pal = self.palette()
        pal.setColor(QPalette.ColorRole.PlaceholderText, T("text2"))
        self.setPalette(pal)
        self._act.setIcon(QIcon(_magnifier(int(22 * s))))
        self.setStyleSheet(
            f"QLineEdit{{background:{T.css('panel')};color:{T.css('text')};border:1px solid {T.css('panel_border')};"
            f"border-radius:{h // 2}px;padding:0 {int(16 * s)}px;font-size:{int(16 * s)}px;"
            f"selection-background-color:{T.css('accent')};}}"
            f"QLineEdit:focus{{border:1px solid {T.css('accent')};}}")

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.escaped.emit()
        else:
            super().keyPressEvent(e)


def dialog_css(s=1.0):
    """Stylesheet for dialogs, menus and Qt standard widgets in the current theme."""
    f = int(15 * s)
    return (f"QDialog,QMessageBox,QWidget#panel{{background:{T.css('surface')};color:{T.css('text')};}}"
            f"QLabel{{color:{T.css('text')};font-size:{f}px;}}"
            f"QPushButton{{background:{T.css('field')};color:{T.css('text')};border:none;border-radius:{int(18 * s)}px;"
            f"padding:{int(10 * s)}px {int(22 * s)}px;font-size:{f}px;}}"
            f"QPushButton:hover{{background:{T.css('tile_press')};}}"
            f"QPushButton#primary{{background:{T.css('accent')};color:{T.css('accent_text')};}}"
            f"QPushButton#danger{{background:{T.css('danger')};color:white;}}"
            f"QLineEdit{{background:{T.css('field')};color:{T.css('text')};border-radius:{int(14 * s)}px;padding:{int(8 * s)}px;"
            f"font-size:{f}px;}}"
            f"QMenu{{background:{T.css('surface')};color:{T.css('text')};border:1px solid {T.css('panel_border')};"
            f"border-radius:{int(14 * s)}px;padding:{int(6 * s)}px;font-size:{f}px;}}"
            f"QMenu::item{{padding:{int(10 * s)}px {int(28 * s)}px;border-radius:{int(10 * s)}px;}}"
            f"QMenu::item:selected{{background:{T.css('accent')};color:{T.css('accent_text')};}}"
            f"QMenu::separator{{height:1px;background:{T.css('panel_border')};margin:6px 10px;}}")
