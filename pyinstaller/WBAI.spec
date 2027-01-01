# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for WB AI.
# Build: python scripts/build_exe.py
a = Analysis(
    ['wb_ai/__main__.py'],
    pathex=['.'],
    binaries=[],
    datas=[
        ('wb_ai/defaults', 'wb_ai/defaults'),
        ('wb_ai/api/_ui_html.py', 'wb_ai/api/_ui_html.py'),
    ],
    hiddenimports=[
        'wb_ai.api._ui_html',
        'wb_ai.providers.local',
        'wb_ai.providers.openai',
        'wb_ai.providers.anthropic',
        'wb_ai.providers.registry',
        'wb_ai.providers.manager',
        'yaml',
        'aiosqlite',
        'PIL',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter', 'unittest', 'pydoc'],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='WB AI',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
)
