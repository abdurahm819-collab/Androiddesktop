"""Read-only system information from /proc, /sys and /etc. Qt-free."""
import glob
import os
import platform
import shutil


def _read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read().strip()
    except OSError:
        return None


def battery():
    """{'percent': int, 'charging': bool} or None when the machine has no battery."""
    for d in sorted(glob.glob("/sys/class/power_supply/BAT*")):
        cap, st = _read(d + "/capacity"), _read(d + "/status")
        if cap and cap.isdigit():
            return {"percent": int(cap), "charging": st in ("Charging", "Full")}
    return None


def network():
    """'Wi-Fi' | 'Ethernet' | 'Offline' (link state from sysfs) or None if unknown."""
    base = "/sys/class/net"
    if not os.path.isdir(base):
        return None
    for name in sorted(os.listdir(base)):
        if name == "lo" or name.startswith(("docker", "veth", "br-", "virbr", "tun", "tap")):
            continue
        if _read(f"{base}/{name}/operstate") == "up":
            return "Wi-Fi" if os.path.isdir(f"{base}/{name}/wireless") else "Ethernet"
    return "Offline"


def os_release():
    info = {}
    for line in (_read("/etc/os-release") or "").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            info[k] = v.strip('"')
    return info


def debian_version():
    return _read("/etc/debian_version") or "unknown"


def kernel():
    return platform.release()


def cpu_model():
    for line in (_read("/proc/cpuinfo") or "").splitlines():
        if line.lower().startswith("model name"):
            return line.split(":", 1)[1].strip()
    return platform.processor() or "unknown"


def memory():
    """(total_kb, available_kb)"""
    vals = {}
    for line in (_read("/proc/meminfo") or "").splitlines():
        parts = line.replace(":", "").split()
        if len(parts) >= 2 and parts[1].isdigit():
            vals[parts[0]] = int(parts[1])
    return vals.get("MemTotal", 0), vals.get("MemAvailable", vals.get("MemFree", 0))


def timezone():
    return _read("/etc/timezone") or os.environ.get("TZ") or "unknown"


def helper_tools():
    names = ["wmctrl", "xdotool", "xprop", "nmcli", "bluetoothctl", "rfkill", "wpctl", "pactl", "amixer",
             "brightnessctl", "xrandr", "redshift", "gammastep", "pcmanfm", "xfce4-terminal",
             "i3lock", "xsecurelock", "xscreensaver-command", "light-locker-command", "loginctl", "systemctl"]
    return {n: shutil.which(n) is not None for n in names}


def fmt_mem(kb):
    return f"{kb / 1048576:.1f} GB" if kb >= 1048576 else f"{kb / 1024:.0f} MB"
