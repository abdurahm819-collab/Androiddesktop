"""Application catalogue, launching, app info and safe uninstall hand-off. Qt-free."""
import os
import shlex
import shutil
import subprocess
from pathlib import Path

from modules import apps as appmod

TERMINALS = ["xfce4-terminal", "x-terminal-emulator", "lxterminal", "qterminal", "gnome-terminal", "konsole",
             "xterm"]
HOME = Path.home()


class AppManager:
    def __init__(self, settings):
        self.settings = settings
        self.apps, self.by_id = [], {}

    def reload(self):
        self.apps = appmod.load_apps(self.settings.get("hidden_apps"))
        self.by_id = {a.id: a for a in self.apps}
        return self.apps

    def get(self, app_id):
        return self.by_id.get(app_id)

    def search(self, query, restrict_ids=None):
        pool = self.apps if restrict_ids is None else [a for a in self.apps if a.id in restrict_ids]
        return appmod.search(pool, query)

    def default_dock_ids(self):
        return [a.id for a in appmod.default_dock(self.apps, 5)]

    def launch(self, app):
        return appmod.launch(app)

    # ---- info / uninstall ----
    def info(self, app):
        pkg = self.package_of(app)
        return {"Name": app.name, "Description": app.comment or app.generic or "-",
                "Command": app.exec, "Icon": app.icon or "-", "Categories": ", ".join(sorted(app.categories)) or "-",
                "Desktop file": app.file, "Package": pkg[1] if pkg else "unknown / not packaged",
                "Runs in terminal": "yes" if app.terminal else "no"}

    def package_of(self, app):
        """('dpkg', name) | ('flatpak', app_id) | None"""
        f = app.file
        if "/flatpak/exports/" in f:
            return ("flatpak", app.id[:-8] if app.id.endswith(".desktop") else app.id)
        if f.startswith("/usr/") and shutil.which("dpkg"):
            try:
                r = subprocess.run(["dpkg", "-S", f], capture_output=True, text=True, timeout=5)
            except (OSError, subprocess.TimeoutExpired):
                return None
            if r.returncode == 0 and ":" in r.stdout:
                return ("dpkg", r.stdout.split(":", 1)[0].split(",")[0].strip())
        return None

    def uninstall_plan(self, app):
        """Returns dict(supported, reason, package, command). Nothing is executed here."""
        pkg = self.package_of(app)
        if not pkg:
            where = "your user folder" if app.file.startswith(str(HOME)) else "an unknown source"
            return {"supported": False, "package": None, "command": "",
                    "reason": f"This launcher comes from {where}; no system package owns it."}
        kind, name = pkg
        cmd = f"sudo apt remove {shlex.quote(name)}" if kind == "dpkg" else f"flatpak uninstall {shlex.quote(name)}"
        return {"supported": True, "package": name, "kind": kind, "command": cmd, "reason": ""}

    def run_in_terminal(self, shell_cmd):
        """Run a shell command in a visible terminal so the user sees prompts and can abort."""
        term = next((t for t in TERMINALS if shutil.which(t)), None)
        if not term:
            return False
        wrapped = f'{shell_cmd}; echo; read -r -p "Press Enter to close..." _'
        if term in ("xfce4-terminal", "lxterminal", "qterminal"):
            argv = [term, "-e", f"sh -c {shlex.quote(wrapped)}"]
        else:
            argv = [term, "-e", "sh", "-c", wrapped]
        try:
            appmod.spawn(argv)
            return True
        except OSError:
            return False

    @staticmethod
    def open_first(*commands):
        """Launch the first installed command from several alternatives (settings shortcuts)."""
        for c in commands:
            argv = shlex.split(c)
            if shutil.which(argv[0]):
                try:
                    appmod.spawn(argv)
                    return argv[0]
                except OSError:
                    continue
        return None
