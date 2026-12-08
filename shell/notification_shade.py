"""Notification shade: clock, quick settings and the real notification list."""
from PyQt6.QtCore import QDate, QRect, QRectF, Qt, QTime, QTimer
from PyQt6.QtGui import QFont, QPainter
from PyQt6.QtWidgets import (QHBoxLayout, QLabel, QPushButton, QScrollArea, QScroller, QVBoxLayout, QWidget)

import time

from modules.gestures import PointerGesture
from modules.theme import T
from modules.widgets import AA, AL, NOPEN, PaintButton, dialog_css
from .base import OverlayWindow
from .quick_settings import QuickSettings


class NotificationCard(QWidget):
    def __init__(self, shell, n, parent=None):
        super().__init__(parent)
        self.shell, self.n, self.expanded = shell, n, False
        s = shell.metrics.s
        self.setObjectName("card")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setStyleSheet(f"QWidget#card{{background:{T.css('card')};border-radius:{int(22 * s)}px;}}"
                           f"QLabel{{background:transparent;}}")
        outer = QHBoxLayout(self)
        outer.setContentsMargins(*(int(16 * s),) * 4)
        icon = QLabel()
        icon.setPixmap(shell.icons.by_name(n.icon, int(40 * s), n.app))
        icon.setFixedSize(int(40 * s), int(40 * s))
        icon.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        outer.addWidget(icon, 0, Qt.AlignmentFlag.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(int(3 * s))
        head = QLabel(f"{n.app}  \u00b7  {time.strftime('%H:%M', time.localtime(n.time))}")
        head.setStyleSheet(f"color:{T.css('text2')};font-size:{int(12 * s)}px;")
        self.summary = QLabel(n.summary)
        self.summary.setStyleSheet(f"color:{T.css('text')};font-size:{int(16 * s)}px;font-weight:bold;")
        self.summary.setWordWrap(True)
        self.body = QLabel(n.body)
        self.body.setWordWrap(True)
        self.body.setStyleSheet(f"color:{T.css('text2')};font-size:{int(14 * s)}px;")
        self.line_h = int(20 * s)
        self.body.setMaximumHeight(self.line_h * 2)
        for w in (head, self.summary, self.body):
            w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            col.addWidget(w)
        self.actions = QWidget()
        arow = QHBoxLayout(self.actions)
        arow.setContentsMargins(0, int(6 * s), 0, 0)
        for key, label in n.actions:
            b = QPushButton(label)
            b.setStyleSheet(dialog_css(s))
            b.clicked.connect(lambda _=False, k=key: shell.notifs.invoke(n.id, k))
            arow.addWidget(b)
        arow.addStretch()
        self.actions.setVisible(False)
        col.addWidget(self.actions)
        outer.addLayout(col, 1)
        x = PaintButton("close", self)
        x.setFixedSize(int(36 * s), int(36 * s))
        x.col = T("text2")
        x.clicked.connect(lambda: shell.notifs.dismiss(n.id))
        outer.addWidget(x, 0, Qt.AlignmentFlag.AlignTop)

    def mouseReleaseEvent(self, e):
        self.expanded = not self.expanded
        self.body.setMaximumHeight(16777215 if self.expanded else self.line_h * 2)
        self.actions.setVisible(self.expanded and bool(self.n.actions))
        self.updateGeometry()


class NotificationShade(OverlayWindow):
    def __init__(self, shell):
        super().__init__(shell, "Shade", "above_nav")
        self.pg = PointerGesture(self, long_ms=10 ** 6, slop=10)
        self.qs = QuickSettings(shell, self)
        self.chev = PaintButton("chevron", self)
        self.chev.clicked.connect(self.toggle_expand)
        self.gear, self.power = PaintButton("gear", self, True), PaintButton("power", self, True)
        self.gear.clicked.connect(lambda: (self.dismiss(), shell.open_settings()))
        self.power.clicked.connect(lambda: (self.dismiss(), shell.show_power()))
        self.clear = QPushButton("Clear all", self)
        self.clear.clicked.connect(shell.notifs.clear_all)
        self.scroll = QScrollArea(self)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        QScroller.grabGesture(self.scroll.viewport(), QScroller.ScrollerGestureType.LeftMouseButtonGesture)
        self.holder = QWidget()
        self.vbox = QVBoxLayout(self.holder)
        self.vbox.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll.setWidget(self.holder)
        self.empty = QLabel(self)
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setWordWrap(True)
        self._tick = QTimer(self)
        self._tick.timeout.connect(self.update)
        shell.notifs.changed.connect(self._notifs_changed)
        self._list_y = 0

    def present(self, expanded=None):
        if expanded is not None:
            self.qs.expanded = expanded
        self.qs.refresh()
        self.rebuild()
        super().present()
        self.relayout()
        self._tick.start(30000)

    def dismiss(self):
        self._tick.stop()
        super().dismiss()

    def toggle_expand(self):
        self.qs.set_expanded(not self.qs.expanded)
        self.relayout()

    def _notifs_changed(self):
        if self.isVisible():
            self.rebuild()
        self.shell.status.update()

    def rebuild(self):
        s = self.shell.metrics.s
        self.setStyleSheet(dialog_css(s) + "QScrollArea,QScrollArea>QWidget>QWidget{background:transparent;}")
        while self.vbox.count():
            w = self.vbox.takeAt(0).widget()
            if w:
                w.deleteLater()
        items = self.shell.notifs.items
        for n in items:
            self.vbox.addWidget(NotificationCard(self.shell, n))
        self.clear.setVisible(bool(items))
        ok = self.shell.notifs.ok
        self.empty.setStyleSheet(f"color:{T.css('text2')};font-size:{int(15 * s)}px;")
        self.empty.setText("" if items else "No notifications" if ok else self.shell.notifs.status +
                           "\n(another notification daemon may be running)")
        self.empty.setVisible(not items)

    def relayout(self):
        s, W, H = self.shell.metrics.s, self.width(), self.height()
        cw = min(W - int(32 * s), int(820 * s))
        x, y = (W - cw) // 2, int(20 * s)
        self.col_x, self.col_w = x, cw
        bs = int(46 * s)
        self.power.setGeometry(x + cw - bs, y, bs, bs)
        self.gear.setGeometry(x + cw - 2 * bs - int(8 * s), y, bs, bs)
        y += int(92 * s)
        self.qs.setGeometry(x, y, cw, self.qs.preferred_height())
        self.qs.relayout()
        y += self.qs.height() + int(6 * s)
        self.chev.setGeometry(x + (cw - bs) // 2, y, bs, int(30 * s))
        self.chev.glyph = "chevron_up" if self.qs.expanded else "chevron"
        self.chev.update()
        y += int(36 * s)
        self._list_y = y
        self.clear.setGeometry(x + cw - int(120 * s), y, int(120 * s), int(36 * s))
        y += int(44 * s)
        self.scroll.setGeometry(x, y, cw, max(60, H - y - int(12 * s)))
        self.empty.setGeometry(x, y, cw, int(120 * s))

    def mousePressEvent(self, e):
        self.pg.press(int(e.position().x()), int(e.position().y()))

    def mouseMoveEvent(self, e):
        self.pg.move(int(e.position().x()), int(e.position().y()))

    def mouseReleaseEvent(self, e):
        r = self.pg.release(int(e.position().x()), int(e.position().y()))
        if r["moved"] and r["axis"] == "y":
            if r["dy"] < -60 or r["vy"] < -600:
                self.dismiss()
            elif r["dy"] > 60 and not self.qs.expanded:
                self.toggle_expand()
        elif not r["moved"] and e.position().y() > self.scroll.geometry().bottom():
            self.dismiss()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(AA)
        self.paint_backdrop(p)
        s = self.shell.metrics.s
        f = QFont(self.font())
        f.setPixelSize(int(46 * s))
        p.setFont(f)
        p.setPen(T("text"))
        x = getattr(self, "col_x", 0)
        t = QTime.currentTime().toString("HH:mm" if self.shell.settings.get("clock_24h") else "h:mm AP")
        p.drawText(QRect(x, int(18 * s), int(400 * s), int(56 * s)), AL.AlignLeft | AL.AlignVCenter, t)
        f.setPixelSize(int(16 * s))
        p.setFont(f)
        p.setPen(T("text2"))
        p.drawText(QRect(x, int(70 * s), int(500 * s), int(22 * s)), AL.AlignLeft, QDate.currentDate().toString("dddd, d MMMM"))
        f.setPixelSize(int(18 * s))
        f.setBold(True)
        p.setFont(f)
        p.setPen(T("text"))
        p.drawText(QRect(x, self._list_y, int(300 * s), int(36 * s)), AL.AlignLeft | AL.AlignVCenter, "Notifications")
