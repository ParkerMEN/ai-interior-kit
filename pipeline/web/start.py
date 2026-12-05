#!/usr/bin/env python3
"""Открыть 3D-прогулку: поднимает локальный сервер и открывает браузер.

    python start.py

Двойной щелчок по index.html не сработает: браузер не читает модель без сервера.
Сервер работает, пока открыто это окно. Ничего не отправляется в интернет.
"""
import http.server
import os
import socket
import threading
import webbrowser

os.chdir(os.path.dirname(os.path.abspath(__file__)))
if not os.path.exists(os.path.join("assets", "viewer.json")):
    raise SystemExit("Нет assets/viewer.json: сначала соберите сцену (pipeline/run_all.py).")
with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


server = http.server.ThreadingHTTPServer(("127.0.0.1", port), Quiet)
url = f"http://127.0.0.1:{port}/"
print("3D-прогулка:", url)
print("Ctrl+C или закрыть окно — остановить.")
threading.Timer(0.4, lambda: webbrowser.open(url)).start()
try:
    server.serve_forever()
except KeyboardInterrupt:
    pass
