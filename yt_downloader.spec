# yt_downloader.spec  — fixed for Tkinter TCL/TK bundling

import os
import sys
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None

# ── Find TCL/TK library folders ───────────────────────────────────────────────
tcl_root = os.path.join(sys.prefix, "tcl")
tk_datas  = []

# Collect all tcl/tk data files
if os.path.isdir(tcl_root):
    for item in os.listdir(tcl_root):
        full = os.path.join(tcl_root, item)
        if os.path.isdir(full):
            tk_datas.append((full, os.path.join("tcl", item)))

# Also grab tkinter itself
tk_datas += collect_data_files("tkinter")

a = Analysis(
    ['yt_downloader.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('icon.ico', '.'),
        ('logo.png', '.'),
        ('logo_32.png', '.'),
        ('chrome_extension', 'chrome_extension'),
    ] + tk_datas,
    hiddenimports=[
        'tkinter',
        'tkinter.ttk',
        'tkinter.filedialog',
        'tkinter.messagebox',
        '_tkinter',
        'yt_dlp',
        'yt_dlp.extractor',
        'yt_dlp.downloader',
        'yt_dlp.postprocessor',
    ] + collect_submodules('yt_dlp'),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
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
    name='YTDownloader',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='icon.ico',
    version='version_info.txt',
)
