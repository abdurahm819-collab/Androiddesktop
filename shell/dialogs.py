"""Confirmation / info dialogs and the per-app context menu."""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDialog, QHBoxLayout, QLabel, QMenu, QPushButton, QVBoxLayout

from modules.widgets import dialog_css


def _dialog(shell, title, text, buttons, selectable=False):
    """buttons: [(label, value, objectName)] -> chosen value (None if closed)."""
    d = QDialog()
    d.setWindowTitle("AndroidDesktop-Dialog")
    d.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
    d.setStyleSheet(dialog_css(shell.metrics.s) + "QDialog{border-radius:22px;}")
    d.setMinimumWidth(int(420 * shell.metrics.s))
    lay = QVBoxLayout(d)
    lay.setContentsMargins(*(int(26 * shell.metrics.s),) * 4)
    lay.setSpacing(int(14 * shell.metrics.s))
    t = QLabel(f"<b style='font-size:{int(20 * shell.metrics.s)}px'>{title}</b>")
    lay.addWidget(t)
    body = QLabel(text)
    body.setWordWrap(True)
    if selectable:
        body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    lay.addWidget(body)
    row = QHBoxLayout()
    row.addStretch()
    res = {"v": None}
    for label, value, name in buttons:
        b = QPushButton(label)
        if name:
            b.setObjectName(name)
        b.clicked.connect(lambda _=False, v=value: (res.__setitem__("v", v), d.accept()))
        row.addWidget(b)
    lay.addLayout(row)
    g = shell.metrics.full
    d.adjustSize()
    d.move(g.x() + (g.width() - d.width()) // 2, g.y() + (g.height() - d.height()) // 3)
    d.exec()
    return res["v"]


def confirm(shell, title, text, ok_label="OK", danger=False):
    return _dialog(shell, title, text, [("Cancel", False, ""), (ok_label, True, "danger" if danger else "primary")]) is True


def notice(shell, title, text):
    _dialog(shell, title, text, [("OK", True, "primary")])


def app_info(shell, app):
    info = shell.apps.info(app)
    rows = "".join(f"<tr><td style='padding-right:14px'><b>{k}</b></td><td>{str(v).replace('<', '&lt;')}</td></tr>"
                   for k, v in info.items())
    _dialog(shell, app.name, f"<table>{rows}</table>", [("Close", True, "primary")], selectable=True)


def uninstall(shell, app):
    plan = shell.apps.uninstall_plan(app)
    if not plan["supported"]:
        notice(shell, "Can't uninstall", plan["reason"] + "<br><br>Removing an icon from the home screen never "
               "uninstalls anything.")
        return
    ok = confirm(shell, f"Uninstall {app.name}?",
                 f"Package: <b>{plan['package']}</b><br><br>A terminal will open running:<br><code>{plan['command']}</code>"
                 "<br><br>You will be asked for your password and can still cancel there. Nothing is removed "
                 "until you confirm in the terminal.", "Open terminal", danger=True)
    if ok and not shell.apps.run_in_terminal(plan["command"]):
        notice(shell, "No terminal", "No supported terminal emulator was found. Run this yourself:<br><code>"
               + plan["command"] + "</code>")
    elif ok:
        shell.toast("Complete the uninstall in the terminal, then refresh apps (F5)")


def app_menu(shell, app, g, where):
    """Context menu for an app. where: home | dock | drawer | folder."""
    menu = QMenu()
    menu.setStyleSheet(dialog_css(shell.metrics.s))
    lay = shell.layout
    acts = {}
    if app.id not in lay.home_ids() and where in ("drawer", "dock"):
        acts[menu.addAction("Add to home screen")] = lambda: (lay.add_to_home(app.id), shell.home.refresh(),
                                                              shell.toast(f"{app.name} added to home screen"))
    if app.id in lay.dock:
        acts[menu.addAction("Remove from dock")] = lambda: (lay.dock_remove(app.id), shell.home.refresh())
    else:
        def add_dock():
            if lay.dock_add(app.id, None, shell.settings.get("dock_max")):
                shell.home.refresh()
            else:
                shell.toast("The dock is full - remove an app first")
        acts[menu.addAction("Add to dock")] = add_dock
    if app.id in lay.home_ids() and where in ("home", "folder"):
        acts[menu.addAction("Remove from home screen")] = lambda: (lay.remove_from_home(app.id), shell.home.refresh(),
                                                                  shell.home.folder_changed())
    menu.addSeparator()
    acts[menu.addAction("App info")] = lambda: app_info(shell, app)
    acts[menu.addAction("Uninstall...")] = lambda: uninstall(shell, app)
    chosen = menu.exec(g)
    if chosen in acts:
        acts[chosen]()
