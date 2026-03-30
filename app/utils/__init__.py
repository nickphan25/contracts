"""
Utility helpers — path resolution for PyInstaller bundled mode.
"""
import os
import sys


def resource_path(relative_path: str) -> str:
    """Get absolute path to resource, works in dev and PyInstaller bundle.

    In development: returns path relative to project root.
    In PyInstaller bundle: returns path relative to sys._MEIPASS.
    """
    if getattr(sys, 'frozen', False):
        base = sys._MEIPASS
    else:
        # app/utils/__init__.py → app/utils/ → app/ → project_root/
        base = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(base, relative_path)
