# -*- mode: python ; coding: utf-8 -*-

import os
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

block_cipher = None


a = Analysis(
    ["src\\ddl_reminder\\main.py"],
    pathex=["src"],
    binaries=[],
    datas=[
        ("src\\ddl_reminder\\ui\\assets\\app_icon.ico", "ddl_reminder\\ui\\assets"),
        ("src\\ddl_reminder\\ui\\qml", "ddl_reminder\\ui\\qml"),
    ],
    hiddenimports=[
        "PySide6.QtQml",
        "_cffi_backend",  # PyNaCl's extension imports this dynamically.
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets",
        "PySide6.QtWebEngineQuick", "PySide6.Qt3DCore", "PySide6.Qt3DRender",
        "PySide6.Qt3DInput", "PySide6.Qt3DLogic", "PySide6.Qt3DAnimation",
        "PySide6.Qt3DExtras", "PySide6.QtCharts", "PySide6.QtGraphs",
        "PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets",
        "PySide6.QtPositioning", "PySide6.QtLocation", "PySide6.QtSensors",
        "PySide6.QtSerialPort", "PySide6.QtBluetooth", "PySide6.QtNfc",
        "PySide6.QtPdf", "PySide6.QtPdfWidgets", "PySide6.QtSql",
        "PySide6.QtTest", "PySide6.QtDesigner", "PySide6.QtHelp",
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

def _should_bundle_binary(entry) -> bool:
    binary_name = os.path.basename(entry[0]).lower()
    destination_dir = os.path.dirname(entry[0]).replace("\\", "/").lower()
    if destination_dir not in ("", "."):
        return True

    return not (
        binary_name == "ucrtbase.dll"
        or binary_name.startswith("api-ms-win-")
        or binary_name.startswith("vcruntime")
        or binary_name.startswith("msvcp")
        or binary_name.startswith("icu")
    )


# Let Windows use its installed runtime, API-set shims, and ICU libraries.
# Bundling environment copies at the bundle root can shadow compatible DLLs and
# prevent Qt6 from loading with an entry-point error on the target machine.
a.binaries = [
    entry
    for entry in a.binaries
    if _should_bundle_binary(entry)
]

# QML's hook may collect every installed module. Retain the QtQuick/QtQml
# families used by this UI, including their implementation and style plugins.
# Keep the software renderer for machines without a compatible GPU driver.
def _used_qt_resource(entry):
    destination = entry[0].replace("\\", "/")
    if destination.startswith("PySide6/translations/"):
        return False
    if destination.startswith("PySide6/qml/"):
        parts = destination.split("/")[2:-1]
        return (parts in (["QtQml"], ["QtQml", "Models"], ["QtQml", "WorkerScript"])
                or parts == ["QtQuick"]
                or parts[:2] in (["QtQuick", "Templates"], ["QtQuick", "Layouts"],
                                  ["QtQuick", "Window"])
                or parts == ["QtQuick", "Controls"]
                or parts[:3] in (["QtQuick", "Controls", "Basic"],
                                  ["QtQuick", "Controls", "impl"]))
    name = Path(destination).name.lower()
    if name.startswith("qt6") and name.endswith(".dll"):
        return name[3:-4] in {
            "core", "gui", "widgets", "network", "opengl", "svg", "concurrent",
            "qml", "qmlmeta", "qmlmodels", "qmlworkerscript", "qmlnetwork", "qmlcore",
            "quick", "quicklayouts", "quicktemplates2", "quickcontrols2",
            "quickcontrols2basic", "quickcontrols2impl", "quickcontrols2basicstyleimpl",
        }
    if name in {"qtopengl.pyd", "qtquick.pyd", "qtquickcontrols2.pyd"}:
        return False
    if "/plugins/qmltooling/" in destination or "/plugins/platforminputcontexts/" in destination:
        return False
    if name == "qpdf.dll" and "/plugins/imageformats/" in destination:
        return False
    return True


a.binaries = [entry for entry in a.binaries if _used_qt_resource(entry)]
a.datas = [entry for entry in a.datas if _used_qt_resource(entry)]

# A console-subsystem executable is required for MCP stdin/stdout. Both
# executables share one _internal directory, so common dependencies ship once.
mcp_analysis = Analysis(
    ["src\\ddl_reminder\\mcp_server.py"],
    pathex=["src"],
    hiddenimports=collect_submodules("mcp.server.fastmcp"),
    excludes=["PySide6", "tkinter", "pytest"],
)
mcp_analysis.binaries = [
    entry for entry in mcp_analysis.binaries if _should_bundle_binary(entry)
]
mcp_pyz = PYZ(mcp_analysis.pure)
mcp_exe = EXE(
    mcp_pyz,
    mcp_analysis.scripts,
    [],
    exclude_binaries=True,
    name="DDL-Reminder-MCP",
    console=True,
    icon="src\\ddl_reminder\\ui\\assets\\app_icon.ico",
)

# Task Scheduler must launch a GUI-subsystem binary directly. Hiding a console
# after powershell.exe starts cannot prevent the initial console allocation.
background_analysis = Analysis(
    ["src\\ddl_reminder\\agent_background.py"],
    pathex=["src"],
    excludes=["PySide6", "mcp", "sqlalchemy", "tkinter", "pytest"],
)
background_analysis.binaries = [
    entry for entry in background_analysis.binaries if _should_bundle_binary(entry)
]
background_pyz = PYZ(background_analysis.pure)
background_exe = EXE(
    background_pyz,
    background_analysis.scripts,
    [],
    exclude_binaries=True,
    name="DDL-Reminder-Agent-Setup",
    console=False,
    disable_windowed_traceback=True,
    icon="src\\ddl_reminder\\ui\\assets\\app_icon.ico",
)

updater = Analysis(
    ["src/ddl_reminder/update_install.py"], pathex=["src"],
    excludes=["PySide6", "mcp", "sqlalchemy", "tkinter", "pytest"],
)
updater_exe = EXE(
    PYZ(updater.pure), updater.scripts, updater.binaries, updater.datas, [],
    # Leave embedded DLLs uncompressed for cross-file deduplication by Inno.
    cdict={},
    name="DDL-Reminder-Updater", console=False, disable_windowed_traceback=True,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="DDL-Reminder",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="src\\ddl_reminder\\ui\\assets\\app_icon.ico",
)
coll = COLLECT(
    exe,
    updater_exe,
    mcp_exe,
    background_exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    mcp_analysis.binaries,
    mcp_analysis.datas,
    background_analysis.binaries,
    background_analysis.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="DDL-Reminder",
)
