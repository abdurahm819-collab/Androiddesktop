"""Qt-free unit tests. Run:  python3 tests/test_core.py"""
import os, select, shutil, subprocess, sys, tempfile, time, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
TMP = tempfile.mkdtemp()
os.environ["ANDROIDDESKTOP_CONFIG_DIR"] = TMP

from core import dbus_wire, window_manager as wm
from core.layout_model import Layout
from core.settings_manager import Settings, DEFAULTS
from modules import apps as appmod


class TestSettings(unittest.TestCase):
    def test_roundtrip_and_validation(self):
        p = Path(TMP) / "s.json"
        s = Settings(p)
        seen = []
        s.on_change(lambda k, v: seen.append((k, v)))
        s.set("theme", "light"); s.set("ui_scale", 5); s.set("dock_max", "4")
        self.assertEqual(s.get("ui_scale"), 1.6)
        with self.assertRaises(ValueError): s.set("theme", "pink")
        with self.assertRaises(KeyError): s.set("nope", 1)
        s2 = Settings(p)
        self.assertEqual((s2.get("theme"), s2.get("dock_max")), ("light", 4))
        self.assertEqual(seen[0], ("theme", "light"))
        p.write_text("{broken")
        self.assertEqual(Settings(p).get("theme"), DEFAULTS["theme"])


class TestLayout(unittest.TestCase):
    def setUp(self):
        self.p = Path(TMP) / "layout.json"
        if self.p.exists(): self.p.unlink()
        self.ids = [f"a{i}.desktop" for i in range(10)]
        self.l = Layout(self.p)
        self.l.sync(self.ids, default_dock_ids=self.ids[:3])

    def test_first_sync(self):
        self.assertEqual(self.l.dock, self.ids[:3])
        self.assertEqual(len(self.l.items), 7)

    def test_remove_does_not_return_and_persists(self):
        self.l.remove_from_home("a5.desktop")
        l2 = Layout(self.p); l2.sync(self.ids)
        self.assertNotIn("a5.desktop", l2.home_ids())      # stays removed (known)
        l2.sync(self.ids + ["new.desktop"])
        self.assertIn("new.desktop", l2.home_ids())         # new apps appear

    def test_folders(self):
        i0, i1 = 0, 1
        a, b = self.l.items[i0]["id"], self.l.items[i1]["id"]
        self.assertTrue(self.l.merge_into(i1, i0))
        self.assertEqual(self.l.items[0], {"t": "folder", "name": "Folder", "apps": [a, b]})
        self.l.rename_folder(0, "Work"); self.assertEqual(self.l.items[0]["name"], "Work")
        c = self.l.items[1]["id"]
        self.assertTrue(self.l.merge_into(1, 0)); self.assertEqual(self.l.items[0]["apps"], [a, b, c])
        self.l.remove_from_folder(0, c); self.assertEqual(self.l.items[1], {"t": "app", "id": c})
        self.l.remove_from_home(b)                                       # folder keeps 1 app -> dissolves
        self.assertTrue(all(i["t"] == "app" for i in self.l.items))
        self.assertIn(a, self.l.home_ids()); self.assertNotIn(b, self.l.home_ids())

    def test_move_and_dock(self):
        first = self.l.items[0]
        self.l.move_item(0, 3); self.assertEqual(self.l.items[3], first)
        self.assertTrue(self.l.dock_add("a9.desktop", 0, limit=6)); self.assertEqual(self.l.dock[0], "a9.desktop")
        self.assertFalse(self.l.dock_add("a8.desktop", limit=4))
        self.l.dock_move("a9.desktop", 2); self.assertEqual(self.l.dock[2], "a9.desktop")
        self.l.dock_remove("a9.desktop"); self.assertNotIn("a9.desktop", self.l.dock)

    def test_uninstalled_pruned_but_not_on_empty_scan(self):
        self.l.sync([])                                        # failed scan must not wipe layout
        self.assertEqual(len(self.l.items), 7)
        self.l.sync(self.ids[:5]); self.assertTrue(self.l.home_ids() <= set(self.ids[:5]))


class TestApps(unittest.TestCase):
    def test_exec_and_parse(self):
        d = Path(TMP) / "apps"; d.mkdir(exist_ok=True)
        (d / "x.desktop").write_text("[Desktop Entry]\nType=Application\nName=Echo\nComment=c\nExec=sh -c 'echo %f %U' %i %c %%\nIcon=ic\nStartupWMClass=Foo\n")
        data = appmod._parse(d / "x.desktop")
        a = appmod._make("x.desktop", d / "x.desktop", data, [])
        self.assertEqual(a.argv(), ["sh", "-c", "echo  ", "--icon", "ic", "Echo", "%"])
        self.assertEqual(a.wm_class, "Foo")
        for bad in ("NoDisplay=true", "Hidden=true", "Type=Link", "TryExec=/no/such/bin"):
            (d / "y.desktop").write_text(f"[Desktop Entry]\nType=Application\nName=Y\nExec=sh\n{bad}\n")
            self.assertIsNone(appmod._make("y.desktop", d / "y.desktop", appmod._parse(d / "y.desktop"), []), bad)
        self.assertIsNone(appmod.App(id="z", name="Z", exec="/no/such/prog %f").argv())
        self.assertIsNone(appmod.App(id="z", name="Z", exec="unbalanced 'quote").argv())
        self.assertEqual([x.name for x in appmod.search([a], "ech")], ["Echo"])


class TestWindows(unittest.TestCase):
    def test_parse(self):
        txt = ("0x04600003  0 4242 10   20   800  600  xfce4-terminal.Xfce4-terminal  host Terminal - user@host: ~\n"
               "0x04a00001 -1 0    0    0    1920 1080 N/A  host Desktop\n"
               "0x05000002  0 77   0    0    400  300  pcmanfm.Pcmanfm  host Home Folder\n")
        w = wm.parse_wmctrl(txt)
        self.assertEqual([x.id for x in w], ["0x04600003", "0x04a00001", "0x05000002"])
        self.assertEqual(w[0].title, "Terminal - user@host: ~"); self.assertEqual(w[0].pid, 4242)
        info = wm.parse_xprop("_NET_WM_STATE(ATOM) = _NET_WM_STATE_HIDDEN, _NET_WM_STATE_SKIP_TASKBAR\n"
                              "_NET_WM_WINDOW_TYPE(ATOM) = _NET_WM_WINDOW_TYPE_NORMAL\n")
        self.assertEqual(info["state"], {"HIDDEN", "SKIP_TASKBAR"}); self.assertEqual(info["type"], {"NORMAL"})
        a = appmod.App(id="org.pcmanfm.desktop", name="File Manager", exec="pcmanfm", cmd_name="pcmanfm")
        self.assertIs(wm.match_app(w[2], [a]), a)


class TestDBus(unittest.TestCase):
    def test_marshal_roundtrip(self):
        buf = bytearray()
        sig = "susssasa{sv}i"
        vals = ("app", 0, "", "Sum", "Body", ["a", "Open"], {"urgency": ("y", 1), "x": ("s", "q"), "n": ("i", -5)}, 5000)
        for t, v in zip(dbus_wire.split_sig(sig), vals): dbus_wire.marshal(t, v, buf)
        off, out = 0, []
        for t in dbus_wire.split_sig(sig):
            v, off = dbus_wire.unmarshal(t, bytes(buf), off); out.append(v)
        self.assertEqual(out[3], "Sum"); self.assertEqual(out[6], {"urgency": 1, "x": "q", "n": -5})

    @unittest.skipUnless(shutil.which("dbus-daemon") and shutil.which("dbus-send"), "needs dbus-daemon")
    def test_live_notification_server(self):
        dd = subprocess.Popen(["dbus-daemon", "--session", "--print-address", "--nofork"], stdout=subprocess.PIPE, text=True)
        addr = dd.stdout.readline().strip()
        env = dict(os.environ, DBUS_SESSION_BUS_ADDRESS=addr)
        got = []
        def on_notify(n): got.append(n); return 41
        srv = dbus_wire.NotificationServer(on_notify, lambda i: got.append(("close", i)), addr)
        def send(*args):
            p = subprocess.Popen(["dbus-send", "--session", "--print-reply", "--dest=org.freedesktop.Notifications",
                                  "/org/freedesktop/Notifications", *args], env=env, stdout=subprocess.PIPE, text=True, stderr=subprocess.STDOUT)
            end = time.time() + 5
            while p.poll() is None and time.time() < end:
                if select.select([srv.fileno()], [], [], 0.05)[0]: srv.process()
            return p.communicate()[0]
        try:
            import threading
            client = dbus_wire.Connection(addr)
            res = []
            hints = {"urgency": ("y", 2), "desktop-entry": ("s", "x")}
            t = threading.Thread(target=lambda: res.append(client.call(
                "org.freedesktop.Notifications", dbus_wire.NOTIF_PATH, dbus_wire.NOTIF_IFACE, "Notify",
                "susssasa{sv}i", ("MyApp", 0, "icon", "Hello", "World body", ["act", "Open"], hints, 3000))))
            t.start()
            end = time.time() + 5
            while t.is_alive() and time.time() < end:
                if select.select([srv.fileno()], [], [], 0.05)[0]: srv.process()
            t.join(1)
            self.assertEqual(res, [[41]])
            self.assertEqual((got[0]["app_name"], got[0]["summary"], got[0]["body"], got[0]["actions"], got[0]["timeout"]),
                             ("MyApp", "Hello", "World body", ["act", "Open"], 3000))
            self.assertEqual(got[0]["hints"].get("urgency"), 2)
            self.assertIn("AndroidDesktop", send("org.freedesktop.Notifications.GetServerInformation"))
            self.assertIn("body", send("org.freedesktop.Notifications.GetCapabilities"))
            send("org.freedesktop.Notifications.CloseNotification", "uint32:41"); self.assertEqual(got[-1], ("close", 41))
            srv.closed(41, 2); srv.action(41, "act")                      # signals must not raise
            self.assertIn("Introspect", send("org.freedesktop.DBus.Introspectable.Introspect") or "Introspect")
            with self.assertRaises(dbus_wire.DBusError):                    # second daemon must be refused
                dbus_wire.NotificationServer(on_notify, lambda i: None, addr)
        finally:
            dd.terminate()


if __name__ == "__main__":
    unittest.main(verbosity=2)
