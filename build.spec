# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec para gerar idb.exe
# Executar com: pyinstaller build.spec

import sys
from pathlib import Path

block_cipher = None
root = Path(SPECPATH)

a = Analysis(
    [str(root / 'src' / '__main__.py')],
    pathex=[str(root)],
    binaries=[],
    datas=[
        (str(root / 'src'), 'src'),
    ],
    hiddenimports=[
        'customtkinter',
        'apscheduler',
        'apscheduler.schedulers.background',
        'apscheduler.jobstores.sqlalchemy',
        'apscheduler.triggers.cron',
        'sqlalchemy',
        'openpyxl',
        'dotenv',
    ],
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
    name='idb',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,        # sem janela de terminal
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    uac_admin=True,       # solicita UAC automaticamente
    icon=None,            # substitua por 'icon.ico' se tiver
)
