# PyInstaller spec — Sound Booster (tek klasör: dist/SoundBooster/)

from PyInstaller.utils.hooks import collect_data_files

block_cipher = None

hidden = [
    "pycaw",
    "pycaw.pycaw",
    "pycaw.callbacks",
    "pycaw.utils",
    "comtypes",
    "comtypes.client",
    "pyaudiowpatch",
    "numpy",
    "psutil",
    "audio_controller",
    "app",
    "enhancements",
    "loopback_boost",
]

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=[],
    datas=collect_data_files("customtkinter"),
    hiddenimports=hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["comtypes.test"],
    noarchive=False,
)

pyz = PYZ(a.pure, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="SoundBooster",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="SoundBooster",
)
