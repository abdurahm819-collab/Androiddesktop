#!/bin/bash
# Reverts everything install.sh did (using the manifest) and restores backed-up files.
. "$(dirname "$(readlink -f "$0")")/lib.sh"
PURGE=0
for a in "$@"; do case "$a" in
    --yes|-y) YES=1;; --dry-run) DRY=1;; --purge-config) PURGE=1;;
    -h|--help) echo "Usage: uninstall.sh [--yes] [--dry-run] [--purge-config]"; echo "  --purge-config also deletes ~/.config/androiddesktop (your layout & settings)"; exit 0;;
    *) die "unknown option $a";; esac; done

[ -f "$MANIFEST" ] || say "No install manifest found ($MANIFEST) - will only look for AndroidDesktop markers."
say "Stopping a running AndroidDesktop shell (if any)..."
run "$PROJECT_DIR/scripts/androiddesktop-ctl" quit >/dev/null 2>&1

# Process manifest newest-first.
if [ -f "$MANIFEST" ]; then
    while read -r kind a b <&3; do
        case "$kind" in
        created)
            if [ -f "$a" ] && { grep -q "AndroidDesktop wrapper" "$a" 2>/dev/null || grep -q "AndroidDesktop Settings" "$a" 2>/dev/null; }; then
                run rm -f "$a"; say "  removed $a"
                bk=$(grep "^backup $a " "$MANIFEST" | head -1 | cut -d' ' -f3-)
                [ -n "$bk" ] && [ -f "$bk" ] && { run cp -p "$bk" "$a"; say "  restored previous $a"; }
            elif [ -f "$a" ] && [ "$(basename "$a")" = rc.xml ]; then
                :   # rc.xml copied from /etc/xdg: only our block is removed below
            fi;;
        sudo-created)
            if [ -f "$a" ] && grep -q "AndroidDesktop" "$a"; then
                ask "Remove X session file $a (needs sudo)?" && { run $SUDO rm -f "$a"; say "  removed $a"; }
            fi;;
        block)
            for pair in "$MARK_BEGIN|$MARK_END" "$XML_BEGIN|$XML_END"; do
                remove_block "$a" "${pair%%|*}" "${pair##*|}" 2>/dev/null && say "  removed AndroidDesktop block from $a"
            done;;
        xinitrc)
            if grep -q "$MARK_BEGIN" "$a" 2>/dev/null; then
                bk=$(grep "^backup $a " "$MANIFEST" | tail -1 | cut -d' ' -f3-)
                if [ -n "$bk" ] && [ -f "$bk" ]; then run cp -p "$bk" "$a"; say "  restored $a from $bk"
                else run rm -f "$a"; say "  removed $a (there was none before)"; fi
            else warn "$a was modified after installation - left untouched"; fi;;
        esac
    done 3< <(tac "$MANIFEST")
fi
# markers left behind without a manifest entry
for f in "$OB_DIR/autostart" "$OB_DIR/rc.xml"; do
    [ -f "$f" ] || continue
    remove_block "$f" "$MARK_BEGIN" "$MARK_END" 2>/dev/null && say "  removed AndroidDesktop block from $f"
    remove_block "$f" "$XML_BEGIN" "$XML_END" 2>/dev/null && say "  removed AndroidDesktop block from $f"
done
command -v openbox >/dev/null && [ -n "$DISPLAY" ] && run openbox --reconfigure 2>/dev/null
[ "$PURGE" = 1 ] && ask "Delete ~/.config/androiddesktop (settings and home-screen layout)?" && run rm -rf "${XDG_CONFIG_HOME:-$HOME/.config}/androiddesktop"
[ "$DRY" = 1 ] || { mv "$MANIFEST" "$MANIFEST.done" 2>/dev/null; }
say "Uninstalled. Backups are kept in $BACKUP_ROOT. The project folder itself was not deleted."
