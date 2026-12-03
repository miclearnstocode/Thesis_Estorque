"""Locate desktop assets from source or the frozen bundle."""

from pathlib import Path
import sys


def resource_path(relative_path):
    path = Path(relative_path)
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / path
    frontend = Path(__file__).resolve().parent
    if path.parts and path.parts[0] == "pictures":
        return frontend / "public" / path
    return frontend.parents[1] / path

