import os
import subprocess
import sys


def open_path(path):
    """Open a file or folder with the operating system's default application."""
    path = str(path)
    if sys.platform == "darwin":
        subprocess.Popen(["open", path])
    elif sys.platform.startswith("win"):
        os.startfile(path)  # noqa
    else:
        subprocess.Popen(["xdg-open", path])
