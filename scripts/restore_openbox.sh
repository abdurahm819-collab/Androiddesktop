#!/bin/bash
# Go back to your ordinary Openbox session *right now* (and for future logins):
#  1. stop the AndroidDesktop shell (struts disappear, normal windows get the full screen back)
#  2. remove AndroidDesktop's autostart/keybind blocks (your own lines are kept)
#  3. reload Openbox and run your own autostart file, so your previous panels/tray come back
. "$(dirname "$(readlink -f "$0")")/lib.sh"
for a in "$@"; do case "$a" in --yes|-y) YES=1;; --dry-run) DRY=1;; esac; done
say "Stopping AndroidDesktop..."
"$PROJECT_DIR/scripts/androiddesktop-ctl" quit >/dev/null 2>&1 || pkill -u "$(id -u)" -f "$PROJECT_DIR/main.py"
sleep 1
for f in "$OB_DIR/autostart" "$OB_DIR/rc.xml"; do
    [ -f "$f" ] || continue
    remove_block "$f" "$MARK_BEGIN" "$MARK_END" 2>/dev/null && say "Removed AndroidDesktop block from $f"
    remove_block "$f" "$XML_BEGIN" "$XML_END" 2>/dev/null && say "Removed AndroidDesktop block from $f"
done
if command -v openbox >/dev/null && [ -n "$DISPLAY" ]; then run openbox --reconfigure; fi
if [ -n "$DISPLAY" ] && [ -f "$OB_DIR/autostart" ] && ask "Start your own Openbox autostart programs now?"; then
    run sh -c "( . '$OB_DIR/autostart' ) >/dev/null 2>&1 &"
fi
say "Done. For a permanent switch-back run scripts/uninstall.sh (restores ~/.xinitrc and removes the session entry)."
