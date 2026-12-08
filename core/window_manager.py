"""X11 / Openbox window discovery and control through wmctrl, xdotool and xprop. Qt-free."""
import os
import re
import shutil
import subprocess
import time
from dataclasses import dataclass

SHELL_PREFIX = "AndroidDesktop-"          # every shell-internal window title starts with this
HIDE_TYPES = ("DOCK", "DESKTOP", "SPLASH", "NOTIFICATION", "TOOLTIP", "POPUP_MENU", "DROPDOWN_MENU",
              "COMBO", "DND", "MENU")


@dataclass
class Win:
    id: str
    pid: int
    wm_class: str
    title: str
    hidden: bool = False
    x: int = 0
    y: int = 0
    w: int = 0
    h: int = 0


def _run(cmd, timeout=3):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode == 0, r.stdout
    except (OSError, subprocess.TimeoutExpired):
        return False, ""


def parse_wmctrl(text):
    """Parse `wmctrl -lpGx` output."""
    out = []
    for line in text.splitlines():
        p = line.split(None, 9)
        if len(p) < 9:
            continue
        try:
            out.append(Win(id=p[0], pid=int(p[2]), x=int(p[3]), y=int(p[4]), w=int(p[5]), h=int(p[6]),
                           wm_class=p[7], title=p[9] if len(p) > 9 else ""))
        except ValueError:
            continue
    return out


def parse_xprop(text):
    """Return {'state': set, 'type': set} from xprop output of _NET_WM_STATE/_NET_WM_WINDOW_TYPE."""
    res = {"state": set(), "type": set()}
    for line in text.splitlines():
        for key, name in (("state", "_NET_WM_STATE"), ("type", "_NET_WM_WINDOW_TYPE")):
            if line.startswith(name):
                res[key] = set(re.findall(rf"{name}_([A-Z_]+)", line.split("=", 1)[-1]))
    return res


def match_app(win, apps):
    """Best-effort mapping of a window to an installed application (for its icon)."""
    cls = [c.lower() for c in win.wm_class.split(".") if c]
    title = win.title.lower()
    for a in apps:
        keys = {a.wm_class.lower(), a.cmd_name.lower(), a.id[:-8].lower() if a.id.endswith(".desktop") else a.id.lower(),
                a.name.lower()}
        keys.discard("")
        if any(c in keys for c in cls) or (a.name.lower() == title):
            return a
    return None


class WindowManager:
    def __init__(self):
        self.has_wmctrl = shutil.which("wmctrl") is not None
        self.has_xdotool = shutil.which("xdotool") is not None
        self.has_xprop = shutil.which("xprop") is not None
        self.display = bool(os.environ.get("DISPLAY"))

    def missing(self):
        return [n for n, ok in (("wmctrl", self.has_wmctrl), ("xdotool", self.has_xdotool),
                                ("xprop", self.has_xprop)) if not ok]

    # ---- discovery ----
    def list_windows(self):
        """Real application windows (no docks/desktops/shell parts), oldest first."""
        if not self.has_wmctrl:
            return []
        ok, out = _run(["wmctrl", "-lpGx"])
        wins = []
        for w in parse_wmctrl(out):
            if w.title.startswith(SHELL_PREFIX) or w.pid == 0 and not w.title:
                continue
            if self.has_xprop:
                ok2, px = _run(["xprop", "-id", w.id, "_NET_WM_STATE", "_NET_WM_WINDOW_TYPE"])
                info = parse_xprop(px) if ok2 else {"state": set(), "type": set()}
                if info["type"] & set(HIDE_TYPES) or "SKIP_TASKBAR" in info["state"]:
                    continue
                w.hidden = "HIDDEN" in info["state"]
            wins.append(w)
        return wins

    def active(self):
        if self.has_xprop:
            ok, out = _run(["xprop", "-root", "_NET_ACTIVE_WINDOW"])
            m = re.search(r"(0x[0-9a-fA-F]+)", out)
            if ok and m and int(m.group(1), 16):
                return "0x%08x" % int(m.group(1), 16)
        return None

    # ---- control ----
    def activate(self, wid):
        return self.has_wmctrl and _run(["wmctrl", "-i", "-a", wid])[0]

    def close(self, wid):
        """Politely ask the window to close (WM_DELETE_WINDOW). Never kills processes."""
        return self.has_wmctrl and _run(["wmctrl", "-i", "-c", wid])[0]

    def minimize(self, wid):
        if self.has_xdotool:
            return _run(["xdotool", "windowminimize", str(int(wid, 16))])[0]
        return self.has_wmctrl and _run(["wmctrl", "-i", "-r", wid, "-b", "add,hidden"])[0]

    def minimize_all(self):
        for w in self.list_windows():
            if not w.hidden:
                self.minimize(w.id)

    def send_key(self, combo):
        """Send a key combo (xdotool syntax, e.g. 'alt+Left') to the focused window."""
        if self.has_xdotool:
            return _run(["xdotool", "key", "--clearmodifiers", combo])[0]
        return False

    def move_resize(self, wid, x, y, w, h):
        return self.has_wmctrl and _run(["wmctrl", "-i", "-r", hex(int(wid)), "-e", f"0,{x},{y},{w},{h}"])[0]

    def set_type(self, wid, name):
        if self.has_xprop:
            _run(["xprop", "-id", hex(int(wid)), "-f", "_NET_WM_WINDOW_TYPE", "32a", "-set",
                  "_NET_WM_WINDOW_TYPE", f"_NET_WM_WINDOW_TYPE_{name}"])

    # ---- docking ----
    def make_dock(self, wid, top=0, bottom=0):
        """Mark a (not yet mapped) window as a dock and reserve screen space (struts)."""
        if not self.has_xprop:
            return False
        h = hex(int(wid))
        _run(["xprop", "-id", h, "-f", "_NET_WM_WINDOW_TYPE", "32a", "-set", "_NET_WM_WINDOW_TYPE",
              "_NET_WM_WINDOW_TYPE_DOCK"])
        _run(["xprop", "-id", h, "-f", "_NET_WM_STRUT_PARTIAL", "32c", "-set", "_NET_WM_STRUT_PARTIAL",
              f"0, 0, {top}, {bottom}, 0, 0, 0, 0, 0, 0, 0, 0"])
        _run(["xprop", "-id", h, "-f", "_NET_WM_STRUT", "32c", "-set", "_NET_WM_STRUT", f"0, 0, {top}, {bottom}"])
        return True
