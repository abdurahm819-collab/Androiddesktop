"""Notification centre: owns org.freedesktop.Notifications (real D-Bus) and keeps the list."""
import html
import re
import time
from dataclasses import dataclass, field

from PyQt6.QtCore import QObject, QSocketNotifier, pyqtSignal

from .dbus_wire import DBusError, NotificationServer


@dataclass
class Notification:
    id: int
    app: str
    icon: str
    summary: str
    body: str
    actions: list = field(default_factory=list)     # [(key, label)]
    urgency: int = 1
    time: float = 0.0
    desktop_entry: str = ""
    transient: bool = False
    timeout: int = -1


def clean(text):
    return html.unescape(re.sub(r"<[^>]+>", "", text or "")).strip()


class NotificationCenter(QObject):
    added = pyqtSignal(object)
    removed = pyqtSignal(int)
    changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.items, self._next, self.server, self._sn = [], 1, None, None
        self.status = "not started"

    @property
    def ok(self):
        return self.status == "ok"

    def start(self):
        try:
            self.server = NotificationServer(self._on_notify, self._on_close)
        except (DBusError, OSError) as e:
            self.status = f"Notification service unavailable: {e}"
            return False
        self._sn = QSocketNotifier(self.server.fileno(), QSocketNotifier.Type.Read, self)
        self._sn.activated.connect(self._ready)
        self.status = "ok"
        return True

    def _ready(self, *_):
        try:
            self.server.process()
        except (DBusError, OSError) as e:
            self.status = f"Notification service stopped: {e}"
            self._sn.setEnabled(False)

    def _on_notify(self, d):
        acts = d["actions"]
        h = d["hints"]
        n = Notification(
            id=d["replaces_id"] if d["replaces_id"] and any(i.id == d["replaces_id"] for i in self.items) else self._next,
            app=d["app_name"] or "Notification", icon=d["icon"] or str(h.get("image-path", "")),
            summary=clean(d["summary"]), body=clean(d["body"]),
            actions=[(acts[i], acts[i + 1]) for i in range(0, len(acts) - 1, 2) if acts[i] != "default"],
            urgency=int(h.get("urgency", 1)) if isinstance(h.get("urgency", 1), int) else 1, time=time.time(),
            desktop_entry=str(h.get("desktop-entry", "")), transient=bool(h.get("transient", False)),
            timeout=d["timeout"])
        if n.id == self._next:
            self._next += 1
        self.items = [i for i in self.items if i.id != n.id]
        self.items.insert(0, n)
        self.added.emit(n)
        self.changed.emit()
        return n.id

    def _on_close(self, nid):
        self._remove(nid, 3)

    def _remove(self, nid, reason):
        if any(i.id == nid for i in self.items):
            self.items = [i for i in self.items if i.id != nid]
            self.removed.emit(nid)
            self.changed.emit()
            if self.server:
                try:
                    self.server.closed(nid, reason)
                except (DBusError, OSError):
                    pass

    def dismiss(self, nid):
        self._remove(nid, 2)

    def clear_all(self):
        for n in list(self.items):
            self._remove(n.id, 2)

    def invoke(self, nid, key):
        if self.server:
            try:
                self.server.action(nid, key)
            except (DBusError, OSError):
                pass
        self.dismiss(nid)
