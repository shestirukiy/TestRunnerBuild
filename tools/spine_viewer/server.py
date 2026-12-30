import argparse
import http.server
import json
import os
import socket
import socketserver
import sys
import urllib.parse
import webbrowser

# Корень проекта: A:\1 PROJECTS\01.03.2026 Игра про гопника раннер CocosTest
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
TOOLS_DIR = os.path.dirname(SCRIPT_DIR)
REPO_DIR = os.path.dirname(TOOLS_DIR)
PROJECT_ROOT = os.path.dirname(os.path.dirname(REPO_DIR))


def find_spine_assets():
    """Ищет пары Spine .json + .atlas в папке Кеп и в assets проекта."""
    search_roots = [
        os.path.join(PROJECT_ROOT, "Кеп"),
        os.path.join(PROJECT_ROOT, "Полицейский"),
        os.path.join(REPO_DIR, "assets"),
    ]
    results = []
    seen = set()

    for base in search_roots:
        if not os.path.isdir(base):
            continue
        for root, dirs, files in os.walk(base):
            dirs[:] = [d for d in dirs if d != "Дубликаты"]
            for name in sorted(files):
                if not name.lower().endswith(".json"):
                    continue
                json_path = os.path.join(root, name)
                stem = os.path.splitext(name)[0]
                atlas_path = os.path.join(root, stem + ".atlas")
                if not os.path.isfile(atlas_path):
                    # Иногда атлас лежит как .atlas.txt
                    alt_atlas = os.path.join(root, stem + ".atlas.txt")
                    if os.path.isfile(alt_atlas):
                        atlas_path = alt_atlas
                    else:
                        continue
                # Быстрая проверка что это Spine JSON
                try:
                    with open(json_path, "r", encoding="utf-8") as f:
                        head = f.read(4096)
                    if '"skeleton"' not in head and '"bones"' not in head:
                        continue
                except Exception:
                    continue

                rel_json = os.path.relpath(json_path, PROJECT_ROOT).replace("\\", "/")
                rel_atlas = os.path.relpath(atlas_path, PROJECT_ROOT).replace("\\", "/")
                if rel_json in seen:
                    continue
                seen.add(rel_json)
                results.append({
                    "name": stem,
                    "label": rel_json,
                    "jsonUrl": "/" + urllib.parse.quote(rel_json),
                    "atlasUrl": "/" + urllib.parse.quote(rel_atlas),
                })
    return results


class SpineViewerHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=PROJECT_ROOT, **kwargs)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
        super().end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/list":
            payload = json.dumps(find_spine_assets(), ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        super().do_GET()

    def log_message(self, format, *args):
        # Тихий лог в консоль, чтобы не засорять окно батника
        pass


def pick_port(start_port=18938):
    for port in range(start_port, start_port + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    return start_port


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--open", action="store_true", help="Open browser automatically")
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args()

    port = args.port or pick_port(18938)

    class ThreadingSpineServer(socketserver.ThreadingTCPServer):
        allow_reuse_address = True
        daemon_threads = True
        request_queue_size = 64

    rel_viewer = os.path.relpath(os.path.join(SCRIPT_DIR, "index.html"), PROJECT_ROOT).replace("\\", "/")
    url = f"http://127.0.0.1:{port}/{urllib.parse.quote(rel_viewer)}"

    print(f"Spine Viewer запущен: {url}")
    print(f"Корень проекта: {PROJECT_ROOT}")
    print("Закройте это окно, чтобы остановить сервер.")

    if args.open:
        webbrowser.open(url)

    with ThreadingSpineServer(("127.0.0.1", port), SpineViewerHandler) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nОстановка сервера...")


if __name__ == "__main__":
    main()
