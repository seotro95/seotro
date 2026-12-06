"""Mở Dance Editor trên Windows bằng Python windowed."""
import ctypes
from importlib.util import find_spec
import os
from pathlib import Path
import site
import subprocess
import sys


def enable_drag_drop():
    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        return
    packages = Path(local_app_data) / "DanceEditor" / "python"
    if packages.is_dir():
        site.addsitedir(str(packages))
    if find_spec("tkinterdnd2"):
        return
    python = Path(sys.executable).with_name("python.exe")
    if not python.is_file():
        return
    try:
        installed = subprocess.run(
            [str(python), "-m", "pip", "install", "--disable-pip-version-check", "--retries", "1",
             "--timeout", "8", "--target", str(packages), "-r",
             str(Path(__file__).with_name("requirements.txt"))],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW, timeout=25,
        )
    except (OSError, subprocess.TimeoutExpired):
        return
    if installed.returncode == 0:
        site.addsitedir(str(packages))


def launch():
    if sys.platform == "win32":
        enable_drag_drop()
    from app import main
    main()


if __name__ == "__main__":
    try:
        launch()
    except Exception as error:
        if sys.platform != "win32":
            raise
        ctypes.windll.user32.MessageBoxW(
            None, f"Không mở được Dance Editor.\n\n{error}", "Dance Editor", 0x10)
