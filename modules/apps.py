"""Desktop-entry discovery, search and launching."""
import locale
import os
import re
import shlex
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

HOME = Path.home()
APP_DIRS = [
    Path("/usr/share/applications"),
    Path("/usr/local/share/applications"),
    Path("/var/lib/flatpak/exports/share/applications"),
    HOME / ".local/share/flatpak/exports/share/applications",
    HOME / ".local/share/applications",   # last: user entries override system ones
]
TERMINALS = ["x-terminal-emulator", "xfce4-terminal", "lxterminal", "qterminal",
             "gnome-terminal", "konsole", "xterm"]


@dataclass
class App:
    id: str
    name: str
    exec: str
    icon: str = ""
    generic: str = ""
    keywords: str = ""
    categories: frozenset = frozenset()
    terminal: bool = False
    workdir: str = ""
    file: str = ""
    cmd_name: str = ""
    comment: str = ""
    wm_class: str = ""

    def argv(self):
        """Expand Exec field codes; return argv list or None if invalid."""
        try:
            parts = shlex.split(self.exec)
        except ValueError:
            return None
        out = []
        for tok in parts:
            if tok == "%i":
                if self.icon:
                    out += ["--icon", self.icon]
                continue

            def sub(m):
                c = m.group(1)
                if c == "%":
                    return "%"
                if c == "c":
                    return self.name
                if c == "k":
                    return self.file
                return ""          # %f %F %u %U %d %D %n %N %v %m: no files/URLs given
            t = re.sub(r"%(.)", sub, tok)
            if t == "" and tok != "":
                continue
            out.append(t)
        if not out or not shutil.which(out[0]):
            return None
        return out


def _parse(path):
    data, inside = {}, False
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("["):
                if inside:
                    break
                inside = line == "[Desktop Entry]"
                continue
            if inside and "=" in line:
                k, v = line.split("=", 1)
                data[k.strip()] = v.strip()
    return data


def _langs():
    lang = (locale.getlocale()[0] or os.environ.get("LANG", "")).split(".")[0]
    return [lang, lang.split("_")[0]] if lang else []


def _loc(d, key, langs):
    for c in langs:
        v = d.get(f"{key}[{c}]")
        if v:
            return v
    return d.get(key, "")


def _make(app_id, path, d, langs):
    if d.get("Type", "Application") != "Application":
        return None
    if d.get("NoDisplay", "").lower() == "true" or d.get("Hidden", "").lower() == "true":
        return None
    name, cmd = _loc(d, "Name", langs), d.get("Exec", "")
    if not name or not cmd:
        return None
    try_exec = d.get("TryExec")
    if try_exec and not shutil.which(try_exec):
        return None
    try:
        cmd_name = os.path.basename(shlex.split(cmd)[0])
    except (ValueError, IndexError):
        return None
    return App(
        id=app_id, name=name, exec=cmd, icon=d.get("Icon", ""),
        generic=_loc(d, "GenericName", langs), keywords=_loc(d, "Keywords", langs),
        categories=frozenset(c for c in d.get("Categories", "").split(";") if c),
        terminal=d.get("Terminal", "").lower() == "true",
        workdir=d.get("Path", ""), file=str(path), cmd_name=cmd_name,
        comment=_loc(d, "Comment", langs), wm_class=d.get("StartupWMClass", ""))


def load_apps(hidden=()):
    hidden = {h if h.endswith(".desktop") else h + ".desktop" for h in hidden}
    langs, found = _langs(), {}
    for base in APP_DIRS:
        if not base.is_dir():
            continue
        for f in base.rglob("*.desktop"):
            app_id = str(f.relative_to(base)).replace("/", "-")
            try:
                app = _make(app_id, f, _parse(f), langs)
            except OSError:
                continue
            if app is None:
                found.pop(app_id, None)
            else:
                found[app_id] = app
    apps = [a for i, a in found.items() if i not in hidden]
    apps.sort(key=lambda a: a.name.casefold())
    return apps


def search(apps, query):
    q = query.strip().casefold()
    if not q:
        return list(apps)
    scored = []
    for a in apps:
        n = a.name.casefold()
        if n.startswith(q):
            s = 0
        elif any(w.startswith(q) for w in re.split(r"[\s\-_.]+", n)):
            s = 1
        elif q in n:
            s = 2
        elif q in (a.generic + " " + a.keywords).casefold() or q in a.cmd_name.casefold():
            s = 3
        else:
            continue
        scored.append((s, n, a))
    scored.sort(key=lambda t: (t[0], t[1]))
    return [t[2] for t in scored]


def default_dock(apps, n=5):
    prefer = ["firefox-esr", "firefox", "chromium", "thunar", "pcmanfm", "pcmanfm-qt", "nautilus",
              "xfce4-terminal", "lxterminal", "qterminal", "gnome-terminal", "xterm",
              "mousepad", "featherpad", "gedit", "geany", "lxappearance"]
    chosen = []
    for cat in ("WebBrowser", "FileManager", "TerminalEmulator", "TextEditor", "Settings"):
        cands = [a for a in apps if cat in a.categories and a not in chosen]
        cands.sort(key=lambda a: (prefer.index(a.cmd_name) if a.cmd_name in prefer else 99,
                                  a.name.casefold()))
        if cands:
            chosen.append(cands[0])
    for a in apps:                      # fill any remaining slots
        if len(chosen) >= n:
            break
        if a not in chosen:
            chosen.append(a)
    return chosen[:n]


def spawn(argv, cwd=None):
    """Start a detached process and reap it from a tiny thread (no zombies, no SIGCHLD tricks)."""
    import threading
    p = subprocess.Popen(argv, cwd=cwd, start_new_session=True, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    threading.Thread(target=p.wait, daemon=True).start()
    return p


def launch(app):
    argv = app.argv()
    if not argv:
        return False
    if app.terminal:
        term = next((t for t in TERMINALS if shutil.which(t)), None)
        if not term:
            return False
        argv = [shutil.which(term), "-e"] + argv
    cwd = app.workdir if app.workdir and os.path.isdir(app.workdir) else str(HOME)
    try:
        spawn(argv, cwd)
    except OSError:
        return False
    return True
