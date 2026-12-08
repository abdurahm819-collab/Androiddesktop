"""Icon resolution via Qt icon themes, /usr/share/pixmaps and a generated fallback."""
import os
from pathlib import Path

from PyQt6.QtCore import QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QFont, QIcon, QLinearGradient, QPainter, QPixmap

PIXMAP_DIRS = ["/usr/share/pixmaps", str(Path.home() / ".local/share/pixmaps")]
EXTS = (".png", ".svg", ".xpm", ".svgz", ".jpg")
THEMES = ["Adwaita", "Papirus", "breeze", "gnome", "elementary", "hicolor"]


class IconProvider:
    def __init__(self, theme=""):
        paths = QIcon.themeSearchPaths()
        for extra in (str(Path.home() / ".local/share/icons"), str(Path.home() / ".icons"),
                      "/usr/share/icons", "/usr/local/share/icons"):
            if extra not in paths and os.path.isdir(extra):
                paths.append(extra)
        QIcon.setThemeSearchPaths(paths)
        QIcon.setFallbackThemeName("hicolor")

        def exists(t):
            return any(os.path.isfile(os.path.join(p, t, "index.theme")) for p in paths)
        if theme and exists(theme):
            QIcon.setThemeName(theme)
        elif not QIcon.themeName() or not exists(QIcon.themeName()):
            QIcon.setThemeName(next((t for t in THEMES if exists(t)), "hicolor"))
        self.cache = {}

    def clear(self):
        self.cache.clear()

    def pixmap(self, app, px):
        key = (app.id, px)
        pm = self.cache.get(key)
        if pm is None:
            pm = self._lookup(app.icon, px) or self._fallback(app.name, px)
            self.cache[key] = pm
        return pm

    def by_name(self, name, px, label="?"):
        """Pixmap for an arbitrary icon name/path (notifications, windows)."""
        key = ("name", name, label, px)
        pm = self.cache.get(key)
        if pm is None:
            pm = self._lookup(name, px) or self._fallback(label, px)
            self.cache[key] = pm
        return pm

    def _lookup(self, name, px):
        if not name:
            return None
        icon = None
        if os.path.isabs(name):
            if os.path.isfile(name):
                icon = QIcon(name)
        else:
            icon = QIcon.fromTheme(name)
            if icon.isNull():
                base = name.rsplit(".", 1)[0] if name.lower().endswith(EXTS) else name
                for d in PIXMAP_DIRS:
                    for e in EXTS:
                        f = os.path.join(d, base + e)
                        if os.path.isfile(f):
                            icon = QIcon(f)
                            break
                    if icon and not icon.isNull():
                        break
        if not icon or icon.isNull():
            return None
        pm = icon.pixmap(QSize(px, px))
        if pm.isNull():
            return None
        if pm.width() != px or pm.height() != px:
            pm = pm.scaled(px, px, Qt.AspectRatioMode.KeepAspectRatio,
                           Qt.TransformationMode.SmoothTransformation)
        return pm

    @staticmethod
    def _fallback(name, px):
        pm = QPixmap(px, px)
        pm.fill(Qt.GlobalColor.transparent)
        hue = sum(ord(c) for c in name) * 37 % 360
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        g = QLinearGradient(0, 0, px, px)
        g.setColorAt(0, QColor.fromHsl(hue, 150, 140))
        g.setColorAt(1, QColor.fromHsl((hue + 40) % 360, 160, 90))
        p.setBrush(g)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(0, 0, px, px), px * 0.24, px * 0.24)
        f = QFont()
        f.setBold(True)
        f.setPixelSize(int(px * 0.5))
        p.setFont(f)
        p.setPen(QColor(255, 255, 255, 235))
        p.drawText(QRectF(0, 0, px, px), Qt.AlignmentFlag.AlignCenter, (name[:1] or "?").upper())
        p.end()
        return pm
