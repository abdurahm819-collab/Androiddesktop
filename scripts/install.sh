#!/bin/bash
# AndroidDesktop installer. Nothing outside your home directory is touched unless you ask for --session,
# every modified file is backed up first, and everything is recorded in a manifest for uninstall.sh.
. "$(dirname "$(readlink -f "$0")")/lib.sh"

usage() { cat <<U
Usage: scripts/install.sh [options]
  (no options)    same as --user
  --user          create ~/.local/bin/androiddesktop-session, androiddesktop-ctl and a Settings launcher
  --session       register an X session "AndroidDesktop" for display managers (uses sudo for ONE file copy
                  into $XS_DIR)
  --xinitrc       make 'startx' start AndroidDesktop (backs up and replaces ~/.xinitrc)
  --autostart     start the shell from your normal Openbox session (adds a marked block to
                  $OB_DIR/autostart)
  --keybinds      add Super+key shortcuts to $OB_DIR/rc.xml (home, back, recents, drawer, shade, lock...)
  --check-deps    list missing Debian packages (installs nothing)
  --install-deps  'sudo apt install' the missing packages after asking (never upgrades, never edits sources)
  --all           --user --session --keybinds (asks before each step)
  --yes           do not ask questions      --dry-run   only print what would happen
U
}

DO_USER=0; DO_SESSION=0; DO_XINITRC=0; DO_AUTOSTART=0; DO_KEYS=0; DO_CHECK=0; DO_DEPS=0
[ $# -eq 0 ] && DO_USER=1
for a in "$@"; do case "$a" in
    --user) DO_USER=1;; --session) DO_SESSION=1;; --xinitrc) DO_XINITRC=1;; --autostart) DO_AUTOSTART=1;;
    --keybinds) DO_KEYS=1;; --check-deps) DO_CHECK=1;; --install-deps) DO_DEPS=1;;
    --all) DO_USER=1; DO_SESSION=1; DO_KEYS=1;; --yes|-y) YES=1;; --dry-run) DRY=1;;
    -h|--help) usage; exit 0;; *) usage; die "unknown option $a";;
esac; done
[ "$(id -u)" -eq 0 ] && [ -z "$ANDROIDDESKTOP_ALLOW_ROOT" ] && die "do not run the installer as root; it uses sudo only where needed."

REQUIRED="python3 python3-pyqt6 python3-pyqt6.qtsvg openbox wmctrl xdotool x11-utils"
OPTIONAL="network-manager bluez brightnessctl wireplumber pulseaudio-utils redshift xsecurelock lxpolkit"
missing() { for p in $1; do dpkg -s "$p" >/dev/null 2>&1 || printf '%s ' "$p"; done; }

if [ $DO_CHECK = 1 ] || [ $DO_DEPS = 1 ]; then
    command -v dpkg >/dev/null || die "dpkg not found - this installer targets Debian."
    mr=$(missing "$REQUIRED"); mo=$(missing "$OPTIONAL")
    say "Missing required packages: ${mr:-none}"
    say "Missing optional packages (enable extra features): ${mo:-none}"
    if [ $DO_DEPS = 1 ] && [ -n "$mr$mo" ]; then
        say "Command: sudo apt install ${mr}${mo}"
        ask "Run it now?" && run sudo apt install $mr $mo
    fi
fi

if [ $DO_USER = 1 ]; then
    say "Installing user-level files..."
    run mkdir -p "$BIN_DIR" "$DATA_DIR" "$HOME/.local/share/applications"
    run chmod +x "$PROJECT_DIR"/scripts/*.sh "$PROJECT_DIR/scripts/androiddesktop-ctl" "$PROJECT_DIR/main.py"
    for pair in "androiddesktop-session:start.sh" "androiddesktop-ctl:androiddesktop-ctl"; do
        name=${pair%%:*}; target="$PROJECT_DIR/scripts/${pair##*:}"; dest="$BIN_DIR/$name"
        if [ -e "$dest" ] && ! grep -q "AndroidDesktop wrapper" "$dest" 2>/dev/null; then
            backup_file "$dest"
        fi
        if [ "$DRY" = 1 ]; then say "[dry-run] write $dest"; else
            printf '#!/bin/sh\n# AndroidDesktop wrapper\nexec "%s" "$@"\n' "$target" > "$dest"; chmod +x "$dest"
            manifest_add "created $dest"; fi
        say "  $dest"
    done
    dsk="$HOME/.local/share/applications/androiddesktop-settings.desktop"
    if [ "$DRY" = 1 ]; then say "[dry-run] write $dsk"; else
        cat > "$dsk" <<D
[Desktop Entry]
Type=Application
Name=AndroidDesktop Settings
Comment=Wallpaper, theme, home screen and dock options
Exec=$BIN_DIR/androiddesktop-ctl settings
Icon=preferences-system
Categories=Settings;
D
        manifest_add "created $dsk"; fi
    say "  $dsk"
    case ":$PATH:" in *":$BIN_DIR:"*) ;; *) warn "$BIN_DIR is not in your PATH (new login shells add it automatically on Debian if the folder exists).";; esac
fi

if [ $DO_SESSION = 1 ]; then
    say "Registering the X session (needs sudo for one copy into $XS_DIR)..."
    sess="$BIN_DIR/androiddesktop-session"
    [ -x "$sess" ] || die "run '--user' first (it creates $sess)."
    tmp=$(mktemp); sed "s|@SESSION_EXEC@|$sess|g" "$PROJECT_DIR/sessions/AndroidDesktop.desktop" > "$tmp"
    if ask "Copy the session file to $XS_DIR/AndroidDesktop.desktop ?"; then
        run $SUDO mkdir -p "$XS_DIR" && run $SUDO cp "$tmp" "$XS_DIR/AndroidDesktop.desktop" && run $SUDO chmod 644 "$XS_DIR/AndroidDesktop.desktop"
        manifest_add "sudo-created $XS_DIR/AndroidDesktop.desktop"
        say "  Done. Choose 'AndroidDesktop' in your login screen's session menu."
    fi
    rm -f "$tmp"
fi

if [ $DO_XINITRC = 1 ]; then
    sess="$BIN_DIR/androiddesktop-session"; [ -x "$sess" ] || die "run '--user' first."
    say "This replaces ~/.xinitrc so that 'startx' starts AndroidDesktop (a backup is kept)."
    if ask "Continue?"; then
        backup_file "$HOME/.xinitrc"
        if [ "$DRY" != 1 ]; then
            printf '#!/bin/sh\n%s\n# AndroidDesktop startx entry - restore with scripts/uninstall.sh\nexec "%s"\n' "$MARK_BEGIN" "$sess" > "$HOME/.xinitrc"
            manifest_add "xinitrc $HOME/.xinitrc"; fi
        say "  ~/.xinitrc updated. Run 'startx' from a text console."
    fi
fi

if [ $DO_AUTOSTART = 1 ]; then
    say "Adding the shell to $OB_DIR/autostart (for your normal Openbox session)..."
    run mkdir -p "$OB_DIR"
    f="$OB_DIR/autostart"; backup_file "$f"
    if [ "$DRY" != 1 ]; then
        remove_block "$f" "$MARK_BEGIN" "$MARK_END" 2>/dev/null
        printf '\n%s\n( python3 "%s/main.py" >> "$HOME/.local/state/androiddesktop/shell.log" 2>&1 & )\n%s\n' "$MARK_BEGIN" "$PROJECT_DIR" "$MARK_END" >> "$f"
        mkdir -p "$HOME/.local/state/androiddesktop"
        manifest_add "block $f"; fi
    warn "If your autostart also starts a panel (tint2, lxpanel...), remove those lines or you will see both."
fi

if [ $DO_KEYS = 1 ]; then
    rc="$OB_DIR/rc.xml"
    [ -f "$rc" ] || { [ -f /etc/xdg/openbox/rc.xml ] && { run mkdir -p "$OB_DIR"; run cp /etc/xdg/openbox/rc.xml "$rc"; manifest_add "created $rc"; }; }
    if [ ! -f "$rc" ] && [ "$DRY" != 1 ]; then warn "no rc.xml found - skipping keybinds"; else
        if ask "Add Super+key shortcuts to $rc (backup first)?"; then
            backup_file "$rc"
            if [ "$DRY" != 1 ]; then
                remove_block "$rc" "$XML_BEGIN" "$XML_END" 2>/dev/null
                blk=$(mktemp); sed "s|@CTL@|$BIN_DIR/androiddesktop-ctl|g" "$PROJECT_DIR/scripts/openbox-keybinds.xml" > "$blk"
                if insert_block_before "$rc" "</keyboard>" "$blk"; then manifest_add "block $rc"; say "  shortcuts added (Super+h home, +BackSpace back, +Tab recents, +a drawer, +n shade, +l lock, +s settings, +Esc power)"
                    command -v openbox >/dev/null && openbox --reconfigure 2>/dev/null
                else warn "no </keyboard> section found in $rc - add the shortcuts manually (see scripts/openbox-keybinds.xml)"; fi
                rm -f "$blk"
            fi
        fi
    fi
fi
say "Finished. Manifest: $MANIFEST"
