"""Wallpaper handling: image files, built-in gradient presets, theme scrim. One shared full-screen pixmap."""
from pathlib import Path

from PyQt6.QtCore import QPointF, QSize, Qt
from PyQt6.QtGui import QColor, QImageReader, QLinearGradient, QPainter, QPixmap, QRadialGradient

from core.settings_manager import PROJECT_ROOT, config_dir
from .theme import T

EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
PRESETS = {   # name: (3 gradient colours, [(cx, cy, radius, glow colour)])
    "aurora": (("#0f1b3d", "#3b1f6e", "#0b3b4a"), [(.2, .25, .55, (130, 90, 255, 100)), (.85, .8, .6, (0, 200, 200, 80))]),
    "sunset": (("#2b1055", "#7a2a6b", "#d9663f"), [(.8, .2, .5, (255, 190, 90, 110)), (.1, .9, .5, (255, 80, 140, 70))]),
    "ocean": (("#04202f", "#0b4f6c", "#1b8a9a"), [(.3, .3, .6, (80, 200, 255, 80)), (.9, .9, .5, (0, 120, 200, 90))]),
    "forest": (("#08170f", "#14472d", "#3a7d44"), [(.7, .2, .55, (170, 255, 150, 60)), (.1, .8, .5, (30, 140, 90, 90))]),
    "graphite": (("#0c0d12", "#1d2029", "#2c303d"), [(.5, .1, .6, (120, 130, 170, 50))]),
}


def user_wallpaper_dirs():
    return [PROJECT_ROOT / "assets" / "wallpapers", config_dir() / "wallpapers"]


def list_images():
    out = []
    for d in user_wallpaper_dirs():
        if d.is_dir():
            out += [f for f in sorted(d.iterdir()) if f.is_file() and f.suffix.lower() in EXTS]
    return out


def resolve(spec):
    """-> ('preset', name) | ('image', Path)"""
    if spec.startswith("preset:") and spec[7:] in PRESETS:
        return "preset", spec[7:]
    if spec:
        p = Path(spec).expanduser()
        if not p.is_absolute():
            p = PROJECT_ROOT / p
        if p.is_file():
            return "image", p
    imgs = list_images()
    return ("image", imgs[0]) if imgs else ("preset", "aurora")


class WallpaperProvider:
    def __init__(self, settings):
        self.settings = settings
        self.pm, self._key = None, None

    def ensure(self, size: QSize):
        key = (size.width(), size.height(), self.settings.get("wallpaper"), T.name)
        if key != self._key:
            self.pm, self._key = self._build(size), key
        return self.pm

    def draw(self, p, x, y, w, h):
        """Paint the part of the wallpaper lying at screen rectangle (x, y, w, h) into (0, 0, w, h)."""
        if self.pm:
            p.drawPixmap(0, 0, self.pm, x, y, w, h)

    def _build(self, size):
        kind, val = resolve(self.settings.get("wallpaper"))
        w, h = size.width(), size.height()
        pm = None
        if kind == "image":
            r = QImageReader(str(val))
            r.setAutoTransform(True)
            sz = r.size()
            if sz.isValid():       # decode at reduced size to save RAM
                r.setScaledSize(sz.scaled(size, Qt.AspectRatioMode.KeepAspectRatioByExpanding))
            img = r.read()
            if not img.isNull():
                s = img.scaled(size, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                               Qt.TransformationMode.SmoothTransformation)
                pm = QPixmap.fromImage(s.copy((s.width() - w) // 2, (s.height() - h) // 2, w, h))
            else:
                val = "aurora"
        if pm is None:
            cols, glows = PRESETS.get(val, PRESETS["aurora"])
            pm = QPixmap(size)
            p = QPainter(pm)
            g = QLinearGradient(0, 0, w, h)
            for i, c in enumerate(cols):
                g.setColorAt(i / 2, QColor(c))
            p.fillRect(pm.rect(), g)
            for cx, cy, rad, col in glows:
                rg = QRadialGradient(QPointF(cx * w, cy * h), rad * max(w, h))
                rg.setColorAt(0, QColor(*col))
                rg.setColorAt(1, QColor(col[0], col[1], col[2], 0))
                p.fillRect(pm.rect(), rg)
            p.end()
        p = QPainter(pm)
        g = QLinearGradient(0, 0, 0, h)
        g.setColorAt(0, T("scrim_top"))
        g.setColorAt(0.5, T("scrim_mid"))
        g.setColorAt(1, T("scrim_bottom"))
        p.fillRect(pm.rect(), g)
        p.end()
        return pm
