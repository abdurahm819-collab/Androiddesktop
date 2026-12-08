"""Session facts: are we inside the AndroidDesktop session, is Openbox running, what can the session do. Qt-free."""
import os
import shutil
import subprocess

from . import system_control


def in_androiddesktop_session():
    return os.environ.get("XDG_SESSION_DESKTOP") == "androiddesktop"


def window_manager_name():
    """Name of the running EWMH window manager (e.g. 'Openbox') or None."""
    if not shutil.which("xprop") or not os.environ.get("DISPLAY"):
        return None
    try:
        out = subprocess.run(["xprop", "-root", "_NET_SUPPORTING_WM_CHECK"], capture_output=True, text=True, timeout=2).stdout
        wid = out.split()[-1]
        name = subprocess.run(["xprop", "-id", wid, "_NET_WM_NAME"], capture_output=True, text=True, timeout=2).stdout
        return name.split('"')[1] if '"' in name else None
    except (OSError, subprocess.TimeoutExpired, IndexError):
        return None


def capabilities():
    """What the session can really do right now (used by --check and Settings > About)."""
    locker = system_control.find_locker()
    return {
        "androiddesktop session": in_androiddesktop_session(),
        "session type": os.environ.get("XDG_SESSION_TYPE") or ("x11" if os.environ.get("DISPLAY") else "none"),
        "window manager": window_manager_name() or "unknown",
        "log out (openbox --exit)": shutil.which("openbox") is not None,
        "restart / shut down (systemctl)": shutil.which("systemctl") is not None,
        "real screen locker": " ".join(locker) if locker else "none installed",
        "D-Bus session bus": bool(os.environ.get("DBUS_SESSION_BUS_ADDRESS")),
    }
