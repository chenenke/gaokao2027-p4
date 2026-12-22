#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Local LAN content + progress server for the Gaokao 2027 P4 desk clock.

Endpoints:
    GET  /content/YYYY-MM-DD.json   daily 8-card study payload
    GET  /content/index.json        catalogue
    POST /progress                  {"device": "...", "date": "...", "id": "...", "ts": 123}
    GET  /                          simple status page

Run:
    python server/serve.py [--port 8765]
Then set the device's content URL to: http://<PC-LAN-IP>:8765
"""
import argparse
import json
import os
import socket
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENT_DIR = os.path.join(ROOT, "content")
PROGRESS_FILE = os.path.join(ROOT, "server", "progress.jsonl")
LOCK = threading.Lock()


def local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print("[%s] %s" % (datetime.now().strftime("%H:%M:%S"), fmt % args), flush=True)

    def send_json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            mastered = set()
            if os.path.exists(PROGRESS_FILE):
                with open(PROGRESS_FILE, encoding="utf-8") as f:
                    for line in f:
                        try:
                            row = json.loads(line)
                            mastered.add(row.get("id"))
                        except Exception:
                            pass
            idx = {}
            idx_path = os.path.join(CONTENT_DIR, "index.json")
            if os.path.exists(idx_path):
                with open(idx_path, encoding="utf-8") as f:
                    idx = json.load(f)
            page = {
                "service": "gaokao2027-p4",
                "target": idx.get("target"),
                "days": idx.get("days"),
                "cards_per_day": idx.get("cards_per_day"),
                "mastered_unique_cards": len(mastered),
                "device_url": "http://%s:%d" % (local_ip(), self.server.server_port),
                "endpoints": ["GET /content/YYYY-MM-DD.json", "POST /progress"],
            }
            return self.send_json(page)

        if path.startswith("/content/"):
            name = os.path.basename(path)
            if not name.endswith(".json") or "/" in name or ".." in name:
                return self.send_json({"error": "bad path"}, 400)
            full = os.path.join(CONTENT_DIR, name)
            if not os.path.isfile(full):
                return self.send_json({"error": "not found", "date": name}, 404)
            with open(full, "rb") as f:
                data = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(data)
            return

        self.send_json({"error": "not found"}, 404)

    def do_POST(self):
        if self.path.split("?", 1)[0] != "/progress":
            return self.send_json({"error": "not found"}, 404)
        try:
            n = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(n).decode("utf-8")
            row = json.loads(raw)
        except Exception as e:
            return self.send_json({"error": "invalid json", "detail": str(e)}, 400)
        row.setdefault("received_at", datetime.now(timezone.utc).isoformat())
        row.setdefault("client", self.client_address[0])
        with LOCK:
            with open(PROGRESS_FILE, "a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        print("[PROGRESS] %s %s %s" % (row.get("date"), row.get("id"), row.get("client")), flush=True)
        return self.send_json({"ok": True})

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--bind", default="0.0.0.0")
    args = ap.parse_args()
    srv = ThreadingHTTPServer((args.bind, args.port), Handler)
    print("Gaokao 2027 content server on http://%s:%d" % (local_ip(), args.port), flush=True)
    print("Device URL: http://%s:%d" % (local_ip(), args.port), flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
