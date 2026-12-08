"""Tiny single-instance command channel: `main.py ctl <command>` talks to the running shell."""
import os
import re
import socket
import tempfile

COMMANDS = ("home", "back", "recents", "drawer", "shade", "power", "lock", "settings", "refresh", "quit", "ping")


def socket_path():
    rt = os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir()
    return f"{rt}/androiddesktop-{re.sub(r'[^A-Za-z0-9]', '_', os.environ.get('DISPLAY', ':0'))}.sock"


def send_command(cmd, timeout=1.0):
    """Client side (no Qt needed). Returns True if a running shell accepted the command."""
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        s.connect(socket_path())
        s.sendall(cmd.encode() + b"\n")
        return s.recv(16).startswith(b"ok")
    except OSError:
        return False
    finally:
        s.close()


def make_server(parent, handler):
    """Server side (inside the shell). handler(cmd:str)."""
    from PyQt6.QtNetwork import QLocalServer
    srv = QLocalServer(parent)
    path = socket_path()
    QLocalServer.removeServer(path)
    if not srv.listen(path):
        return None

    def on_conn():
        sock = srv.nextPendingConnection()

        def read():
            cmd = bytes(sock.readAll()).decode("utf-8", "replace").strip()
            sock.write(b"ok\n")
            sock.flush()
            sock.disconnectFromServer()
            if cmd in COMMANDS and cmd != "ping":
                handler(cmd)
        sock.readyRead.connect(read)
    srv.newConnection.connect(on_conn)
    return srv
