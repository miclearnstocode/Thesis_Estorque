# Windows one-folder build for the standalone student kiosk.
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files

project = Path(SPECPATH)
shared = project.parent
datas = [
    (str(shared / "icons" / "show_icon.png"), "icons"),
    (str(shared / "icons" / "hide_icon.png"), "icons"),
    (str(shared / "Image" / "Capiz_State_University 2.png"), "Image"),
]
datas += collect_data_files("customtkinter")
a = Analysis(
    [str(project / "student_grades.py")], pathex=[str(project)], binaries=[], datas=datas,
    hiddenimports=["mysql.connector.plugins.mysql_native_password"],
    excludes=["torch", "torchvision", "tensorflow", "matplotlib", "IPython", "pytest", "sphinx", "PyQt5", "PyQt6", "PySide6", "numba"],
)
a.scripts.insert(0, (
    "windowed_stdio", str(project / "frontend" / "components" / "windowed_stdio.py"), "PYSOURCE",
))
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="student_grades", console=False, upx=False)
bundle = COLLECT(exe, a.binaries, a.datas, name="student_grades", upx=False)

