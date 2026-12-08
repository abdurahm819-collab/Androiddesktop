"""Shell orchestrator: owns every desktop component and routes actions between them."""
from types import SimpleNamespace

from PyQt6.QtCore import QObject, QRect, Qt, QTimer
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import QApplication, QLabel

from core import ipc, system_control
from core.app_manager import AppManager
from core.layout_model import Layout
from core.notifications import NotificationCenter
from core.settings_manager import Settings
from core.window_manager import SHELL_PREFIX, WindowManager
from modules.icons import IconProvider
from modules.theme import T
from modules.wallpaper import WallpaperProvider
from .base import Metrics
from .heads_up import HeadsUp
from .home_screen import HomeScreen
from .lock_screen import LockScreen
from .navigation_bar import NavBar
from .notification_shade import NotificationShade
from .power_menu import PowerMenu
from .recent_apps import RecentApps
from .status_bar import StatusBar


class Shell(QObject):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.settings = Settings()
        T.load(self.settings.get("theme"))
        self.wm = WindowManager()
        self.apps = AppManager(self.settings)
        self.layout = Layout()
        self.icons = IconProvider(self.settings.get("icon_theme"))
        self.wallpaper = WallpaperProvider(self.settings)
        self.controls = SimpleNamespace(wifi=system_control.WiFi(), bluetooth=system_control.Bluetooth(),
                                        airplane=system_control.Airplane(), night=system_control.NightLight(),
                                        volume=system_control.Volume(), brightness=system_control.Brightness())
        self.notifs = NotificationCenter(self)
        self.previews, self.settings_win, self.ipc = {}, None, None
        self.metrics = Metrics(QGuiApplication.primaryScreen().geometry(), self.settings)
        self.apps.reload()
        self._sync_layout()
        self.home = HomeScreen(self)
        self.status = StatusBar(self)
        self.nav = NavBar(self)
        self.shade = NotificationShade(self)
        self.recents = RecentApps(self)
        self.power = PowerMenu(self)
        self.lock = LockScreen(self)
        self.headsup = HeadsUp(self)
        self._toast = QLabel()
        self._toast.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint |
                                   Qt.WindowType.WindowDoesNotAcceptFocus)
        self._toast.setWindowTitle(SHELL_PREFIX + "Toast")
        self._toast.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self._toast_t = QTimer(self, singleShot=True, interval=3000)
        self._toast_t.timeout.connect(self._toast.hide)
        self.settings.on_change(self.on_setting)
        self.notifs.added.connect(self._on_notification)

    # ---- start-up ----
    def start(self):
        m = self.metrics
        self.home.setGeometry(m.work)
        self.home.refresh()
        self.home.show()
        self.wm.move_resize(int(self.home.winId()), m.work.x(), m.work.y(), m.work.width(), m.work.height())
        self.status.show_bar()
        self.nav.show_bar()
        self.notifs.start()
        self.ipc = ipc.make_server(self, self.command)
        QGuiApplication.primaryScreen().geometryChanged.connect(lambda *_: self.relayout_all())
        self.home.setFocus()
        miss = self.wm.missing()
        if miss:
            QTimer.singleShot(1500, lambda: self.toast("Missing tools: " + ", ".join(miss) +
                                                       " - install them for full window management"))

    def _sync_layout(self):
        self.layout.sync([a.id for a in self.apps.apps], self.apps.default_dock_ids(), self.settings.get("legacy_dock"))

    def relayout_all(self):
        s = self.settings
        self.metrics = m = Metrics(QGuiApplication.primaryScreen().geometry(), s)
        self.home.setGeometry(m.work)
        self.status.reposition(QRect(m.full.x(), m.full.y(), m.full.width(), m.status_h), m.status_h, 0)
        self.nav.apply()
        self.home.relayout()
        self.status.update()

    def repaint_all(self):
        for w in (self.home, self.status, self.nav, self.shade, self.recents, self.power, self.lock, self.home.drawer):
            w.update()
        self.home.refresh()

    # ---- settings reactions ----
    def on_setting(self, key, value):
        if key == "theme":
            T.load(value)
            self.repaint_all()
        elif key in ("ui_scale", "icon_size", "dock_size", "nav_bar"):
            self.relayout_all()
            self.home.refresh()
        elif key == "wallpaper":
            self.repaint_all()
        elif key in ("grid_cols", "grid_rows", "show_labels", "show_page_dots", "search_scope", "dock_max"):
            self.home.refresh()
        elif key == "hidden_apps":
            self.refresh_apps(quiet=True)
        elif key == "clock_24h":
            self.status.update()
        elif key == "icon_theme":
            self.icons = IconProvider(value)
            self.home.refresh()

    # ---- actions ----
    def launch(self, app):
        if not self.apps.launch(app):
            self.toast(f"Couldn't start {app.name} (invalid or missing command)")

    def refresh_apps(self, quiet=False):
        self.apps.reload()
        self.icons.clear()
        self._sync_layout()
        self.home.refresh()
        self.home.drawer.reload()
        if not quiet:
            self.toast(f"{len(self.apps.apps)} applications found")

    def reset_layout(self):
        lay = self.layout
        lay.items, lay.dock, lay.known, lay.fresh = [], [], set(), True
        self._sync_layout()
        self.home.refresh()

    def toast(self, msg):
        m, s = self.metrics, self.metrics.s
        self._toast.setStyleSheet(f"background:rgba(20,22,32,235);color:white;border-radius:{int(20 * s)}px;"
                                  f"padding:{int(10 * s)}px {int(22 * s)}px;font-size:{int(15 * s)}px;")
        self._toast.setText(msg)
        self._toast.adjustSize()
        self._toast.move(m.full.x() + (m.full.width() - self._toast.width()) // 2,
                         m.full.y() + m.full.height() - m.nav_h - self._toast.height() - int(24 * s))
        self._toast.show()
        self._toast.raise_()
        self._toast_t.start()

    def _home_id(self):
        return "0x%08x" % int(self.home.winId())

    def capture_active_preview(self):
        a = self.wm.active()
        if a and a != self._home_id():
            pm = QGuiApplication.primaryScreen().grabWindow(int(a, 16))
            if not pm.isNull() and pm.width() > 16:
                self.previews[a] = pm.scaledToWidth(480, Qt.TransformationMode.SmoothTransformation)

    def _close_overlays(self):
        any_open = False
        for o in (self.shade, self.recents, self.power):
            if o.isVisible():
                o.dismiss()
                any_open = True
        return any_open

    def go_home(self):
        if self.lock.isVisible():
            return
        self._close_overlays()
        self.capture_active_preview()
        self.home.reset_state()
        self.wm.minimize_all()
        self.wm.activate(self._home_id())

    def go_back(self):
        if self.lock.isVisible():
            return
        if self._close_overlays():
            return
        active = self.wm.active()
        if active is None or active == self._home_id():
            self.home.handle_back()
        else:
            self.wm.send_key(self.settings.get("back_key"))

    def show_recents(self):
        if self.lock.isVisible():
            return
        if self.recents.isVisible():
            self.recents.dismiss()
            return
        self.shade.dismiss()
        self.recents.present()

    def show_shade(self, expanded=None):
        if self.lock.isVisible():
            return
        if self.shade.isVisible():
            self.shade.dismiss()
            return
        self.recents.dismiss()
        self.shade.present(expanded)

    def show_power(self):
        self.power.present()

    def can_lock(self):
        return self.settings.get("lock_mode") != "system" or system_control.find_locker() is not None

    def lock_now(self):
        mode = self.settings.get("lock_mode")
        locker = system_control.find_locker()
        if mode in ("auto", "system") and locker:
            if not system_control.lock_session():
                self.toast("The system screen locker failed to start")
        elif mode == "system":
            self.toast("No system screen locker installed (try: sudo apt install xsecurelock or i3lock)")
        else:
            self.lock.present()

    def run_power(self, action):
        """Called only after the user confirmed in the power menu."""
        if not system_control.power_action(action):
            self.toast({"logout": "Log out failed (is Openbox running?)", "reboot": "Restart request was refused",
                        "poweroff": "Shut down request was refused"}.get(action, "Action failed"))

    def open_settings(self):
        from settings.settings_app import SettingsWindow
        if self.settings_win is None:
            self.settings_win = SettingsWindow(self)
        self.settings_win.open_window()

    def _on_notification(self, n):
        self.status.update()
        if self.settings.get("heads_up") and not self.shade.isVisible() and not self.lock.isVisible():
            self.headsup.show_notification(n)

    def command(self, cmd):
        {"home": self.go_home, "back": self.go_back, "recents": self.show_recents, "drawer": self._drawer,
         "shade": self.show_shade, "power": self.show_power, "lock": self.lock_now,
         "settings": self.open_settings, "refresh": self.refresh_apps, "quit": self.quit}[cmd]()

    def _drawer(self):
        self.go_home()
        self.home.open_drawer()

    def quit(self):
        QApplication.quit()
