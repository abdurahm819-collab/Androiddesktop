"""AndroidDesktop Settings: every control changes real behaviour and is saved immediately."""
import platform
from pathlib import Path

from PyQt6.QtCore import QT_VERSION_STR, PYQT_VERSION_STR, QSize, Qt
from PyQt6.QtGui import QGuiApplication, QIcon, QImageReader, QKeySequence, QLinearGradient, QPainter, QPixmap, QColor, QShortcut
from PyQt6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QListWidget,
                             QListWidgetItem, QPushButton, QScrollArea, QSlider, QSpinBox, QStackedWidget,
                             QVBoxLayout, QWidget)

from core import session, system_info
from core.settings_manager import VERSION, PROJECT_ROOT, config_dir
from modules import apps as appmod
from modules import wallpaper
from modules.theme import T
from modules.widgets import Slider, dialog_css
from shell.dialogs import confirm

CATS = ["Display", "Home screen", "System", "About"]


def settings_css(s):
    return dialog_css(s) + (
        f"QWidget#root{{background:{T.css('surface')};}}"
        f"QListWidget{{background:transparent;color:{T.css('text')};border:none;font-size:{int(16 * s)}px;outline:0;}}"
        f"QListWidget::item{{padding:{int(14 * s)}px;border-radius:{int(16 * s)}px;}}"
        f"QListWidget::item:selected{{background:{T.css('accent')};color:{T.css('accent_text')};}}"
        f"QComboBox,QSpinBox{{background:{T.css('field')};color:{T.css('text')};border-radius:{int(12 * s)}px;"
        f"padding:{int(8 * s)}px;font-size:{int(15 * s)}px;min-width:{int(120 * s)}px;}}"
        f"QComboBox QAbstractItemView{{background:{T.css('surface')};color:{T.css('text')};}}"
        f"QCheckBox{{color:{T.css('text')};font-size:{int(15 * s)}px;spacing:{int(10 * s)}px;}}"
        f"QSlider::groove:horizontal{{height:{int(8 * s)}px;background:{T.css('field')};border-radius:{int(4 * s)}px;}}"
        f"QSlider::sub-page:horizontal{{background:{T.css('accent')};border-radius:{int(4 * s)}px;}}"
        f"QSlider::handle:horizontal{{width:{int(22 * s)}px;margin:-{int(8 * s)}px 0;border-radius:{int(11 * s)}px;"
        f"background:{T.css('accent')};}}"
        f"QScrollArea{{border:none;background:transparent;}}QScrollArea>QWidget>QWidget{{background:transparent;}}")


class SettingsWindow(QWidget):
    def __init__(self, shell):
        super().__init__(None, Qt.WindowType.FramelessWindowHint)
        self.shell, self.st = shell, shell.settings
        self.setObjectName("root")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setWindowTitle("Settings")
        s = shell.metrics.s
        root = QHBoxLayout(self)
        root.setContentsMargins(int(16 * s), int(16 * s), int(16 * s), int(16 * s))
        left = QVBoxLayout()
        title = QLabel(f"<b style='font-size:{int(26 * s)}px'>Settings</b>")
        left.addWidget(title)
        self.cats = QListWidget()
        self.cats.addItems(CATS)
        self.cats.setFixedWidth(int(240 * s))
        left.addWidget(self.cats)
        close = QPushButton("Close")
        close.clicked.connect(self.close)
        left.addWidget(close)
        root.addLayout(left)
        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)
        for build in (self._display, self._home, self._system, self._about):
            self.stack.addWidget(self._scroll(build()))
        self.cats.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.cats.setCurrentRow(0)
        QShortcut(QKeySequence("Alt+Left"), self, activated=self._back)
        QShortcut(QKeySequence("Escape"), self, activated=self.close)

    def _back(self):
        self.close()

    def open_window(self):
        m = self.shell.metrics
        self.setStyleSheet(settings_css(m.s))
        self.setGeometry(m.work)
        self.show()
        self.raise_()
        self.activateWindow()
        self.shell.wm.move_resize(int(self.winId()), m.work.x(), m.work.y(), m.work.width(), m.work.height())

    @staticmethod
    def _scroll(w):
        a = QScrollArea()
        a.setWidgetResizable(True)
        a.setWidget(w)
        a.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        return a

    def _form(self):
        w = QWidget()
        f = QFormLayout(w)
        f.setVerticalSpacing(int(16 * self.shell.metrics.s))
        f.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        return w, f

    def _combo(self, key, options):
        c = QComboBox()
        c.addItems(options)
        c.setCurrentText(str(self.st.get(key)))
        c.currentTextChanged.connect(lambda v: self.st.set(key, v))
        return c

    def _check(self, key, text):
        c = QCheckBox(text)
        c.setChecked(bool(self.st.get(key)))
        c.toggled.connect(lambda v: self.st.set(key, v))
        return c

    def _spin(self, key, lo, hi):
        sp = QSpinBox()
        sp.setRange(lo, hi)
        sp.setValue(int(self.st.get(key)))
        sp.valueChanged.connect(lambda v: self.st.set(key, v))
        return sp

    # ---- Display ----
    def _display(self):
        w, f = self._form()
        f.addRow(QLabel("<b>Wallpaper</b>"))
        self.walls = QListWidget()
        self.walls.setViewMode(QListWidget.ViewMode.IconMode)
        self.walls.setIconSize(QSize(150, 92))
        self.walls.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.walls.setMovement(QListWidget.Movement.Static)
        self.walls.setFixedHeight(int(240 * self.shell.metrics.s))
        for name, (cols, _g) in wallpaper.PRESETS.items():
            self._wall_item(f"preset:{name}", name.title(), self._gradient_icon(cols))
        for img in wallpaper.list_images():
            r = QImageReader(str(img))
            r.setAutoTransform(True)
            r.setScaledSize(QSize(150, 92))
            im = r.read()
            if not im.isNull():
                self._wall_item(str(img), img.stem, QPixmap.fromImage(im))
        self.walls.itemClicked.connect(lambda it: self.st.set("wallpaper", it.data(Qt.ItemDataRole.UserRole)))
        f.addRow(self.walls)
        pick = QPushButton("Choose an image file...")
        pick.clicked.connect(self._pick_wall)
        f.addRow(pick)
        f.addRow(QLabel(f"Put images in <code>{PROJECT_ROOT / 'assets' / 'wallpapers'}</code> or "
                        f"<code>{config_dir() / 'wallpapers'}</code> to list them here."))
        f.addRow("Theme", self._combo("theme", ["dark", "light"]))
        sc = QSlider(Qt.Orientation.Horizontal)
        sc.setRange(70, 160)
        sc.setValue(int(self.st.get("ui_scale") * 100))
        self.scale_lbl = QLabel(f"{sc.value()}%")
        sc.valueChanged.connect(lambda v: self.scale_lbl.setText(f"{v}%"))
        sc.sliderReleased.connect(lambda: self.st.set("ui_scale", sc.value() / 100))
        row = QHBoxLayout()
        row.addWidget(sc, 1)
        row.addWidget(self.scale_lbl)
        f.addRow("Interface scale", row)
        f.addRow("Icon size", self._combo("icon_size", ["small", "medium", "large"]))
        f.addRow("Dock size", self._combo("dock_size", ["small", "medium", "large"]))
        c = self.shell.controls.brightness
        if c.available():
            sl = Slider("sun")
            sl.set_value(c.get() or 0)
            sl.valueChanged.connect(c.set)
            sl.released.connect(c.set)
            f.addRow("Brightness" + (" (software)" if c.software() else ""), sl)
        else:
            f.addRow("Brightness", QLabel("Unavailable: " + c.reason()))
        return w

    @staticmethod
    def _gradient_icon(cols):
        pm = QPixmap(150, 92)
        p = QPainter(pm)
        g = QLinearGradient(0, 0, 150, 92)
        for i, c in enumerate(cols):
            g.setColorAt(i / 2, QColor(c))
        p.fillRect(pm.rect(), g)
        p.end()
        return pm

    def _wall_item(self, spec, label, pm):
        it = QListWidgetItem(QIcon(pm), label)
        it.setData(Qt.ItemDataRole.UserRole, spec)
        self.walls.addItem(it)

    def _pick_wall(self):
        path, _ = QFileDialog.getOpenFileName(self, "Choose wallpaper", str(Path.home()),
                                              "Images (*.jpg *.jpeg *.png *.webp *.bmp)")
        if path:
            self.st.set("wallpaper", path)

    # ---- Home screen ----
    def _home(self):
        w, f = self._form()
        f.addRow("Grid columns (0 = automatic)", self._spin("grid_cols", 0, 8))
        f.addRow("Grid rows (0 = automatic)", self._spin("grid_rows", 0, 6))
        f.addRow("Dock slots", self._spin("dock_max", 3, 8))
        f.addRow(self._check("show_labels", "Show app names under icons"))
        f.addRow(self._check("show_page_dots", "Show page indicator dots"))
        f.addRow(self._check("nav_bar", "Show navigation bar (Back / Home / Recents)"))
        f.addRow(self._check("heads_up", "Show pop-up notifications over apps"))
        f.addRow("Home search covers", self._combo("search_scope", ["all", "home"]))
        f.addRow(QLabel("Long-press an icon to edit the home screen; right-click an app for more options. "
                        "Dock apps are changed the same way."))
        reset = QPushButton("Reset home screen layout...")
        reset.clicked.connect(self._reset_layout)
        f.addRow(reset)
        return w

    def _reset_layout(self):
        if confirm(self.shell, "Reset home screen?", "Icons, folders and dock go back to the default arrangement. "
                   "No application is uninstalled.", "Reset"):
            self.shell.reset_layout()

    # ---- System ----
    def _system(self):
        w, f = self._form()
        from PyQt6.QtCore import QDateTime
        f.addRow("Date and time", QLabel(QDateTime.currentDateTime().toString("dddd, d MMMM yyyy  HH:mm")))
        f.addRow("Time zone", QLabel(system_info.timezone()))
        f.addRow(self._check("clock_24h", "24-hour clock"))
        am = self.shell.apps
        for label, cmds, hint in (
                ("Network settings", ("nm-connection-editor", "xfce4-terminal -e nmtui", "xterm -e nmtui"), "install network-manager-gnome"),
                ("Bluetooth settings", ("blueman-manager", "xfce4-terminal -e bluetoothctl"), "install blueman"),
                ("Audio settings", ("pavucontrol", "xfce4-terminal -e alsamixer"), "install pavucontrol")):
            b = QPushButton("Open " + label.lower())
            b.clicked.connect(lambda _=False, c=cmds, h=hint, l=label: am.open_first(*c) or self.shell.toast(f"No tool for {l.lower()} found ({h})"))
            f.addRow(label, b)
        v = self.shell.controls.volume
        if v.available():
            sl = Slider("volume")
            cur = v.get()
            sl.set_value(cur[0] if cur else 0)
            sl.valueChanged.connect(v.set)
            sl.released.connect(v.set)
            f.addRow("Volume", sl)
        else:
            f.addRow("Volume", QLabel("Unavailable: " + v.reason()))
        f.addRow("Screen lock", self._combo("lock_mode", ["auto", "system", "custom"]))
        f.addRow(QLabel("auto = real system locker when installed, otherwise the (non-secure) AndroidDesktop lock screen"))
        f.addRow("Back button sends key", self._line("back_key"))
        f.addRow(QLabel("<b>Installed applications</b> (untick to hide from launcher)"))
        self.app_list = QListWidget()
        self.app_list.setFixedHeight(int(320 * self.shell.metrics.s))
        hidden = {h if h.endswith(".desktop") else h + ".desktop" for h in self.st.get("hidden_apps")}
        self.app_list.blockSignals(True)
        for a in appmod.load_apps([]):
            it = QListWidgetItem(a.name)
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(Qt.CheckState.Unchecked if a.id in hidden else Qt.CheckState.Checked)
            it.setData(Qt.ItemDataRole.UserRole, a.id)
            self.app_list.addItem(it)
        self.app_list.blockSignals(False)
        self.app_list.itemChanged.connect(self._hidden_changed)
        f.addRow(self.app_list)
        return w

    def _line(self, key):
        from PyQt6.QtWidgets import QLineEdit
        e = QLineEdit(str(self.st.get(key)))
        e.editingFinished.connect(lambda: self.st.set(key, e.text().strip() or "alt+Left"))
        return e

    def _hidden_changed(self, _item):
        hidden = [self.app_list.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.app_list.count())
                  if self.app_list.item(i).checkState() == Qt.CheckState.Unchecked]
        self.st.set("hidden_apps", hidden)

    # ---- About ----
    def _about(self):
        w, f = self._form()
        osr = system_info.os_release()
        tot, avail = system_info.memory()
        scr = QGuiApplication.primaryScreen()
        rows = [("AndroidDesktop", VERSION), ("Operating system", osr.get("PRETTY_NAME", "unknown")),
                ("Debian version", system_info.debian_version()), ("Kernel", system_info.kernel()),
                ("Processor", system_info.cpu_model()),
                ("Memory", f"{system_info.fmt_mem(tot)} total, {system_info.fmt_mem(avail)} available"),
                ("Screen", f"{scr.size().width()} x {scr.size().height()}"),
                ("Python / Qt", f"{platform.python_version()} / Qt {QT_VERSION_STR}, PyQt {PYQT_VERSION_STR}"),
                ("Notification service", self.shell.notifs.status)]
        for k, v in rows:
            lab = QLabel(str(v))
            lab.setWordWrap(True)
            lab.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            f.addRow(k, lab)
        f.addRow("Session", QLabel("<br>".join(f"{k}: {v}" for k, v in session.capabilities().items())))
        tools = system_info.helper_tools()
        f.addRow("Helper tools", QLabel("<br>".join(f"{'&#10003;' if ok else '&#10007;'} {n}" for n, ok in tools.items())))
        return w
