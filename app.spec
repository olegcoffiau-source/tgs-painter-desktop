# PyInstaller spec for TGS Painter Desktop (Windows onefile build).
# Run inside a Wine prefix: `wine pyinstaller --clean app.spec`.

# -*- mode: python ; coding: utf-8 -*-
import os
from pathlib import Path

block_cipher = None
project_root = Path(os.path.abspath(SPECPATH))  # noqa: F821

fonts_dir = project_root / "fonts"
data_files = []
if fonts_dir.exists():
    for font in fonts_dir.iterdir():
        if font.is_file():
            data_files.append((str(font), "fonts"))

a = Analysis(
    ["run.py"],
    pathex=[str(project_root)],
    binaries=[],
    datas=data_files,
    hiddenimports=[
        "app",
        "app.main",
        "app.config",
        "app.workers",
        "app.telegram_service",
        "app.core",
        "app.core.colors",
        "app.core.constants",
        "app.core.gradient",
        "app.core.lottie_utils",
        "app.core.pack",
        "app.core.recolor",
        "app.core.text_emoji",
        "app.core.tgs",
        "app.gui",
        "app.gui.main_window",
        "app.gui.onboarding",
        "app.gui.theme",
        "app.gui.widgets",
        "app.gui.pages",
        "app.gui.pages.home",
        "app.gui.pages.palette",
        "app.gui.pages.gradient",
        "app.gui.pages.text",
        "app.gui.pages.settings",
        "aiogram",
        "aiohttp",
        "fontTools",
        "fontTools.pens.svgPathPen",
        "fontTools.varLib.instancer",
        "cryptography",
        "cryptography.hazmat.primitives.ciphers.aead",
        "PySide6.QtCore",
        "PySide6.QtGui",
        "PySide6.QtWidgets",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "numpy",
        "scipy",
        "svgpathtools",
        "svgwrite",
        "tkinter",
        "PySide6.QtNetwork",
        "PySide6.QtQml",
        "PySide6.QtQuick",
        "PySide6.QtWebEngineCore",
        "PySide6.QtWebEngineWidgets",
        "PySide6.QtMultimedia",
        "PySide6.QtMultimediaWidgets",
        "PySide6.Qt3DCore",
        "PySide6.QtCharts",
        "PySide6.QtDataVisualization",
        "PySide6.QtHelp",
        "PySide6.QtSql",
        "PySide6.QtTest",
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="TGSPainter",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
