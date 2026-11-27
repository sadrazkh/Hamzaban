"""Hamzaban desktop entry point: starts the local backend and opens the UI in a native window.

    .venv\\Scripts\\python app.py            # desktop window
    .venv\\Scripts\\python app.py --browser  # open in the default browser instead
"""
from __future__ import annotations

import logging
import socket
import sys
import threading
import time
import webbrowser

from hamzaban import config, gpu


def _setup_logging() -> None:
    if sys.stdout is None or sys.stderr is None:  # pythonw.exe has no console
        sys.stdout = sys.stderr = open(config.LOGS / "console.log", "a", encoding="utf-8", buffering=1)
    fmt = "%(asctime)s %(levelname)s %(name)s: %(message)s"
    handlers = [logging.FileHandler(config.LOGS / "app.log", encoding="utf-8")]
    if sys.stdout:
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
        handlers.append(logging.StreamHandler(sys.stdout))
    logging.basicConfig(level=logging.INFO, format=fmt, handlers=handlers)


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class JsApi:
    """Functions the web UI can call directly through window.pywebview.api."""

    def pick_video(self):
        import webview

        kinds = ("Video / ویدیو (*.mp4;*.mkv;*.avi;*.mov;*.webm;*.m4v;*.wmv;*.ts)", "All files / همه (*.*)")
        dlg = getattr(getattr(webview, "FileDialog", None), "OPEN", None) or webview.OPEN_DIALOG
        res = webview.windows[0].create_file_dialog(dlg, allow_multiple=False, file_types=kinds)
        return res[0] if res else None

    def toggle_fullscreen(self):
        import webview

        webview.windows[0].toggle_fullscreen()
        return True


def _bind_drop(window) -> None:
    """Dropped files only expose their real path on the Python side; hand it to the UI."""
    import json

    try:
        from webview.dom import DOMEventHandler
    except ImportError:
        return

    def on_drop(e):
        files = (e.get("dataTransfer") or {}).get("files") or []
        for f in files:
            path = f.get("pywebviewFullPath")
            if path:
                window.evaluate_js(f"window.hamzabanDrop({json.dumps(path)})")
                break

    def noop(_e):
        pass

    doc = window.dom.document
    doc.events.dragenter += DOMEventHandler(noop, True, True)
    doc.events.dragover += DOMEventHandler(noop, True, True, debounce=500)
    doc.events.drop += DOMEventHandler(on_drop, True, True)


def main() -> None:
    _setup_logging()
    gpu.setup_dll_paths()
    import uvicorn

    from hamzaban import server

    port = _free_port()
    srv = uvicorn.Server(uvicorn.Config(server.app, host="127.0.0.1", port=port, log_level="warning", ws="websockets"))
    threading.Thread(target=srv.run, daemon=True, name="uvicorn").start()
    for _ in range(100):
        if srv.started:
            break
        time.sleep(0.05)
    url = f"http://127.0.0.1:{port}/"
    logging.info("UI at %s", url)

    try:
        if "--browser" in sys.argv:
            raise RuntimeError("browser requested")
        import webview

        window = webview.create_window(
            "همزبان — Hamzaban",
            url,
            width=1380,
            height=880,
            min_size=(980, 660),
            background_color="#0a0c11",
            js_api=JsApi(),
            text_select=True,
        )
        webview.start(_bind_drop, window, private_mode=False, storage_path=str(config.DATA / "webview"))
    except Exception as ex:
        logging.info("opening in browser (%s)", ex)
        webbrowser.open(url)
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
    finally:
        server.stop_all()
        srv.should_exit = True


if __name__ == "__main__":
    main()
