#!/bin/bash
# Runs every automated check that works without PyQt6 / X11.
cd "$(dirname "$0")/.." || exit 1
rc=0
python3 -W ignore tests/test_core.py 2>&1 | tail -4; [ "${PIPESTATUS[0]}" -eq 0 ] || rc=1
python3 tests/test_imports.py 2>&1 | tail -6;      [ "${PIPESTATUS[0]}" -eq 0 ] || rc=1
bash tests/test_installer.sh;                      [ $? -eq 0 ] || rc=1
for f in scripts/*.sh; do bash -n "$f" || rc=1; done; sh -n scripts/start.sh scripts/androiddesktop-ctl || rc=1
echo "overall: $([ $rc -eq 0 ] && echo PASS || echo FAIL)"; exit $rc
