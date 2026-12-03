# Keep the repository-level build command pointed at the desktop app spec.
from pathlib import Path

spec = Path(SPECPATH) / "thesis_copy" / "Main.spec"
SPECPATH = str(spec.parent)
exec(compile(spec.read_bytes(), str(spec), "exec"))

