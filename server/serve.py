#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Gaokao 2027 content + progress server with web admin console.

Zero third-party dependencies (Python 3.8+ stdlib only). Works on a LAN for the
ESP32-P4 desk clock and is ready for online deployment behind Caddy/Nginx.

Device API (optional Bearer token when GAOKAO_DEVICE_TOKEN / admin token is set):
    GET  /content/YYYY-MM-DD.json   daily 8-card study payload
    GET  /content/index.json        catalogue
    POST /progress                  {"date": "...", "id": "...", "client": "..."}
    GET  /                          JSON status
    GET  /health                    health probe

Admin console:
    GET  /admin                     single-page web UI
    POST /api/admin/login           {"password": "..."} -> HttpOnly cookie
    ...  /api/admin/*               authenticated JSON API

Run:
    python server/serve.py [--port 8765] [--bind 0.0.0.0] [--data-dir PATH]
Env:
    GAOKAO_ADMIN_PASSWORD, GAOKAO_DEVICE_TOKEN, GAOKAO_DATA_DIR,
    GAOKAO_BANK_DIR, GAOKAO_CONTENT_DIR
"""
import argparse
import hmac
import json
import os
import secrets
from datetime import datetime
import socket
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from admin_ui import HTML as ADMIN_HTML
from auth import Auth, COOKIE_NAME, SESSION_TTL
from store import Store, safe_date, utc_now

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAX_BODY = 4 * 1024 * 1024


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
    protocol_version = "HTTP/1.1"
    server_version = "Gaokao2027/1.0"

    def log_message(self, fmt, *args):
        print("[%s] %s" % (datetime.now().strftime("%H:%M:%S"), fmt % args), flush=True)

    # ---------------- low-level helpers ----------------

    def send_bytes(self, data, content_type="application/json; charset=utf-8", code=200, headers=None):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def send_json(self, obj, code=200, headers=None):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_bytes(body, code=code, headers=headers)

    def send_html(self, text, code=200):
        self.send_bytes(text.encode("utf-8"), "text/html; charset=utf-8", code)

    def client_ip(self):
        xff = self.headers.get("X-Forwarded-For", "")
        if xff:
            return xff.split(",")[0].strip()
        return self.client_address[0]

    def read_json(self):
        try:
            n = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            raise ValueError("invalid content length")
        if n < 0 or n > MAX_BODY:
            raise ValueError("request body too large")
        raw = self.rfile.read(n).decode("utf-8") if n else "{}"
        return json.loads(raw) if raw.strip() else {}

    def auth_ok(self):
        cookies = Auth.parse_cookie(self.headers.get("Cookie"))
        return self.server.auth.verify_token(cookies.get(COOKIE_NAME))

    def require_admin(self):
        if self.auth_ok():
            return True
        self.send_json({"error": "unauthorized"}, 401)
        return False

    def device_token_ok(self):
        """Validate device token when enabled; disabled -> public (legacy LAN)."""
        expected = self.server.device_token
        if not expected:
            return True
        auth = self.headers.get("Authorization", "")
        supplied = auth[7:].strip() if auth[:7].lower() == "bearer " else ""
        if not supplied:
            supplied = self.headers.get("X-Device-Token", "").strip()
        return hmac.compare_digest(supplied, expected)

    def require_device_token(self):
        if self.device_token_ok():
            return True
        self.send_json({"error": "device token required"}, 401)
        return False

    def cookie_header(self, token, max_age=SESSION_TTL):
        parts = ["%s=%s" % (COOKIE_NAME, token), "HttpOnly", "Path=/", "SameSite=Strict",
                 "Max-Age=%d" % max_age]
        proto = self.headers.get("X-Forwarded-Proto", "")
        if proto.lower() == "https" or os.environ.get("GAOKAO_COOKIE_SECURE") == "1":
            parts.append("Secure")
        return "; ".join(parts)

    # ---------------- device API ----------------

    def do_GET(self):
        url = urllib.parse.urlsplit(self.path)
        path = url.path
        store = self.server.store

        if path in ("/", "/index.html"):
            if not self.require_device_token():
                return
            mastered = {r.get("id") for r in store.read_progress() if r.get("id")}
            idx = store.index()
            return self.send_json({
                "service": "gaokao2027-p4",
                "target": idx.get("target"),
                "days": idx.get("days"),
                "cards_per_day": idx.get("cards_per_day"),
                "mastered_unique_cards": len(mastered),
                "device_url": "http://%s:%d" % (local_ip(), self.server.server_port),
                "admin_url": "http://%s:%d/admin" % (local_ip(), self.server.server_port),
                "endpoints": ["GET /content/YYYY-MM-DD.json", "POST /progress", "GET /health"],
            })

        if path == "/health":
            return self.send_json({"ok": True, "time": utc_now()})

        if path in ("/admin", "/admin/"):
            return self.send_html(ADMIN_HTML)

        if path.startswith("/content/"):
            if not self.require_device_token():
                return
            name = os.path.basename(path)
            if not name.endswith(".json") or "/" in name or ".." in name:
                return self.send_json({"error": "bad path"}, 400)
            if name != "index.json" and not safe_date(name[:-5]):
                return self.send_json({"error": "bad path"}, 400)
            full = os.path.join(store.content_dir, name)
            if not os.path.isfile(full):
                return self.send_json({"error": "not found", "date": name}, 404)
            with open(full, "rb") as f:
                data = f.read()
            return self.send_bytes(data, "application/json; charset=utf-8",
                                   headers={"Cache-Control": "no-cache"})

        if path.startswith("/api/admin/"):
            return self.admin_get(path, urllib.parse.parse_qs(url.query))

        self.send_json({"error": "not found"}, 404)

    def do_POST(self):
        path = urllib.parse.urlsplit(self.path).path
        if path == "/progress":
            if not self.require_device_token():
                return
            return self.on_progress()
        if path.startswith("/api/admin/"):
            return self.admin_call("POST", path)
        self.send_json({"error": "not found"}, 404)

    def do_PUT(self):
        path = urllib.parse.urlsplit(self.path).path
        if path.startswith("/api/admin/"):
            return self.admin_call("PUT", path)
        self.send_json({"error": "not found"}, 404)

    def do_DELETE(self):
        path = urllib.parse.urlsplit(self.path).path
        if path.startswith("/api/admin/"):
            return self.admin_call("DELETE", path)
        self.send_json({"error": "not found"}, 404)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Device-Token")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def on_progress(self):
        try:
            row = self.read_json()
        except Exception as e:
            return self.send_json({"error": "invalid json", "detail": str(e)}, 400)
        if not isinstance(row, dict):
            return self.send_json({"error": "invalid json"}, 400)
        day = safe_date(row.get("date"))
        cid = str(row.get("id") or "").strip()
        if not day or not cid or len(cid) > 64:
            return self.send_json({"error": "missing date or id"}, 400)
        ip = self.client_ip()
        clean = {
            "date": day.isoformat(),
            "id": cid,
            "device": str(row.get("device") or row.get("client") or ip),
            "client": str(row.get("client") or ip),
            "received_at": utc_now(),
        }
        for k in ("ts", "firmware", "note"):
            if k in row:
                clean[k] = row[k]
        self.server.store.append_progress(clean)
        print("[PROGRESS] %s %s %s" % (clean["date"], clean["id"], clean["client"]), flush=True)
        return self.send_json({"ok": True})

    # ---------------- admin API ----------------

    def admin_get(self, path, query):
        auth = self.server.auth
        store = self.server.store
        q1 = lambda k: (query.get(k, [""])[0] or "").strip()

        if path == "/api/admin/session":
            if not self.auth_ok():
                return self.send_json({"error": "unauthorized"}, 401)
            return self.send_json({"ok": True})
        if not self.require_admin():
            return

        if path == "/api/admin/overview":
            return self.send_json(store.overview())
        if path == "/api/admin/cards":
            return self.send_json(store.all_cards())
        if path == "/api/admin/cards/export":
            body = json.dumps(store.all_cards(), ensure_ascii=False, indent=2).encode("utf-8")
            return self.send_bytes(body, "application/json; charset=utf-8",
                                   headers={"Content-Disposition": 'attachment; filename="bank.json"'})
        if path == "/api/admin/days":
            return self.send_json(store.daily_file(q1("date") or None) or {})
        if path == "/api/admin/progress":
            rows = store.read_progress()
            day, dev = q1("date"), q1("device")
            if day:
                rows = [r for r in rows if r.get("date") == day]
            if dev:
                rows = [r for r in rows if dev in (str(r.get("device") or ""), str(r.get("client") or ""))]
            return self.send_json(rows)
        if path == "/api/admin/progress/export.csv":
            data = store.export_progress_csv(q1("date") or None, q1("device") or None)
            return self.send_bytes(data, "text/csv; charset=utf-8",
                                   headers={"Content-Disposition": 'attachment; filename="progress.csv"'})
        if path == "/api/admin/device-token":
            return self.send_json({
                "token": self.server.device_token,
                "enabled": bool(self.server.device_token),
                "env_override": bool(self.server.env_device_token),
            })
        if path == "/api/admin/devices":
            return self.send_json(store.device_stats())
        if path == "/api/admin/audit":
            return self.send_json(store.read_audit(80))
        self.send_json({"error": "not found"}, 404)

    def admin_call(self, method, path):
        auth = self.server.auth
        store = self.server.store
        ip = self.client_ip()

        if path == "/api/admin/login" and method == "POST":
            try:
                body = self.read_json()
            except Exception as e:
                return self.send_json({"error": "invalid json", "detail": str(e)}, 400)
            ok, result = auth.login(body.get("password"), ip)
            if not ok:
                store.audit("login_fail", ip)
                return self.send_json({"error": result}, 401)
            store.audit("login", ip)
            return self.send_json({"ok": True}, headers={"Set-Cookie": self.cookie_header(result)})

        if not self.require_admin():
            return
        try:
            body = self.read_json()
        except Exception as e:
            return self.send_json({"error": "invalid json", "detail": str(e)}, 400)

        if path == "/api/admin/logout" and method == "POST":
            store.audit("logout", ip)
            return self.send_json({"ok": True}, headers={"Set-Cookie": self.cookie_header("", 0)})

        if path == "/api/admin/password" and method == "POST":
            try:
                auth.change_password(body.get("password"))
            except ValueError as e:
                return self.send_json({"error": str(e)}, 400)
            store.audit("change_password", ip)
            return self.send_json({"ok": True})

        if path == "/api/admin/device-token" and method == "POST":
            action = str(body.get("action") or "set")
            try:
                if action == "generate":
                    new_token = secrets.token_urlsafe(18)
                    store.set_device_token(new_token, self.server.env_device_token)
                    self.server.device_token = new_token
                elif action == "clear":
                    store.set_device_token("", self.server.env_device_token)
                    self.server.device_token = ""
                else:
                    new_token = store.set_device_token(body.get("token"),
                                                       self.server.env_device_token)
                    self.server.device_token = new_token
            except ValueError as e:
                return self.send_json({"error": str(e)}, 400)
            store.audit("device_token_" + action, "enabled=%s" % bool(self.server.device_token))
            return self.send_json({
                "token": self.server.device_token,
                "enabled": bool(self.server.device_token),
                "env_override": bool(self.server.env_device_token),
            })

        if path == "/api/admin/generate" and method == "POST":
            try:
                res = store.generate_daily(write_builtin=bool(body.get("builtin", True)))
            except ValueError as e:
                return self.send_json({"error": str(e)}, 400)
            store.audit("generate", json.dumps(res, ensure_ascii=False))
            return self.send_json(res)

        if path == "/api/admin/cards" and method == "POST":
            try:
                card = store.upsert_card(body)
            except ValueError as e:
                return self.send_json({"error": str(e)}, 400)
            store.audit("card_add", card["id"])
            return self.send_json(card, 201)

        if path == "/api/admin/cards/import" and method == "POST":
            try:
                total = store.import_cards(body.get("cards"), replace=bool(body.get("replace")))
            except ValueError as e:
                return self.send_json({"error": str(e)}, 400)
            store.audit("card_import", "replace=%s total=%d" % (bool(body.get("replace")), total))
            return self.send_json({"ok": True, "total": total})

        if path.startswith("/api/admin/cards/"):
            cid = urllib.parse.unquote(path[len("/api/admin/cards/"):])
            if method == "PUT":
                try:
                    card = store.upsert_card(body, existing_id=cid)
                except ValueError as e:
                    return self.send_json({"error": str(e)}, 400)
                store.audit("card_update", card["id"])
                return self.send_json(card)
            if method == "DELETE":
                removed = store.delete_card(cid)
                if not removed:
                    return self.send_json({"error": "not found"}, 404)
                store.audit("card_delete", cid)
                return self.send_json({"ok": True})

        if path == "/api/admin/progress" and method == "DELETE":
            if not body.get("confirm"):
                return self.send_json({"error": "add confirm=true to clear progress"}, 400)
            store.clear_progress()
            store.audit("clear_progress", ip)
            return self.send_json({"ok": True})

        self.send_json({"error": "not found"}, 404)


def build_server(bind, port, data_dir, bank_dir, content_dir, admin_password, device_token=None):
    store = Store(ROOT, data_dir, bank_dir, content_dir)
    auth = Auth(store, admin_password)

    class Server(ThreadingHTTPServer):
        daemon_threads = True
        allow_reuse_address = True

    srv = Server((bind, port), Handler)
    srv.store = store
    srv.auth = auth
    srv.env_device_token = device_token or ""
    srv.device_token = store.get_device_token(srv.env_device_token)
    return srv


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=int(os.environ.get("GAOKAO_PORT", "8765")))
    ap.add_argument("--bind", default=os.environ.get("GAOKAO_BIND", "0.0.0.0"))
    ap.add_argument("--data-dir", default=os.environ.get("GAOKAO_DATA_DIR", os.path.join(ROOT, "server", "data")))
    ap.add_argument("--bank-dir", default=os.environ.get("GAOKAO_BANK_DIR", os.path.join(ROOT, "bank")))
    ap.add_argument("--content-dir", default=os.environ.get("GAOKAO_CONTENT_DIR", os.path.join(ROOT, "content")))
    ap.add_argument("--admin-password", default=os.environ.get("GAOKAO_ADMIN_PASSWORD"))
    ap.add_argument("--device-token", default=os.environ.get("GAOKAO_DEVICE_TOKEN"))
    args = ap.parse_args()

    srv = build_server(args.bind, args.port, args.data_dir, args.bank_dir,
                       args.content_dir, args.admin_password, args.device_token)
    print("Gaokao 2027 content server on http://%s:%d" % (local_ip(), args.port), flush=True)
    print("Device URL: http://%s:%d" % (local_ip(), args.port), flush=True)
    print("Admin URL : http://%s:%d/admin" % (local_ip(), args.port), flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
