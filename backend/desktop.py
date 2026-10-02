"""Desktop entry point: serves API + built frontend on one port, no MongoDB needed."""
import os
import sys
import threading
import time
import webbrowser

os.environ.setdefault("USE_LOCAL_DB", "1")
os.environ.setdefault("CORS_ORIGINS", "*")

BASE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))

if sys.platform == "win32":
    try:
        import ctypes
        ctypes.windll.kernel32.SetConsoleTitleW("Guide Map Creator")
    except Exception:
        pass

import uvicorn
from fastapi.staticfiles import StaticFiles

from server import app

build_dir = os.path.join(BASE, "frontend_build")
if not os.path.isdir(build_dir):
    build_dir = os.path.join(BASE, "..", "frontend", "build")
if os.path.isdir(build_dir):
    app.mount("/", StaticFiles(directory=build_dir, html=True), name="static")


def _open_browser():
    time.sleep(1.5)
    webbrowser.open("http://127.0.0.1:8001")


if __name__ == "__main__":
    threading.Thread(target=_open_browser, daemon=True).start()
    print("Guide Map Creator running at http://127.0.0.1:8001  (close this window to stop)")
    uvicorn.run(app, host="127.0.0.1", port=8001, log_level="warning")
