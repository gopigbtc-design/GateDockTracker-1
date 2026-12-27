# PyInstaller spec - builds dist/GateDockTracker/GateDockTracker.exe (one folder, bundled into the setup by Inno Setup)
# Run from the repository root:  pyinstaller packaging/gdt.spec --noconfirm
import os
import sys

from PyInstaller.utils.hooks import collect_submodules

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
BACKEND = os.path.join(ROOT, "backend")

hidden = (collect_submodules("uvicorn") + collect_submodules("app") +
          ["pymssql", "pymssql._mssql", "sqlalchemy.dialects.mssql.pymssql", "sqlalchemy.dialects.sqlite",
           "email.mime.multipart", "email.mime.text", "multipart", "python_multipart", "winservice"])
if sys.platform == "win32":
    hidden += ["win32timezone", "win32serviceutil", "win32service", "win32event", "servicemanager"]

a = Analysis(
    [os.path.join(BACKEND, "gdt_server.py")],
    pathex=[BACKEND],
    binaries=[],
    datas=[(os.path.join(BACKEND, "web"), "web"), (os.path.join(BACKEND, "assets"), "assets")],
    hiddenimports=hidden,
    excludes=["tests", "tkinter", "pytest", "playwright", "IPython", "matplotlib", "numpy", "pandas"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="GateDockTracker",
    console=True,
    icon=os.path.join(SPECPATH, "app.ico"),
    version=os.path.join(SPECPATH, "version_info.txt") if sys.platform == "win32" else None,
    uac_admin=False,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="GateDockTracker")
