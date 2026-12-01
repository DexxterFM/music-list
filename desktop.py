"""Ponto de entrada do Music List para a versão portátil do Windows (app nativo)."""

from __future__ import annotations

import logging
import os
import sys
import traceback
from pathlib import Path

# Diagnóstico: captura erros de importação antes do main()
try:
    import shutil
    import threading
    import time
    import logging

    import uvicorn
    import webview
except Exception as e:
    try:
        root = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
        (root / "musiclist-crash.log").write_text(
            f"IMPORT ERROR: {e}\n{traceback.format_exc()}", encoding="utf-8"
        )
    except Exception:
        pass
    sys.exit(1)


def app_root() -> Path:
    return Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent


def bundled_root() -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))


def ensure_runtime_files(root: Path) -> None:
    bundled = bundled_root()
    for name in ("static", "app", "tools"):
        target = root / name
        source = bundled / name
        if not target.exists() and source.exists():
            shutil.copytree(source, target)

    data = root / "data"
    if not data.exists():
        source = bundled / "data"
        if source.exists():
            shutil.copytree(source, data)
        else:
            (data / "downloads").mkdir(parents=True, exist_ok=True)
    else:
        (data / "downloads").mkdir(parents=True, exist_ok=True)


def wait_for_server(host: str, port: int, timeout: float = 30.0) -> bool:
    import socket

    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection((host, port), timeout=1):
                return True
        except OSError:
            time.sleep(0.3)
    return False


def main() -> None:
    root = app_root()
    ensure_runtime_files(root)
    os.environ["MUSIC_LIST_ROOT"] = str(root)

    log_path = root / "musiclist.log"
    logging.basicConfig(
        filename=str(log_path),
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    from app.main import app as fastapi_app

    # Inicia o servidor Uvicorn em thread separada
    server_thread = threading.Thread(
        target=lambda: uvicorn.run(
            fastapi_app,
            host="127.0.0.1",
            port=8890,
            log_level="warning",
            log_config=None,
            access_log=False,
        ),
        daemon=True,
    )
    server_thread.start()

    if not wait_for_server("127.0.0.1", 8890, timeout=30):
        logging.error("Servidor não iniciou a tempo")
        sys.exit(1)

    # Cria a janela nativa (WebView2 no Windows)
    window = webview.create_window(
        "Music List",
        "http://127.0.0.1:8890",
        width=1280,
        height=800,
        min_size=(900, 600),
        background_color="#0b0d12",
    )

    # Bloqueia até a janela ser fechada
    webview.start(debug=False)

    # Encerra (processo termina quando a thread principal sai)
    sys.exit(0)


if __name__ == "__main__":
    main()
