"""Real system controls (Wi-Fi, Bluetooth, volume, brightness, night light, airplane, power, lock).
Every control reports `available` plus a human-readable `reason` when it is not. Qt-free."""
import json
import os
import re
import shutil
import subprocess


def run(cmd, timeout=4):
    """Run a command; return (ok, stdout). Never raises."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode == 0, r.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return False, ""


def have(*names):
    return next((n for n in names if shutil.which(n)), None)


class Control:
    name = ""
    toggle = True

    def available(self):
        return self.reason() == ""

    def reason(self):
        return ""


class WiFi(Control):
    name = "Wi-Fi"

    def reason(self):
        return "" if have("nmcli") else "NetworkManager (nmcli) is not installed"

    def get(self):
        ok, out = run(["nmcli", "radio", "wifi"])
        return ok and out == "enabled"

    def set(self, on):
        return run(["nmcli", "radio", "wifi", "on" if on else "off"])[0]

    def detail(self):
        ok, out = run(["nmcli", "-t", "-f", "ACTIVE,SSID", "dev", "wifi"], 5)
        if ok:
            for line in out.splitlines():
                if line.startswith("yes:"):
                    return line[4:]
        return ""


class Bluetooth(Control):
    name = "Bluetooth"

    def reason(self):
        return "" if have("bluetoothctl") else "BlueZ (bluetoothctl) is not installed"

    def get(self):
        ok, out = run(["bluetoothctl", "show"])
        return ok and "Powered: yes" in out

    def set(self, on):
        if on and have("rfkill"):
            run(["rfkill", "unblock", "bluetooth"])
        return run(["bluetoothctl", "power", "on" if on else "off"])[0]


class Airplane(Control):
    name = "Airplane mode"

    def reason(self):
        if not have("rfkill"):
            return "rfkill is not installed"
        if not os.access("/dev/rfkill", os.W_OK):
            return "no permission to control /dev/rfkill"
        return ""

    def get(self):
        ok, out = run(["rfkill", "-J"])
        if not ok:
            return False
        try:
            devs = [d for lst in json.loads(out).values() for d in lst if d.get("type") in ("wlan", "bluetooth")]
        except ValueError:
            return False
        return bool(devs) and all(d.get("soft") == "blocked" for d in devs)

    def set(self, on):
        return run(["rfkill", "block" if on else "unblock", "wlan", "bluetooth"])[0]


class Volume(Control):
    name = "Volume"
    toggle = False

    def _tool(self):
        return have("wpctl", "pactl", "amixer")

    def reason(self):
        return "" if self._tool() else "no audio tool found (install wireplumber, pulseaudio-utils or alsa-utils)"

    def get(self):
        """(percent 0-100, muted) or None."""
        t = self._tool()
        if t == "wpctl":
            ok, out = run(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"])
            m = re.search(r"([\d.]+)", out)
            if ok and m:
                return round(float(m.group(1)) * 100), "[MUTED]" in out
        elif t == "pactl":
            ok, out = run(["pactl", "get-sink-volume", "@DEFAULT_SINK@"])
            m = re.search(r"(\d+)%", out)
            ok2, mu = run(["pactl", "get-sink-mute", "@DEFAULT_SINK@"])
            if ok and m:
                return int(m.group(1)), "yes" in mu
        elif t == "amixer":
            ok, out = run(["amixer", "sget", "Master"])
            m = re.search(r"\[(\d+)%\]", out)
            if ok and m:
                return int(m.group(1)), "[off]" in out
        return None

    def set(self, pct):
        pct = max(0, min(100, int(pct)))
        t = self._tool()
        if t == "wpctl":
            return run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{pct}%"])[0]
        if t == "pactl":
            return run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{pct}%"])[0]
        if t == "amixer":
            return run(["amixer", "sset", "Master", f"{pct}%"])[0]
        return False

    def set_mute(self, mute):
        t = self._tool()
        if t == "wpctl":
            return run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "1" if mute else "0"])[0]
        if t == "pactl":
            return run(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "1" if mute else "0"])[0]
        if t == "amixer":
            return run(["amixer", "sset", "Master", "mute" if mute else "unmute"])[0]
        return False


class Brightness(Control):
    name = "Brightness"
    toggle = False

    def __init__(self):
        self._xr_output = None
        self._xr_level = 1.0

    def _sysfs(self):
        import glob
        for d in sorted(glob.glob("/sys/class/backlight/*")):
            if os.access(d + "/brightness", os.W_OK):
                return d
        return None

    def mode(self):
        if have("brightnessctl") and run(["brightnessctl", "-m"])[0]:
            return "brightnessctl"
        if self._sysfs():
            return "sysfs"
        if have("xrandr") and self._output():
            return "xrandr"
        return None

    def _output(self):
        if self._xr_output is None:
            ok, out = run(["xrandr", "--query"])
            m = re.search(r"^(\S+) connected", out, re.M) if ok else None
            self._xr_output = m.group(1) if m else ""
        return self._xr_output

    def reason(self):
        return "" if self.mode() else "no backlight access (install brightnessctl) and no xrandr output"

    def software(self):
        return self.mode() == "xrandr"

    def get(self):
        m = self.mode()
        if m == "brightnessctl":
            ok, out = run(["brightnessctl", "-m"])
            mm = re.search(r",(\d+)%", out)
            return int(mm.group(1)) if mm else None
        if m == "sysfs":
            d = self._sysfs()
            try:
                cur = int(open(d + "/brightness").read())
                mx = int(open(d + "/max_brightness").read())
                return round(cur * 100 / mx)
            except (OSError, ValueError, ZeroDivisionError):
                return None
        if m == "xrandr":
            return round(self._xr_level * 100)
        return None

    def set(self, pct):
        pct = max(5, min(100, int(pct)))
        m = self.mode()
        if m == "brightnessctl":
            return run(["brightnessctl", "set", f"{pct}%"])[0]
        if m == "sysfs":
            d = self._sysfs()
            try:
                mx = int(open(d + "/max_brightness").read())
                with open(d + "/brightness", "w") as f:
                    f.write(str(max(1, round(mx * pct / 100))))
                return True
            except (OSError, ValueError):
                return False
        if m == "xrandr":
            self._xr_level = max(0.3, pct / 100)
            return run(["xrandr", "--output", self._output(), "--brightness", f"{self._xr_level:.2f}"])[0]
        return False


class NightLight(Control):
    name = "Night light"

    def __init__(self):
        self.on = False

    def _tool(self):
        return have("redshift", "gammastep")

    def reason(self):
        return "" if self._tool() else "install redshift or gammastep"

    def get(self):
        return self.on

    def set(self, on):
        t = self._tool()
        if not t:
            return False
        ok = run([t, "-P", "-O", "4000"] if on else [t, "-x"])[0]
        if ok:
            self.on = on
        return ok


# ---------- session actions ----------
LOCKERS = [["xdg-screensaver", "lock"], ["xscreensaver-command", "-lock"], ["light-locker-command", "-l"],
           ["xflock4"], ["i3lock"], ["xsecurelock"], ["slock"], ["betterlockscreen", "-l"]]


def find_locker():
    return next((c for c in LOCKERS if shutil.which(c[0])), None)


def lock_session():
    c = find_locker()
    if not c:
        return False
    try:
        from modules.apps import spawn
        spawn(c)
        return True
    except OSError:
        return False


def power_action(action):
    """action in {'logout','reboot','poweroff'}. Callers MUST have obtained user confirmation."""
    if action == "logout":
        if shutil.which("openbox"):
            return run(["openbox", "--exit"])[0]
        return False
    if action in ("reboot", "poweroff") and shutil.which("systemctl"):
        return run(["systemctl", action], 10)[0]
    return False
