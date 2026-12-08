"""Persistent user settings (JSON in ~/.config/androiddesktop). Qt-free."""
import json
import os
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
VERSION = "2.0.0"

DEFAULTS = {
    "wallpaper": "preset:aurora",   # "preset:<name>", an image path, or "" (first image in assets/wallpapers)
    "theme": "dark",                # dark | light
    "ui_scale": 1.0,                # 0.7 .. 1.6
    "icon_size": "medium",          # small | medium | large
    "dock_size": "medium",          # small | medium | large
    "grid_cols": 0,                 # 0 = automatic
    "grid_rows": 0,
    "show_page_dots": True,
    "show_labels": True,
    "search_scope": "all",          # all | home
    "clock_24h": True,
    "nav_bar": True,
    "lock_mode": "auto",            # auto | system | custom
    "back_key": "alt+Left",         # key sent to the active app by the Back button
    "icon_theme": "",
    "hidden_apps": [],
    "heads_up": True,
    "dock_max": 6,
    "legacy_dock": [],
}
CHOICES = {"theme": ("dark", "light"), "icon_size": ("small", "medium", "large"),
           "dock_size": ("small", "medium", "large"), "search_scope": ("all", "home"),
           "lock_mode": ("auto", "system", "custom")}
LEGACY_KEYS = ("wallpaper", "clock_24h", "hidden_apps", "icon_theme")


def config_dir():
    env = os.environ.get("ANDROIDDESKTOP_CONFIG_DIR")
    if env:
        return Path(env)
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "androiddesktop"


def atomic_write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(tmp, path)
    except OSError:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def read_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


class Settings:
    def __init__(self, path=None):
        self.path = Path(path) if path else config_dir() / "config.json"
        self.data = dict(DEFAULTS)
        self._listeners = []
        self.load()

    def load(self):
        first_run = not self.path.exists()
        stored = read_json(self.path, {})
        if first_run:                       # import settings of the v1 launcher, if present
            legacy = read_json(PROJECT_ROOT / "config.json", {})
            stored = {k: legacy[k] for k in LEGACY_KEYS if k in legacy}
            if isinstance(legacy.get("dock"), list):
                stored["legacy_dock"] = legacy["dock"]
            if stored.get("wallpaper") == "":
                stored.pop("wallpaper")
        if isinstance(stored, dict):
            for k, v in stored.items():
                if k in DEFAULTS:
                    try:
                        self.data[k] = self._coerce(k, v)
                    except (ValueError, TypeError):
                        pass
        if first_run:
            try:
                self.save()
            except OSError:
                pass

    @staticmethod
    def _coerce(key, value):
        d = DEFAULTS[key]
        if isinstance(d, bool):
            if not isinstance(value, bool):
                raise ValueError(key)
            return value
        if isinstance(d, int):
            return int(value)
        if isinstance(d, float):
            v = float(value)
            return max(0.7, min(1.6, v)) if key == "ui_scale" else v
        if isinstance(d, list):
            if not isinstance(value, list):
                raise ValueError(key)
            return [str(x) for x in value]
        v = str(value)
        if key in CHOICES and v not in CHOICES[key]:
            raise ValueError(key)
        return v

    def get(self, key):
        return self.data[key]

    def set(self, key, value):
        if key not in DEFAULTS:
            raise KeyError(key)
        value = self._coerce(key, value)
        if self.data[key] == value:
            return
        self.data[key] = value
        self.save()
        for cb in list(self._listeners):
            cb(key, value)

    def save(self):
        atomic_write_json(self.path, self.data)

    def on_change(self, cb):
        self._listeners.append(cb)
