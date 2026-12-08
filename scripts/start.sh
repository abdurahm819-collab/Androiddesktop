#!/bin/sh
# AndroidDesktop session startup: Openbox (window manager) + the supervised AndroidDesktop shell.
# Run by the display manager (sessions/AndroidDesktop.desktop), by ~/.xinitrc / startx, or by hand from a TTY.
DIR="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"

# Give the session its own D-Bus session bus if the login manager did not provide one.
if [ -z "$DBUS_SESSION_BUS_ADDRESS" ] && [ -z "$ANDROIDDESKTOP_NO_DBUS" ] && command -v dbus-run-session >/dev/null 2>&1; then
    exec dbus-run-session -- "$0" "$@"
fi

export XDG_CURRENT_DESKTOP="AndroidDesktop:Openbox"
export XDG_SESSION_DESKTOP="androiddesktop"
export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-xcb}"

STATE="${XDG_STATE_HOME:-$HOME/.local/state}/androiddesktop"
mkdir -p "$STATE"
exec >>"$STATE/session.log" 2>&1
echo "=== AndroidDesktop session start $(date) ==="

command -v xsetroot >/dev/null 2>&1 && xsetroot -solid '#101420'
[ -r "$HOME/.Xresources" ] && command -v xrdb >/dev/null 2>&1 && xrdb -merge "$HOME/.Xresources"

# Authentication agent so that polkit prompts (e.g. power actions, package tools) work.
for agent in /usr/bin/lxpolkit /usr/lib/policykit-1-gnome/polkit-gnome-authentication-agent-1 \
             /usr/libexec/polkit-mate-authentication-agent-1 /usr/libexec/polkit-gnome-authentication-agent-1; do
    [ -x "$agent" ] && { "$agent" & break; }
done

# Optional user hook (run before the shell starts).
[ -x "$HOME/.config/androiddesktop/pre-start.sh" ] && "$HOME/.config/androiddesktop/pre-start.sh"

# 1. window manager first (plain `openbox`: reads your rc.xml but NOT the Openbox autostart file,
#    so panels such as tint2/lxpanel from your old session are not started)
openbox &
OB=$!
i=0
while [ $i -lt 50 ]; do
    if command -v xprop >/dev/null 2>&1; then
        xprop -root _NET_SUPPORTING_WM_CHECK 2>/dev/null | grep -q 'window id' && break
    else
        sleep 1; break
    fi
    sleep 0.1; i=$((i + 1))
done

# 2. the shell, restarted if it crashes (a clean exit - e.g. Ctrl+Q - stops the loop)
(
    n=0
    while :; do
        python3 "$DIR/main.py"
        rc=$?
        [ "$rc" -eq 0 ] && break
        n=$((n + 1))
        echo "AndroidDesktop shell exited with $rc (restart $n)"
        [ "$n" -ge 10 ] && { echo "too many crashes - giving up"; break; }
        sleep 1
    done
) &
SUP=$!

# 3. the session lives as long as Openbox does
wait "$OB"
kill "$SUP" 2>/dev/null
echo "=== AndroidDesktop session end $(date) ==="
