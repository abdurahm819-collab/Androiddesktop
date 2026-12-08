#!/usr/bin/env python3
"""AndroidDesktop - Android-style desktop shell for Debian + Openbox.

  main.py                start the shell
  main.py ctl <command>  control a running shell: home back recents drawer shade power lock settings refresh quit
  main.py --check        headless self-check (no GUI)
  main.py --version
"""
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)


def self_check():
    from core import system_info
    from core.app_manager import AppManager
    from core.settings_manager import Settings, VERSION, config_dir
    from core.window_manager import WindowManager
    print(f"AndroidDesktop {VERSION}  python {sys.version.split()[0]}")
    print("config dir:", config_dir())
    try:
        import PyQt6.QtCore as qc
        print("PyQt6 OK, Qt", qc.QT_VERSION_STR)
        for mod in ("QtSvg", "QtNetwork"):
            try:
                __import__("PyQt6." + mod)
                print(f"PyQt6.{mod} OK")
            except ImportError:
                print(f"PyQt6.{mod} MISSING")
    except ImportError:
        print("PyQt6 MISSING  ->  sudo apt install python3-pyqt6 python3-pyqt6.qtsvg")
    am = AppManager(Settings())
    print("desktop entries found:", len(am.reload()))
    wm = WindowManager()
    print("window tools missing:", ", ".join(wm.missing()) or "none")
    print("DISPLAY:", os.environ.get("DISPLAY", "(not set)"))
    from core import session
    for k, v in session.capabilities().items():
        print(f"  {k}: {v}")
    for k, v in system_info.helper_tools().items():
        print(f"  {'ok     ' if v else 'missing'} {k}")
    return 0


def main():
    args = sys.argv[1:]
    if args[:1] == ["ctl"]:
        from core.ipc import COMMANDS, send_command
        cmd = args[1] if len(args) > 1 else "home"
        if cmd not in COMMANDS:
            print("unknown command; use one of:", " ".join(COMMANDS))
            return 2
        ok = send_command(cmd)
        if not ok:
            print("AndroidDesktop is not running")
        return 0 if ok else 1
    if "--version" in args:
        from core.settings_manager import VERSION
        print(VERSION)
        return 0
    if "--check" in args:
        return self_check()
    from core.ipc import send_command
    if send_command("ping"):
        print("AndroidDesktop is already running on this display")
        return 0
    import signal
    from PyQt6.QtWidgets import QApplication
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    app = QApplication(sys.argv)
    app.setApplicationName("AndroidDesktop")
    app.setQuitOnLastWindowClosed(False)
    from shell.shell import Shell
    shell = Shell(app)
    shell.start()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
