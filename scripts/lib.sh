#!/bin/bash
# Shared helpers for install.sh / uninstall.sh / restore_openbox.sh
PROJECT_DIR="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)"
DATA_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/androiddesktop"
BACKUP_ROOT="$DATA_DIR/backup"
MANIFEST="$DATA_DIR/install-manifest"
BIN_DIR="$HOME/.local/bin"
OB_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/openbox"
MARK_BEGIN="# >>> AndroidDesktop >>>"
MARK_END="# <<< AndroidDesktop <<<"
XML_BEGIN="<!-- >>> AndroidDesktop >>> -->"
XML_END="<!-- <<< AndroidDesktop <<< -->"
SUDO="${ANDROIDDESKTOP_SUDO-sudo}"
XS_DIR="${ANDROIDDESKTOP_XSESSION_DIR:-/usr/local/share/xsessions}"
DRY="${DRY:-0}"
YES="${YES:-0}"

say()  { printf '%s\n' "$*"; }
warn() { printf 'WARNING: %s\n' "$*" >&2; }
die()  { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
run()  { if [ "$DRY" = 1 ]; then say "[dry-run] $*"; else "$@"; fi; }

ask() {   # ask "question"  -> returns 0 for yes
    [ "$YES" = 1 ] && return 0
    local a=n; read -r -p "$1 [y/N] " a </dev/tty 2>/dev/null || a=n
    [ "$a" = y ] || [ "$a" = Y ]
}

manifest_add() { [ "$DRY" = 1 ] && return 0; mkdir -p "$DATA_DIR"; printf '%s\n' "$*" >> "$MANIFEST"; }

backup_file() {   # backup_file PATH  -> copies an existing file once per install run; records it
    local f="$1"
    [ -e "$f" ] || return 0
    [ -n "${BACKUP_DIR:-}" ] || BACKUP_DIR="$BACKUP_ROOT/$(date +%Y%m%d-%H%M%S)"
    run mkdir -p "$BACKUP_DIR"
    local dest="$BACKUP_DIR/$(echo "$f" | tr '/' '_')"
    run cp -p "$f" "$dest"
    manifest_add "backup $f $dest"
    say "  backed up $f -> $dest"
}

remove_block() {  # remove_block FILE BEGIN END  -> deletes the marked block, returns 0 if something was removed
    python3 - "$1" "$2" "$3" <<'PY'
import sys
path, b, e = sys.argv[1:4]
try:
    lines = open(path).read().split("\n")
except OSError:
    sys.exit(1)
out, skip, found = [], False, False
for l in lines:
    if l.strip() == b: skip = found = True; continue
    if skip:
        if l.strip() == e: skip = False
        continue
    out.append(l)
if found: open(path, "w").write("\n".join(out))
sys.exit(0 if found else 1)
PY
}

insert_block_before() {  # insert_block_before FILE TAG BLOCKFILE -> inserts block before the last TAG line
    python3 - "$1" "$2" "$3" <<'PY'
import sys
path, tag, blockf = sys.argv[1:4]
text, block = open(path).read(), open(blockf).read()
i = text.rfind(tag)
if i < 0: sys.exit(1)
open(path, "w").write(text[:i] + block + "\n" + text[i:])
PY
}

find_xdg_terminal() { for t in xfce4-terminal x-terminal-emulator xterm; do command -v "$t" >/dev/null && { echo "$t"; return; }; done; }
