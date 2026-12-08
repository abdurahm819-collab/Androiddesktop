"""Minimal pure-Python D-Bus client + org.freedesktop.Notifications server (no external packages).

Implements just enough of the D-Bus wire protocol (EXTERNAL auth, marshalling of basic types, arrays,
structs, dict entries and variants) to own the notification service name on the session bus."""
import os
import socket
import struct

ALIGN = {"y": 1, "b": 4, "n": 2, "q": 2, "i": 4, "u": 4, "x": 8, "t": 8, "d": 8, "s": 4, "o": 4, "g": 1,
         "a": 4, "v": 1, "(": 8, "{": 8}
FMT = {"n": "h", "q": "H", "i": "i", "u": "I", "x": "q", "t": "Q", "d": "d"}
METHOD_CALL, METHOD_RETURN, ERROR, SIGNAL = 1, 2, 3, 4
NO_REPLY = 1


class DBusError(Exception):
    pass


def _al(n, a):
    return (n + a - 1) & ~(a - 1)


def _pad(buf, a):
    buf.extend(b"\0" * (_al(len(buf), a) - len(buf)))


def _end(sig, i):
    c = sig[i]
    if c == "a":
        return _end(sig, i + 1)
    if c in "({":
        close, depth, j = ")" if c == "(" else "}", 0, i
        while True:
            if sig[j] in "({":
                depth += 1
            elif sig[j] in ")}":
                depth -= 1
                if depth == 0:
                    return j + 1
            j += 1
    return i + 1


def split_sig(sig):
    out, i = [], 0
    while i < len(sig):
        j = _end(sig, i)
        out.append(sig[i:j])
        i = j
    return out


def marshal(sig, val, buf):
    c = sig[0]
    if c in "so":
        b = val.encode()
        _pad(buf, 4)
        buf += struct.pack("<I", len(b)) + b + b"\0"
    elif c == "g":
        b = val.encode()
        buf.append(len(b))
        buf += b + b"\0"
    elif c == "y":
        buf.append(val)
    elif c == "b":
        _pad(buf, 4)
        buf += struct.pack("<I", 1 if val else 0)
    elif c in FMT:
        _pad(buf, ALIGN[c])
        buf += struct.pack("<" + FMT[c], val)
    elif c == "v":
        s, v = val
        marshal("g", s, buf)
        marshal(s, v, buf)
    elif c == "a":
        elem = sig[1:]
        _pad(buf, 4)
        lenpos = len(buf)
        buf += b"\0\0\0\0"
        _pad(buf, ALIGN[elem[0]])
        start = len(buf)
        items = val.items() if isinstance(val, dict) else val
        for x in items:
            marshal(elem, x, buf)
        struct.pack_into("<I", buf, lenpos, len(buf) - start)
    elif c == "(":
        _pad(buf, 8)
        for t, v in zip(split_sig(sig[1:-1]), val):
            marshal(t, v, buf)
    elif c == "{":
        _pad(buf, 8)
        k, v = split_sig(sig[1:-1])
        marshal(k, val[0], buf)
        marshal(v, val[1], buf)
    else:
        raise DBusError("cannot marshal " + sig)


def unmarshal(sig, d, off, e="<"):
    c = sig[0]
    if c in "so":
        off = _al(off, 4)
        n = struct.unpack_from(e + "I", d, off)[0]
        off += 4
        return bytes(d[off:off + n]).decode("utf-8", "replace"), off + n + 1
    if c == "g":
        n = d[off]
        return bytes(d[off + 1:off + 1 + n]).decode(), off + 2 + n
    if c == "y":
        return d[off], off + 1
    if c == "b":
        off = _al(off, 4)
        return struct.unpack_from(e + "I", d, off)[0] != 0, off + 4
    if c in FMT:
        off = _al(off, ALIGN[c])
        f = e + FMT[c]
        return struct.unpack_from(f, d, off)[0], off + struct.calcsize(f)
    if c == "v":
        s, off = unmarshal("g", d, off, e)
        return unmarshal(s, d, off, e)
    if c == "a":
        elem = sig[1:]
        off = _al(off, 4)
        n = struct.unpack_from(e + "I", d, off)[0]
        off = _al(off + 4, ALIGN[elem[0]])
        end = off + n
        items = []
        while off < end:
            v, off = unmarshal(elem, d, off, e)
            items.append(v)
        return (dict(items) if elem[0] == "{" else items), off
    if c == "(":
        off = _al(off, 8)
        vals = []
        for t in split_sig(sig[1:-1]):
            v, off = unmarshal(t, d, off, e)
            vals.append(v)
        return tuple(vals), off
    if c == "{":
        off = _al(off, 8)
        kt, vt = split_sig(sig[1:-1])
        k, off = unmarshal(kt, d, off, e)
        v, off = unmarshal(vt, d, off, e)
        return (k, v), off
    raise DBusError("cannot unmarshal " + sig)


def build_message(mtype, serial, fields, body_sig="", body=(), flags=0):
    """fields: list of (code, sig, value)."""
    bb = bytearray()
    for t, v in zip(split_sig(body_sig), body):
        marshal(t, v, bb)
    hdr = bytearray(b"l" + bytes([mtype, flags, 1]) + struct.pack("<II", len(bb), serial))
    flist = [(code, (s, v)) for code, s, v in fields]
    if body_sig:
        flist.append((8, ("g", body_sig)))
    marshal("a(yv)", flist, hdr)
    _pad(hdr, 8)
    return bytes(hdr + bb)


def parse_message(msg):
    e = "<" if msg[0:1] == b"l" else ">"
    mtype, flags = msg[1], msg[2]
    blen, serial = struct.unpack_from(e + "II", msg, 4)
    fields, off = unmarshal("a(yv)", msg, 12, e)
    f = dict(fields)
    names = {1: "path", 2: "interface", 3: "member", 4: "error_name", 5: "reply_serial", 6: "destination",
             7: "sender", 8: "signature"}
    m = {"type": mtype, "flags": flags, "serial": serial, "body": []}
    for code, v in f.items():
        if code in names:
            m[names[code]] = v
    off = _al(off, 8)
    for t in split_sig(m.get("signature", "")):
        v, off = unmarshal(t, msg, off, e)
        m["body"].append(v)
    return m


def session_address():
    addr = os.environ.get("DBUS_SESSION_BUS_ADDRESS")
    if not addr:
        p = f"/run/user/{os.getuid()}/bus"
        if os.path.exists(p):
            return "unix:path=" + p
        raise DBusError("no session bus")
    return addr


class Connection:
    def __init__(self, address=None):
        address = address or session_address()
        self.serial = 0
        self.buf = b""
        self.sock = None
        for part in address.split(";"):
            if not part.startswith("unix:"):
                continue
            kv = dict(x.split("=", 1) for x in part[5:].split(",") if "=" in x)
            path = kv.get("path") or ("\0" + kv["abstract"] if "abstract" in kv else None)
            if not path:
                continue
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                s.connect(path)
                self.sock = s
                break
            except OSError:
                s.close()
        if not self.sock:
            raise DBusError("cannot connect to " + address)
        self.sock.settimeout(3)
        uid = str(os.getuid()).encode().hex()
        self.sock.sendall(b"\0AUTH EXTERNAL " + uid.encode() + b"\r\n")
        resp = self.sock.recv(4096)
        if not resp.startswith(b"OK"):
            raise DBusError("authentication failed: %r" % resp)
        self.sock.sendall(b"BEGIN\r\n")
        self.unique = self.call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
                                "Hello")[0]

    def fileno(self):
        return self.sock.fileno()

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass

    def _next(self):
        self.serial += 1
        return self.serial

    def send(self, data):
        self.sock.setblocking(True)
        self.sock.settimeout(3)
        self.sock.sendall(data)
        self.sock.setblocking(False)

    def call(self, dest, path, iface, member, sig="", body=()):
        """Blocking method call (used during start-up only)."""
        import time
        serial = self._next()
        self.sock.settimeout(3)
        self.sock.sendall(build_message(METHOD_CALL, serial, [
            (1, "o", path), (2, "s", iface), (3, "s", member), (6, "s", dest)], sig, body))
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            for m in self._pump(block=True):
                if m.get("reply_serial") == serial:
                    if m["type"] == ERROR:
                        raise DBusError(m.get("error_name", "error"))
                    return m["body"]
        raise DBusError("timeout waiting for reply to " + member)

    def _pump(self, block=False):
        try:
            data = self.sock.recv(65536)
        except (BlockingIOError, socket.timeout):
            return []
        if not data:
            raise DBusError("connection closed")
        self.buf += data
        msgs = []
        while len(self.buf) >= 16:
            e = "<" if self.buf[0:1] == b"l" else ">"
            blen, _s, flen = struct.unpack_from(e + "III", self.buf, 4)
            total = _al(16 + flen, 8) + blen
            if len(self.buf) < total:
                break
            try:
                msgs.append(parse_message(self.buf[:total]))
            except (DBusError, struct.error, IndexError, UnicodeDecodeError):
                pass
            self.buf = self.buf[total:]
        return msgs

    def read(self):
        return self._pump()

    def reply(self, call, sig="", body=()):
        if call["flags"] & NO_REPLY:
            return
        f = [(5, "u", call["serial"])]
        if call.get("sender"):
            f.append((6, "s", call["sender"]))
        self.send(build_message(METHOD_RETURN, self._next(), f, sig, body))

    def error(self, call, name, text=""):
        f = [(4, "s", name), (5, "u", call["serial"])]
        if call.get("sender"):
            f.append((6, "s", call["sender"]))
        self.send(build_message(ERROR, self._next(), f, "s", (text,)))

    def signal(self, path, iface, member, sig="", body=()):
        self.send(build_message(SIGNAL, self._next(), [(1, "o", path), (2, "s", iface), (3, "s", member)],
                                sig, body))


NOTIF_PATH, NOTIF_IFACE, NOTIF_NAME = "/org/freedesktop/Notifications", "org.freedesktop.Notifications", \
    "org.freedesktop.Notifications"
INTROSPECT = """<!DOCTYPE node PUBLIC "-//freedesktop//DTD D-BUS Object Introspection 1.0//EN"
 "http://www.freedesktop.org/standards/dbus/1.0/introspect.dtd">
<node><interface name="org.freedesktop.Notifications">
<method name="GetCapabilities"><arg type="as" direction="out"/></method>
<method name="Notify"><arg type="s" direction="in"/><arg type="u" direction="in"/><arg type="s" direction="in"/>
<arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="as" direction="in"/>
<arg type="a{sv}" direction="in"/><arg type="i" direction="in"/><arg type="u" direction="out"/></method>
<method name="CloseNotification"><arg type="u" direction="in"/></method>
<method name="GetServerInformation"><arg type="s" direction="out"/><arg type="s" direction="out"/>
<arg type="s" direction="out"/><arg type="s" direction="out"/></method>
<signal name="NotificationClosed"><arg type="u"/><arg type="u"/></signal>
<signal name="ActionInvoked"><arg type="u"/><arg type="s"/></signal>
</interface></node>"""


class NotificationServer:
    """Owns org.freedesktop.Notifications. Callbacks: on_notify(dict)->id, on_close(id)."""

    def __init__(self, on_notify, on_close, address=None):
        self.on_notify, self.on_close = on_notify, on_close
        self.conn = Connection(address)
        r = self.conn.call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
                           "RequestName", "su", (NOTIF_NAME, 4))[0]
        if r not in (1, 4):
            self.conn.close()
            raise DBusError("another notification daemon owns the name")
        self.conn.sock.setblocking(False)

    def fileno(self):
        return self.conn.fileno()

    def process(self):
        for m in self.conn.read():
            try:
                self._handle(m)
            except Exception as ex:   # never let a bad client crash the shell
                try:
                    self.conn.error(m, "org.freedesktop.DBus.Error.Failed", str(ex))
                except Exception:
                    pass

    def _handle(self, m):
        if m["type"] != METHOD_CALL:
            return
        iface, member, c = m.get("interface"), m.get("member"), self.conn
        if iface in (NOTIF_IFACE, None) and m.get("path") == NOTIF_PATH:
            if member == "Notify":
                a = m["body"]
                nid = self.on_notify({"app_name": a[0], "replaces_id": a[1], "icon": a[2], "summary": a[3],
                                      "body": a[4], "actions": a[5], "hints": a[6], "timeout": a[7]})
                c.reply(m, "u", (nid,))
            elif member == "CloseNotification":
                self.on_close(m["body"][0])
                c.reply(m)
            elif member == "GetCapabilities":
                c.reply(m, "as", (["body", "actions", "icon-static"],))
            elif member == "GetServerInformation":
                c.reply(m, "ssss", ("AndroidDesktop", "AndroidDesktop", "2.0", "1.2"))
            else:
                c.error(m, "org.freedesktop.DBus.Error.UnknownMethod", str(member))
        elif iface == "org.freedesktop.DBus.Introspectable" and member == "Introspect":
            c.reply(m, "s", (INTROSPECT,))
        elif iface == "org.freedesktop.DBus.Peer":
            c.reply(m)
        else:
            c.error(m, "org.freedesktop.DBus.Error.UnknownMethod", str(member))

    def closed(self, nid, reason):
        self.conn.signal(NOTIF_PATH, NOTIF_IFACE, "NotificationClosed", "uu", (nid, reason))

    def action(self, nid, key):
        self.conn.signal(NOTIF_PATH, NOTIF_IFACE, "ActionInvoked", "us", (nid, key))
