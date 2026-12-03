# Windows one-folder build. Setup generates config.ini on the target PC.
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files

project = Path(SPECPATH)
shared = project.parent
datas = [
    (str(shared / "icons"), "icons"),
    (str(shared / "Image" / "Capiz_State_University 2.png"), "Image"),
    (str(shared / "Image" / "Header.jpg"), "Image"),
    (str(shared / "Image" / "Foota.jpg"), "Image"),
    (str(project / "frontend" / "public" / "pictures" / "department_logo.jpg"), "pictures"),
]
datas += collect_data_files("customtkinter")

a = Analysis(
    [str(project / "Main.py")], pathex=[str(project)], binaries=[], datas=datas,
    hiddenimports=["openpyxl", "mysql.connector.plugins.mysql_native_password"],
    excludes=["torch", "torchvision", "tensorflow", "matplotlib", "IPython", "pytest", "sphinx", "PyQt5", "PyQt6", "PySide6", "numba"],
)
a.scripts.insert(0, (
    "windowed_stdio", str(project / "frontend" / "components" / "windowed_stdio.py"), "PYSOURCE",
))
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [], exclude_binaries=True, name="Main", console=False,
    icon=str(shared / "Image" / "CSD.ico"), upx=False,
)
bundle = COLLECT(exe, a.binaries, a.datas, name="Main", upx=False)

