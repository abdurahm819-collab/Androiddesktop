"""Recent applications: real X11 windows (via wmctrl), preview thumbnails, switch / close / clear all."""
from PyQt6.QtCore import QEasingCurve, QRectF, Qt, QVariantAnimation
from PyQt6.QtGui import QFont, QFontMetrics, QPainter

from core.window_manager import match_app
from modules.gestures import PointerGesture
from modules.theme import T
from modules.widgets import AA, AL, NOPEN, draw_glyph
from .base import OverlayWindow


class RecentApps(OverlayWindow):
    def __init__(self, shell):
        super().__init__(shell, "Recents", "work")
        self.pg = PointerGesture(self, long_ms=10 ** 6, slop=10)
        self.cards, self.scroll, self.off_y, self._s0 = [], 0.0, {}, 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(350)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(lambda v: self._set_scroll(float(v)))

    def present(self):
        self.shell.capture_active_preview()           # must happen before this window covers the screen
        wins = self.shell.wm.list_windows()
        active = self.shell.wm.active()
        wins.sort(key=lambda w: w.id != active)       # active window first, then newest-created first
        rest = [w for w in wins if w.id != active][::-1]
        wins = [w for w in wins if w.id == active] + rest
        self.cards = []
        for w in wins:
            app = match_app(w, self.shell.apps.apps)
            self.cards.append({"win": w, "app": app, "pm": self.shell.previews.get(w.id)})
        self.scroll, self.off_y = 0.0, {}
        super().present()

    # ---- geometry ----
    def metrics(self):
        s, W, H = self.shell.metrics.s, self.width(), self.height()
        cw = int(min(W * .36, 420 * s))
        ch = int(min(H * .62, cw * 1.3))
        gap = int(24 * s)
        return s, W, H, cw, ch, gap

    def max_scroll(self):
        s, W, H, cw, ch, gap = self.metrics()
        total = len(self.cards) * (cw + gap) - gap
        return max(0, total - W + int(48 * s))

    def card_rect(self, i):
        s, W, H, cw, ch, gap = self.metrics()
        total = len(self.cards) * (cw + gap) - gap
        x0 = (W - total) / 2 if total + 48 * s <= W else 24 * s
        return QRectF(x0 + i * (cw + gap) - self.scroll, (H - ch) / 2 - 24 * s + self.off_y.get(i, 0), cw, ch)

    def clear_rect(self):
        s, W, H, *_ = self.metrics()
        return QRectF((W - 180 * s) / 2, H - 76 * s, 180 * s, 48 * s)

    def hit(self, x, y):
        for i in range(len(self.cards)):
            r = self.card_rect(i)
            if r.contains(x, y):
                s = self.shell.metrics.s
                if QRectF(r.right() - 44 * s, r.y(), 44 * s, 44 * s).contains(x, y):
                    return i, "close"
                return i, "card"
        return None, None

    def _set_scroll(self, v):
        self.scroll = v
        self.update()

    # ---- painting ----
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(AA)
        self.paint_backdrop(p)
        s, W, H, cw, ch, gap = self.metrics()
        f = QFont(self.font())
        if not self.cards:
            f.setPixelSize(int(22 * s))
            p.setFont(f)
            p.setPen(T("text2"))
            p.drawText(self.rect(), AL.AlignCenter, "No recent apps")
            return
        for i, c in enumerate(self.cards):
            r = self.card_rect(i)
            if r.right() < 0 or r.left() > W:
                continue
            p.setOpacity(max(.25, 1 + self.off_y.get(i, 0) / (H * .6)))
            p.setPen(NOPEN)
            p.setBrush(T("card"))
            p.drawRoundedRect(r, 26 * s, 26 * s)
            head = 48 * s
            app, win = c["app"], c["win"]
            ic = int(30 * s)
            pm = self.shell.icons.pixmap(app, ic) if app else self.shell.icons.by_name("", ic, win.title or win.wm_class)
            p.drawPixmap(int(r.x() + 14 * s), int(r.y() + (head - ic) / 2), pm)
            f.setPixelSize(int(15 * s))
            f.setBold(True)
            p.setFont(f)
            p.setPen(T("text"))
            title = app.name if app else (win.title or win.wm_class)
            p.drawText(QRectF(r.x() + 54 * s, r.y(), r.width() - 106 * s, head), AL.AlignVCenter | AL.AlignLeft,
                       QFontMetrics(f).elidedText(title, Qt.TextElideMode.ElideRight, int(r.width() - 106 * s)))
            draw_glyph(p, "close", QRectF(r.right() - 38 * s, r.y() + 10 * s, 28 * s, 28 * s), T("text2"))
            area = QRectF(r.x() + 12 * s, r.y() + head, r.width() - 24 * s, r.height() - head - 12 * s)
            p.setBrush(T("field"))
            p.drawRoundedRect(area, 16 * s, 16 * s)
            if c["pm"] is not None and not win.hidden:
                p.save()
                p.setClipRect(area)
                spm = c["pm"].scaledToWidth(int(area.width()), Qt.TransformationMode.SmoothTransformation)
                p.drawPixmap(int(area.x()), int(area.y()), spm)
                p.restore()
            else:
                big = int(min(area.width(), area.height()) * .4)
                pm2 = self.shell.icons.pixmap(app, big) if app else self.shell.icons.by_name("", big, title)
                p.drawPixmap(int(area.center().x() - big / 2), int(area.center().y() - big / 2 - 8 * s), pm2)
                f.setPixelSize(int(12 * s))
                f.setBold(False)
                p.setFont(f)
                p.setPen(T("text2"))
                p.drawText(QRectF(area.x(), area.bottom() - 28 * s, area.width(), 22 * s), AL.AlignCenter,
                           "Minimised" if win.hidden else "No preview yet")
            p.setOpacity(1)
        cr = self.clear_rect()
        p.setPen(NOPEN)
        p.setBrush(T("accent"))
        p.drawRoundedRect(cr, 24 * s, 24 * s)
        f.setPixelSize(int(16 * s))
        f.setBold(True)
        p.setFont(f)
        p.setPen(T("accent_text"))
        p.drawText(cr, AL.AlignCenter, "Close all")

    # ---- interaction ----
    def mousePressEvent(self, e):
        self._anim.stop()
        i, part = self.hit(e.position().x(), e.position().y())
        self.pg.press(int(e.position().x()), int(e.position().y()), (i, part))
        self._s0 = self.scroll

    def mouseMoveEvent(self, e):
        if self.pg.move(int(e.position().x()), int(e.position().y())):
            i = self.pg.target[0] if self.pg.target else None
            if self.pg.axis == "x":
                self._set_scroll(max(-80.0, min(self.max_scroll() + 80.0, self._s0 - self.pg.dx)))
            elif i is not None:
                self.off_y[i] = min(0, self.pg.dy)
                self.update()

    def mouseReleaseEvent(self, e):
        x, y = e.position().x(), e.position().y()
        r = self.pg.release(int(x), int(y))
        i, part = r["target"] if r["target"] else (None, None)
        if r["moved"]:
            if r["axis"] == "y" and i is not None:
                if r["dy"] < -90 or r["vy"] < -700:
                    self.close_card(i)
                else:
                    self.off_y.pop(i, None)
                    self.update()
            elif r["axis"] == "x":
                tgt = max(0.0, min(float(self.max_scroll()), self.scroll - r["vx"] * .3))
                self._anim.setStartValue(self.scroll)
                self._anim.setEndValue(tgt)
                self._anim.start()
            return
        if self.clear_rect().contains(x, y) and self.cards:
            self.close_all()
        elif part == "close":
            self.close_card(i)
        elif part == "card":
            self.dismiss()
            self.shell.wm.activate(self.cards[i]["win"].id)
        else:
            self.dismiss()

    def wheelEvent(self, e):
        self._set_scroll(max(0.0, min(float(self.max_scroll()), self.scroll - (e.angleDelta().y() or e.angleDelta().x()))))

    def close_card(self, i):
        c = self.cards.pop(i)
        self.off_y = {}
        self.shell.wm.close(c["win"].id)               # polite close request; never kills a process
        self.shell.previews.pop(c["win"].id, None)
        self.scroll = min(self.scroll, float(self.max_scroll()))
        self.update()

    def close_all(self):
        n = len(self.cards)
        for c in self.cards:
            self.shell.wm.close(c["win"].id)
            self.shell.previews.pop(c["win"].id, None)
        self.cards = []
        self.update()
        self.shell.toast(f"Asked {n} window(s) to close")
        self.dismiss()
