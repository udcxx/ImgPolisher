# -*- mode: python ; coding: utf-8 -*-

from PyInstaller.building.osx import BUNDLE

block_cipher = None

APP_NAME = "ImgPolisher"

plist = {
    "CFBundleName": APP_NAME,
    "CFBundleDisplayName": APP_NAME,
    "CFBundleIdentifier": "com.udcxx.imgpolisher",
    "CFBundleShortVersionString": "0.1.0",
    "CFBundleVersion": "0.1.0",
    "NSHighResolutionCapable": True,

    # 対応拡張子の宣言
    "CFBundleDocumentTypes": [
        {
            "CFBundleTypeName": "PNG image",
            "CFBundleTypeRole": "Viewer",
            "LSHandlerRank": "Default",
            "LSItemContentTypes": ["public.png"],
            "CFBundleTypeExtensions": ["png"],
        },
        {
            "CFBundleTypeName": "JPEG image",
            "CFBundleTypeRole": "Viewer",
            "LSHandlerRank": "Default",
            "LSItemContentTypes": ["public.jpeg"],
            "CFBundleTypeExtensions": ["jpg", "jpeg"],
        },
    ],
}

a = Analysis(
    ["src/main.py"],
    pathex=["."],
    binaries=[],
    datas=[],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    argv_emulation=True, # Dock/Finder の open を argv に流す
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    name=APP_NAME,
)

app = BUNDLE(
    coll,
    name=f"{APP_NAME}.app",
    icon="src/assets/ico_mac.icns",
    bundle_identifier=plist["CFBundleIdentifier"],
    info_plist=plist,
)