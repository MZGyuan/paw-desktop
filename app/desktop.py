from __future__ import annotations

import threading
import webbrowser
import os
import subprocess

from .config import settings
from .main import run


def main() -> None:
    url = f"http://{settings.host}:{settings.port}/"
    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    try:
        import webview  # Optional shell. Browser fallback remains supported.
    except ImportError:
        edge = next((candidate for candidate in [
            os.path.join(os.environ.get("ProgramFiles(x86)", ""), "Microsoft", "Edge", "Application", "msedge.exe"),
            os.path.join(os.environ.get("ProgramFiles", ""), "Microsoft", "Edge", "Application", "msedge.exe"),
        ] if os.path.isfile(candidate)), None)
        if edge:
            subprocess.Popen([edge, f"--app={url}", "--new-window"])
        else:
            webbrowser.open(url)
        thread.join()
        return
    webview.create_window("PAW V0.1 Alpha", url, width=1360, height=860, min_size=(980, 650))
    webview.start()


if __name__ == "__main__":
    main()
