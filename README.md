# AndroidDesktop 2.0

An Android-tablet-style **desktop environment** for Debian 13 (Xorg + Openbox), written in Python 3 + PyQt6.
Home screen with pages, folders and dock, app drawer, notification shade with real D-Bus notifications,
quick settings that use real Linux backends, navigation bar, recent apps, lock screen, power menu and a
Settings app. Openbox stays the window manager; AndroidDesktop supplies everything you see.

> **Honest status:** the logic, installer and D-Bus notification server were tested automatically, but the
> graphical parts could only be *syntax/wiring-checked* where this was built (no PyQt6/X11 available).
> See [Testing status](#testing-status) and expect to report/fix small visual or X11 quirks on first run.

## 1. Install (Debian 13)
```bash
unzip AndroidDesktop.zip -d ~/            # creates ~/AndroidDesktop (an old v1 config.json is imported automatically)
cd ~/AndroidDesktop
scripts/install.sh --check-deps           # shows missing packages, installs nothing
scripts/install.sh --install-deps         # optional: asks, then runs 'sudo apt install <missing>' (no upgrade, no repo changes)
scripts/install.sh --user                 # ~/.local/bin/androiddesktop-session, androiddesktop-ctl, Settings launcher
python3 main.py --check                   # self-check: PyQt6, tools, number of apps found
```
Required packages: `python3-pyqt6 python3-pyqt6.qtsvg openbox wmctrl xdotool x11-utils` (see `requirements.txt`;
optional ones enable more quick settings). Nothing runs as root; `sudo` is used only if *you* choose `--install-deps` or `--session`.

## 2. Start manually
Inside an existing Openbox/X session: `cd ~/AndroidDesktop && python3 main.py`.
Control it with `~/.local/bin/androiddesktop-ctl home|back|recents|drawer|shade|power|lock|settings|refresh|quit`.
Ctrl+Q on the home screen (or `ctl quit`) stops the shell and leaves plain Openbox running.

## 3. Make it a desktop session
* **Login screen (display manager):** `scripts/install.sh --session` copies one file to
  `/usr/local/share/xsessions/AndroidDesktop.desktop` (asks, uses sudo for that single copy). Pick **AndroidDesktop** in the session menu.
* **startx:** `scripts/install.sh --xinitrc` (backs up and replaces `~/.xinitrc`), then run `startx`.
  Without touching `.xinitrc`: `startx ~/.local/bin/androiddesktop-session`.

The session script (`scripts/start.sh`) starts a D-Bus session if needed, a polkit agent if found, **Openbox** (your `rc.xml`, but
*not* the Openbox autostart file, so old panels stay away), then the shell – restarted automatically if it crashes. Log: `~/.local/state/androiddesktop/session.log`.

## 4. Start automatically after login
* New session (3 above) = starts automatically. Or, to keep your normal Openbox session and just add the shell:
  `scripts/install.sh --autostart` (adds a marked block to `~/.config/openbox/autostart`; remove any tint2/lxpanel lines yourself).
* `scripts/install.sh --keybinds` adds optional Super-key shortcuts to `rc.xml`: Super+h home, +BackSpace back, +Tab recents,
  +a drawer, +n notifications, +l lock, +s settings, +Esc power menu.

## 5. Customise the home screen
* **Long-press** an icon (or drag with the mouse after holding): edit mode. Drag icons to reorder, across pages (hold at the screen edge
  to flip pages), onto another icon to **make a folder**, onto a folder to add to it, onto the dock, or onto **Remove** at the top.
  Tap empty space / press Esc to finish. In edit mode tapping an icon opens its menu (touch-friendly).
* **Right-click** an app: Add to dock · Remove from home screen · App info · Uninstall…
* **Folders:** tap to open; the title is editable (rename); long-press/right-click an app inside → remove from folder.
* **Removing a shortcut never uninstalls anything.** *Uninstall…* only works for apt/Flatpak packages: it shows the package, asks for
  confirmation, then opens a terminal running `sudo apt remove <pkg>` (or `flatpak uninstall`) where you confirm again.
* Everything is saved to `~/.config/androiddesktop/layout.json`; settings to `config.json`. New apps appear automatically; removed ones stay removed.
* **Swipe up** on the home screen (or the grid button in the dock) = app drawer; **swipe down** (or tap/drag the status bar) = notifications & quick settings.
* Settings → Home screen: grid size, dock slots, labels, dots, search scope, reset layout.

## 6. Change the wallpaper
Settings → Display → Wallpaper: built-in gradients, images from `assets/wallpapers/` or `~/.config/androiddesktop/wallpapers/`, or
“Choose an image file…”. Or edit `wallpaper` in `~/.config/androiddesktop/config.json` (`"preset:ocean"`, `"/path/img.jpg"`).

## 7. Add / remove / reorder dock apps
Long-press a dock icon and drag it left/right to reorder, onto **Remove** to take it off the dock, or drag a home icon onto the dock. Or right-click →
*Add to dock / Remove from dock* (also from the app drawer). Dock size & slot count: Settings.

## 8. Restore the original Openbox session
* Right now: `scripts/restore_openbox.sh` – stops the shell, removes AndroidDesktop's autostart/keybind blocks, reloads Openbox and (if you agree) runs your own autostart.
* Permanently: `scripts/uninstall.sh` (below). At the login screen simply choose your old session again – nothing else was replaced.

## 9. Uninstall safely
`scripts/uninstall.sh` reads the install manifest and undoes exactly what the installer did: removes the launchers it created, restores `~/.xinitrc`
and any file it replaced from `~/.local/share/androiddesktop/backup/`, strips its marked blocks from `autostart`/`rc.xml`, and (asks first) removes the X session file.
It never deletes your files; add `--purge-config` to also delete `~/.config/androiddesktop`. Then delete `~/AndroidDesktop` if you like.

## Features and how they work
| Area | Implementation |
|---|---|
| Windows / Recents | `wmctrl` lists real windows (+`xprop` filters docks etc.), `wmctrl -a` switches, `wmctrl -c` asks a window to close (never kills processes). Previews are screenshots taken while a window was visible. |
| Back | sends `alt+Left` (configurable `back_key`) to the active app via `xdotool`; on the home screen it closes drawer/folder/edit mode. |
| Home button | minimises application windows (the home screen is a normal window kept *below* others – it is never forced above apps). |
| Status / nav bars | `_NET_WM_WINDOW_TYPE_DOCK` windows with struts, so maximised apps never cover them. |
| Notifications | the shell owns `org.freedesktop.Notifications` on the session bus (pure-Python D-Bus, no extra packages). Pop-up banners over apps, history in the shade, actions, clear-all. If another daemon (dunst, xfce4-notifyd) is running, the shade says so – stop it to use ours. |
| Quick settings | Wi-Fi `nmcli`; Bluetooth `bluetoothctl`; volume `wpctl`/`pactl`/`amixer`; brightness `brightnessctl` → sysfs → xrandr (software, labelled); night light `redshift`/`gammastep`; airplane `rfkill`. Missing backend ⇒ greyed tile “Unavailable” with the reason on tap. No fake toggles. |
| Power | Log out `openbox --exit`; Restart/Shut down `systemctl reboot/poweroff` (logind/polkit). Always a second explicit confirmation. |
| Lock | “auto”: real locker if installed (xdg-screensaver, xscreensaver, light-locker, xflock4, i3lock, xsecurelock, slock…); otherwise the AndroidDesktop lock screen, which **is not security** (stated on screen). |
| Themes | dark/light JSON in `assets/themes/`; scale, icon & dock size apply live. |

## Troubleshooting
* `python3 main.py --check` – first thing to run. `python3 tests/test_imports.py` and `bash tests/run_all.sh` need no GUI.
* **Bars cover/are covered by apps, apps ignore the bars:** needs `xprop` (x11-utils). **Recents/Home/Back do nothing:** needs `wmctrl`, `xdotool`.
* **Apps appear behind the home screen:** shouldn't happen (it is a below-layer window); check `session.log` and your Openbox `rc.xml` `<applications>` rules.
* **Icons missing:** `sudo apt install adwaita-icon-theme` or set `icon_theme` (e.g. `Papirus`) in Settings/config.
* **No notifications:** another daemon owns the name (`dunstctl`/`pkill xfce4-notifyd`), or no session bus (use the session script, which starts one).
* **Brightness “unavailable”:** `sudo apt install brightnessctl` and add yourself to the `video` group (or rely on xrandr software dimming).
* **Black screen at login:** switch to a TTY, read `~/.local/state/androiddesktop/session.log`, run `scripts/restore_openbox.sh` / `scripts/uninstall.sh`; choose another session.
* **Touchscreen:** swipes arrive as mouse events; if a touch panel does not move the pointer, check `xinput list` (Openbox/libinput).
* Crash loop: the session script gives up after 10 rapid crashes; run `python3 main.py` in a terminal to see the traceback.

## Testing status
**Tested automatically in the build environment (no PyQt6, no X11):**
desktop-entry parsing and Exec field codes; app search; settings load/save/validation/migration; home layout model (move, folders, dock, persistence, uninstall pruning);
wmctrl/xprop output parsing; D-Bus marshalling and the **notification server against a real `dbus-daemon`** (Notify, GetServerInformation, GetCapabilities, CloseNotification,
duplicate-owner refusal); shell scripts' syntax; **install → uninstall round-trip in a scratch HOME** (backups, markers, restoration byte-identical); Python syntax and undefined-name check of all
files; all modules import and the shell's Python logic runs end-to-end against a *stub* Qt (this checks wiring, not rendering). Run `bash tests/run_all.sh`.

**NOT tested – please try on your laptop:** every pixel of the GUI and real Qt behaviour (painting, fonts, animation smoothness, QMenu/QDialog popups, QScroller kinetic scrolling in the shade);
mouse/touch gestures and long-press/drag-and-drop feel; X11/Openbox behaviour (dock struts, below-layer home window, focus, window placement, minimise/activate via wmctrl);
foreign-window preview capture; real Wi-Fi/Bluetooth/volume/brightness/rfkill commands on your hardware; a real display-manager login and `startx`; screen lockers; power actions; icon-theme lookup on Debian 13;
KDE Connect / PCManFM / XFCE Terminal launching (they are launched like any app from their `.desktop` files).
