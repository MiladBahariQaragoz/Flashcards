# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec for the FlashCard desktop app.

Builds a single self-contained executable that bundles the Python runtime,
pywebview, the Qt/WebEngine backend, and the offline frontend (HTML/CSS/JS +
local KaTeX). No system Python or pip install is required to run the output.

Build:   pyinstaller FlashCard.spec
Output:  dist/FlashCard   (single-file executable)
"""

from PyInstaller.utils.hooks import collect_all

datas = [
    ("frontend", "frontend"),
]
binaries = []
hiddenimports = [
    "webview.platforms.qt",
]

# Pull in pywebview's bundled JS bridge and the qtpy shim in full.
for pkg in ("webview", "qtpy"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h


a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # Force the Qt backend: keep GTK (PyGObject) out of the bundle so pywebview
    # cannot pick a backend we did not ship.
    excludes=["gi", "gtk", "tkinter"],
    noarchive=False,
    optimize=0,
)

# Drop Qt's native "platform theme" plugins (KDE/GTK/xdg-portal). On Linux the
# native file dialog they provide (e.g. KDE's KFileWidget) enumerates folders
# through KIO worker plugins that are NOT part of this bundle — so it opens but
# lists no files. Without a platform theme, Qt falls back to its own built-in,
# fully self-contained file dialog, which needs no external plugins.
a.binaries = [b for b in a.binaries if "platformthemes" not in b[0].lower()]
a.datas = [d for d in a.datas if "platformthemes" not in d[0].lower()]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="FlashCard",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
