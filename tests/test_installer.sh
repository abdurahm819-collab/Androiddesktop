#!/bin/bash
# Installer/uninstaller round-trip in a throw-away HOME. Run: bash tests/test_installer.sh
set -u
S="$(cd "$(dirname "$0")/../scripts" && pwd)"
T=$(mktemp -d); export HOME="$T/home" ANDROIDDESKTOP_ALLOW_ROOT=1 ANDROIDDESKTOP_SUDO= ANDROIDDESKTOP_XSESSION_DIR="$T/xs"
mkdir -p "$HOME/.config/openbox" "$HOME/.local/bin"; cd "$HOME"
printf '#!/bin/sh\nexec openbox-session\n' > .xinitrc
printf 'tint2 &\n' > .config/openbox/autostart
printf '<openbox_config>\n<keyboard>\n</keyboard>\n</openbox_config>\n' > .config/openbox/rc.xml
printf 'mine\n' > .local/bin/androiddesktop-ctl
cp .xinitrc o.x; cp .config/openbox/autostart o.a; cp .config/openbox/rc.xml o.r; cp .local/bin/androiddesktop-ctl o.c
fail=0; chk() { if eval "$2"; then echo "ok   $1"; else echo "FAIL $1"; fail=1; fi; }
bash "$S/install.sh" --all --xinitrc --autostart --yes --dry-run >/dev/null 2>&1
chk "dry-run changes nothing" "cmp -s o.x .xinitrc && [ ! -e .local/bin/androiddesktop-session ]"
bash "$S/install.sh" --user --session --xinitrc --autostart --keybinds --yes >/dev/null 2>&1
chk "wrapper + session file created" "[ -x .local/bin/androiddesktop-session ] && grep -q androiddesktop-session '$T/xs/AndroidDesktop.desktop'"
chk "xinitrc points at session" "grep -q androiddesktop-session .xinitrc"
chk "autostart keeps user lines + adds block" "grep -q tint2 .config/openbox/autostart && grep -q main.py .config/openbox/autostart"
chk "rc.xml keybinds valid XML" "python3 -c \"import xml.dom.minidom as m; m.parse('.config/openbox/rc.xml')\" && grep -q 'ctl recents' .config/openbox/rc.xml"
chk "backups exist" "[ -d .local/share/androiddesktop/backup ]"
bash "$S/uninstall.sh" --yes >/dev/null 2>&1
chk "xinitrc restored identically" "cmp -s o.x .xinitrc"
chk "autostart restored" "diff -q <(cat o.a) <(sed -e :a -e '/^\n*\$/{\$d;N;ba' -e '}' .config/openbox/autostart) >/dev/null"
chk "rc.xml restored" "diff -q <(tr -d '\n ' < o.r) <(tr -d '\n ' < .config/openbox/rc.xml) >/dev/null"
chk "previous wrapper restored" "cmp -s o.c .local/bin/androiddesktop-ctl"
chk "session file + settings launcher removed" "[ ! -e '$T/xs/AndroidDesktop.desktop' ] && [ ! -e .local/share/applications/androiddesktop-settings.desktop ]"
rm -rf "$T"; exit $fail
