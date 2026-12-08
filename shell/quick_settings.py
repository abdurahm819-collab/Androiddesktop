"""Quick-settings panel. Every tile talks to a real Linux backend or is shown as unavailable."""
from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QFont, QFontMetrics, QPainter
from PyQt6.QtWidgets import QLabel, QWidget

from modules.theme import T
from modules.widgets import AA, AL, NOPEN, Slider, draw_glyph


class QuickSettings(QWidget):
    TILES = [("wifi", "wifi", "Wi-Fi"), ("bluetooth", "bluetooth", "Bluetooth"), ("night", "moon", "Night light"),
             ("mute", "mute", "Mute"), ("airplane", "plane", "Airplane"), ("settings", "gear", "Settings"),
             ("lock", "lock", "Lock"), ("power", "power", "Power")]

    def __init__(self, shell, parent):
        super().__init__(parent)
        self.shell, self.expanded, self.state = shell, False, {}
        self.bright = Slider("sun", self)
        self.vol = Slider("volume", self)
        self.bright_note, self.vol_note = QLabel(self), QLabel(self)
        for lab in (self.bright_note, self.vol_note):
            lab.setWordWrap(True)
        self.bright.valueChanged.connect(lambda v: self.shell.controls.brightness.set(v))
        self.bright.released.connect(lambda v: self.shell.controls.brightness.set(v))
        self.vol.valueChanged.connect(lambda v: self._set_volume(v))
        self.vol.released.connect(lambda v: self._set_volume(v, final=True))

    def _set_volume(self, v, final=False):
        c = self.shell.controls.volume
        c.set(v)
        if final:
            self.refresh(sliders_only=True)
            self.shell.status.refresh()

    # ---- state (queries real backends; called when the shade opens or after a change) ----
    def refresh(self, sliders_only=False):
        c = self.shell.controls
        if not sliders_only:
            for key, ctl in (("wifi", c.wifi), ("bluetooth", c.bluetooth), ("airplane", c.airplane), ("night", c.night)):
                if not ctl.available():
                    self.state[key] = ("na", ctl.reason())
                else:
                    on = ctl.get()
                    sub = (ctl.detail() or "On") if key == "wifi" and on else "On" if on else "Off"
                    self.state[key] = ("on" if on else "off", sub)
        v = c.volume.get() if c.volume.available() else None
        self.state["mute"] = ("na", c.volume.reason()) if v is None else (("on", "Muted") if v[1] else ("off", f"{v[0]}%"))
        self.vol.set_enabled(v is not None)
        self.vol.set_value(v[0] if v else 0)
        self.vol_note.setText("" if v else "Volume unavailable: " + c.volume.reason())
        b = c.brightness.get() if c.brightness.available() else None
        self.bright.set_enabled(b is not None)
        self.bright.set_value(b if b is not None else 0)
        note = "Brightness unavailable: " + c.brightness.reason() if b is None else \
            ("Software dimming (xrandr)" if c.brightness.software() else "")
        self.bright_note.setText(note)
        self.state.setdefault("airplane", ("na", "unavailable"))
        self.update()

    def set_expanded(self, on):
        self.expanded = on
        self.relayout()

    def rows(self):
        return 2 if self.expanded else 1

    def preferred_height(self):
        s = self.shell.metrics.s
        notes = int(18 * s) * ((1 if self.bright_note.text() else 0) + (1 if self.vol_note.text() else 0))
        return int(2 * 52 * s + 2 * 10 * s + self.rows() * (84 * s + 10 * s)) + notes

    def relayout(self):
        s, W = self.shell.metrics.s, self.width()
        y = int(self.rows() * (84 * s + 10 * s)) + int(6 * s)
        sh = int(46 * s)
        self.bright.setGeometry(0, y, W, sh)
        y += sh
        css = f"color:{T.css('text2')};font-size:{int(12 * s)}px;"
        self.bright_note.setStyleSheet(css)
        self.vol_note.setStyleSheet(css)
        nb = int(18 * s) if self.bright_note.text() else 0
        self.bright_note.setGeometry(int(8 * s), y, W, nb)
        y += nb + int(10 * s)
        self.vol.setGeometry(0, y, W, sh)
        y += sh
        nv = int(18 * s) if self.vol_note.text() else 0
        self.vol_note.setGeometry(int(8 * s), y, W, nv)

    def resizeEvent(self, _):
        self.relayout()

    def _cell(self, i):
        s, cols = self.shell.metrics.s, 4
        gap = int(10 * s)
        w = (self.width() - gap * (cols - 1)) / cols
        h = 84 * s
        return QRectF((i % cols) * (w + gap), (i // cols) * (h + gap), w, h)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(AA)
        s = self.shell.metrics.s
        f = QFont(self.font())
        for i, (key, glyph, label) in enumerate(self.TILES[:4 * self.rows()]):
            r = self._cell(i)
            st, sub = self.state.get(key, ("off", ""))
            if key in ("settings", "lock", "power"):
                st, sub = "off", ""
            if key == "lock" and not self.shell.can_lock():
                st, sub = "na", "no locker installed"
            on = st == "on"
            p.setPen(NOPEN)
            p.setBrush(T("accent") if on else T("field"))
            p.drawRoundedRect(r, 26 * s, 26 * s)
            col = T("accent_text") if on else T("text2") if st == "na" else T("text")
            g = 28 * s
            draw_glyph(p, glyph, QRectF(r.x() + 16 * s, r.y() + 12 * s, g, g), col)
            f.setPixelSize(int(14 * s))
            f.setBold(True)
            p.setFont(f)
            p.setPen(col)
            p.drawText(QRectF(r.x() + 14 * s, r.y() + 46 * s, r.width() - 20 * s, 18 * s), AL.AlignLeft, label)
            f.setPixelSize(int(11 * s))
            f.setBold(False)
            p.setFont(f)
            txt = QFontMetrics(f).elidedText(("Unavailable" if st == "na" else sub), Qt.TextElideMode.ElideRight,
                                             int(r.width() - 20 * s))
            p.drawText(QRectF(r.x() + 14 * s, r.y() + 64 * s, r.width() - 20 * s, 16 * s), AL.AlignLeft, txt)

    def mouseReleaseEvent(self, e):
        for i, (key, _g, label) in enumerate(self.TILES[:4 * self.rows()]):
            if self._cell(i).contains(e.position()):
                self.activate(key, label)
                return

    def activate(self, key, label):
        sh, c = self.shell, self.shell.controls
        if key == "settings":
            sh.shade.dismiss()
            sh.open_settings()
        elif key == "lock":
            sh.shade.dismiss()
            sh.lock_now()
        elif key == "power":
            sh.shade.dismiss()
            sh.show_power()
        else:
            st, why = self.state.get(key, ("na", "unavailable"))
            if st == "na":
                sh.toast(f"{label} unavailable: {why}")
                return
            new = st != "on"
            if key == "mute":
                ok = c.volume.set_mute(new)
            else:
                ok = {"wifi": c.wifi, "bluetooth": c.bluetooth, "airplane": c.airplane, "night": c.night}[key].set(new)
            if not ok:
                sh.toast(f"Couldn't change {label}")
            self.refresh()
            sh.status.refresh()
