"""Static + stubbed checks. Run: python3 tests/test_imports.py
 1. every .py compiles          2. no undefined global names (symtable)
 3. every module imports (with a fake PyQt6)   4. internal `from x import y` names exist
 5. smoke-run of the real shell logic on stub Qt objects (Python-level only)"""
import ast, builtins, importlib, os, symtable, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tests"))
os.environ["ANDROIDDESKTOP_CONFIG_DIR"] = tempfile.mkdtemp()
FILES = sorted(p for p in ROOT.rglob("*.py") if "tests" not in p.parts and "__pycache__" not in p.parts)
bad = 0


def fail(msg):
    global bad
    bad += 1
    print("FAIL", msg)


# 1+2
def undefined(table, module_names, path):
    for sym in table.get_symbols():
        n = sym.get_name()
        if sym.is_global() and not sym.is_declared_global() and n not in module_names and n not in ('__file__', '__name__') and not hasattr(builtins, n):
            fail(f"{path.relative_to(ROOT)}: undefined name '{n}' in {table.get_name()}")
    for ch in table.get_children():
        undefined(ch, module_names, path)


for f in FILES:
    src = f.read_text()
    try:
        compile(src, str(f), "exec")
    except SyntaxError as e:
        fail(f"{f}: {e}"); continue
    top = symtable.symtable(src, str(f), "exec")
    names = {s.get_name() for s in top.get_symbols() if s.is_assigned() or s.is_imported() or s.is_namespace()}
    undefined(top, names, f)
print(f"checked {len(FILES)} files for syntax/undefined names")

# 3+4
import stub_qt; stub_qt.install()
sys.modules['PyQt6.QtWidgets'].QLineEdit.text = lambda self: ''   # stub text() must be a str
mods = [".".join(f.relative_to(ROOT).with_suffix("").parts) for f in FILES if f.name != "main.py"]
for m in mods:
    try:
        importlib.import_module(m)
    except Exception as e:
        fail(f"import {m}: {type(e).__name__}: {e}")
for f in FILES:
    for node in ast.walk(ast.parse(f.read_text())):
        if isinstance(node, ast.ImportFrom) and node.module and node.level == 0 and node.module.split(".")[0] in ("core", "modules", "shell", "settings"):
            try:
                mod = importlib.import_module(node.module)
            except Exception:
                continue
            for a in node.names:
                if not hasattr(mod, a.name):
                    fail(f"{f.relative_to(ROOT)}: '{a.name}' not in {node.module}")
print(f"imported {len(mods)} modules")

# 5 smoke
try:
    from PyQt6.QtWidgets import QApplication
    from shell.shell import Shell
    from modules import wallpaper
    sh = Shell(QApplication([]))
    sh.start()
    sh.home.refresh(); sh.refresh_apps(); sh.relayout_all()
    for n in ("go_home", "go_back", "show_recents", "show_shade", "show_power", "lock_now", "open_settings"):
        getattr(sh, n)()
    for cmd in ("home", "back", "recents", "drawer", "shade", "power", "lock", "settings", "refresh"):
        sh.command(cmd)
    for k, v in (("theme", "light"), ("ui_scale", 1.2), ("wallpaper", "preset:ocean"), ("grid_cols", 5), ("hidden_apps", ["x.desktop"])):
        sh.settings.set(k, v)
    for w in (sh.home, sh.status, sh.nav, sh.shade, sh.recents, sh.power, sh.lock, sh.headsup, sh.home.pager, sh.home.dock, sh.home.drawer.grid):
        w.paintEvent(None) if hasattr(w, "paintEvent") else None
    print("smoke run on stub Qt: OK")
except Exception as e:
    import traceback; traceback.print_exc()
    fail(f"smoke: {type(e).__name__}: {e}")
print("RESULT:", "ALL OK" if not bad else f"{bad} problem(s)")
sys.exit(1 if bad else 0)
