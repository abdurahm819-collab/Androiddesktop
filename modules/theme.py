"""Dark / light theme loaded from assets/themes/*.json."""
import json
from pathlib import Path

from PyQt6.QtGui import QColor

DIR = Path(__file__).resolve().parent.parent / "assets" / "themes"


class Theme:
    def __init__(self):
        self.name, self.c = "dark", {}

    def load(self, name):
        try:
            self.c = json.loads((DIR / f"{name}.json").read_text(encoding="utf-8"))
            self.name = name
        except (OSError, ValueError):
            if name != "dark":
                self.load("dark")

    def __call__(self, key):
        return QColor(self.c.get(key, "#FFFF00FF"))

    def css(self, key):
        q = self(key)
        return f"rgba({q.red()},{q.green()},{q.blue()},{q.alpha()})"


T = Theme()
