"""Home-screen layout (flat ordered item list + folders + dock). Qt-free, fully persistent."""
from pathlib import Path

from .settings_manager import atomic_write_json, config_dir, read_json


def _app(i):
    return {"t": "app", "id": i}


class Layout:
    def __init__(self, path=None):
        self.path = Path(path) if path else config_dir() / "layout.json"
        d = read_json(self.path, None)
        self.fresh = not isinstance(d, dict)
        d = d if isinstance(d, dict) else {}
        self.items = [i for i in d.get("items", []) if self._valid(i)]
        self.dock = [x for x in d.get("dock", []) if isinstance(x, str)]
        self.known = set(x for x in d.get("known", []) if isinstance(x, str))

    @staticmethod
    def _valid(i):
        return isinstance(i, dict) and ((i.get("t") == "app" and isinstance(i.get("id"), str)) or
                                        (i.get("t") == "folder" and isinstance(i.get("apps"), list)))

    def save(self):
        atomic_write_json(self.path, {"items": self.items, "dock": self.dock, "known": sorted(self.known)})

    # ---- synchronisation with installed apps ----
    def sync(self, installed_ids, default_dock_ids=(), legacy_dock=()):
        """Add new apps, drop uninstalled ones. Never prunes when nothing is installed (scan failure)."""
        installed = set(installed_ids)
        if not installed:
            return
        if self.fresh:
            dock = [i for i in legacy_dock if i in installed] or [i for i in default_dock_ids if i in installed]
            self.dock = dock
            self.items = [_app(i) for i in installed_ids if i not in dock]
            self.known = set(installed_ids)
            self.fresh = False
        else:
            for it in self.items:
                if it["t"] == "folder":
                    it["apps"] = [a for a in it["apps"] if a in installed]
            self.items = [it for it in self.items if it["t"] == "folder" or it["id"] in installed]
            self.dock = [d for d in self.dock if d in installed]
            on_home = self.home_ids() | set(self.dock)
            for i in installed_ids:
                if i not in self.known and i not in on_home:
                    self.items.append(_app(i))
            self.known |= installed
        self._tidy()
        self.save()

    def _tidy(self):
        out = []
        for it in self.items:
            if it["t"] == "folder":
                if len(it["apps"]) == 0:
                    continue
                if len(it["apps"]) == 1:
                    out.append(_app(it["apps"][0]))
                    continue
            out.append(it)
        self.items = out

    def home_ids(self):
        s = set()
        for it in self.items:
            if it["t"] == "app":
                s.add(it["id"])
            else:
                s.update(it["apps"])
        return s

    # ---- home operations ----
    def find_app(self, app_id):
        for n, it in enumerate(self.items):
            if it["t"] == "app" and it["id"] == app_id:
                return n
        return -1

    def _take_app(self, app_id):
        """Remove app_id from wherever it sits on the home screen."""
        for n, it in enumerate(self.items):
            if it["t"] == "app" and it["id"] == app_id:
                del self.items[n]
                return
            if it["t"] == "folder" and app_id in it["apps"]:
                it["apps"].remove(app_id)
                return

    def remove_from_home(self, app_id):
        self._take_app(app_id)
        self._tidy()
        self.save()

    def add_to_home(self, app_id, index=None):
        self._take_app(app_id)
        index = len(self.items) if index is None else max(0, min(index, len(self.items)))
        self.items.insert(index, _app(app_id))
        self._tidy()
        self.save()

    def move_item(self, src, dst):
        """Move item at index src so that it ends up at index dst (final position)."""
        if not (0 <= src < len(self.items)):
            return
        it = self.items.pop(src)
        dst = max(0, min(dst, len(self.items)))
        self.items.insert(dst, it)
        self.save()

    def merge_into(self, src, dst, name="Folder"):
        """Drop item src onto item dst: create a folder or add to an existing one. Apps only."""
        if src == dst or not (0 <= src < len(self.items)) or not (0 <= dst < len(self.items)):
            return False
        a, b = self.items[src], self.items[dst]
        if a["t"] != "app":
            return False
        if b["t"] == "folder":
            if a["id"] not in b["apps"]:
                b["apps"].append(a["id"])
        else:
            if a["id"] == b["id"]:
                return False
            self.items[dst] = {"t": "folder", "name": name, "apps": [b["id"], a["id"]]}
        del self.items[src]
        self.save()
        return True

    def add_app_to_folder(self, app_id, folder_index):
        if not (0 <= folder_index < len(self.items)) or self.items[folder_index]["t"] != "folder":
            return False
        f = self.items[folder_index]
        self._take_app(app_id)
        if f not in self.items:                    # folder was dissolved while taking the app
            return False
        if app_id not in f["apps"]:
            f["apps"].append(app_id)
        self._tidy()
        self.save()
        return True

    def remove_from_folder(self, folder_index, app_id):
        f = self.items[folder_index]
        if f["t"] != "folder" or app_id not in f["apps"]:
            return
        f["apps"].remove(app_id)
        self.items.insert(folder_index + 1, _app(app_id))
        self._tidy()
        self.save()

    def rename_folder(self, index, name):
        if 0 <= index < len(self.items) and self.items[index]["t"] == "folder":
            self.items[index]["name"] = name.strip() or "Folder"
            self.save()

    def dissolve_folder(self, index):
        f = self.items[index]
        if f["t"] == "folder":
            self.items[index:index + 1] = [_app(a) for a in f["apps"]]
            self.save()

    # ---- dock ----
    def dock_add(self, app_id, pos=None, limit=6):
        if app_id in self.dock:
            return self.dock_move(app_id, pos if pos is not None else len(self.dock) - 1)
        if len(self.dock) >= limit:
            return False
        pos = len(self.dock) if pos is None else max(0, min(pos, len(self.dock)))
        self.dock.insert(pos, app_id)
        self.save()
        return True

    def dock_remove(self, app_id):
        if app_id in self.dock:
            self.dock.remove(app_id)
            self.save()

    def dock_move(self, app_id, pos):
        if app_id not in self.dock:
            return False
        self.dock.remove(app_id)
        self.dock.insert(max(0, min(pos, len(self.dock))), app_id)
        self.save()
        return True
