#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Session authentication for the Gaokao 2027 admin console.

- Password stored as PBKDF2-HMAC-SHA256 (200k iterations), never in plain text.
- Session cookie signed with a persistent HMAC secret; changing the password
  rotates the secret so all existing sessions are revoked.
- Simple per-IP login throttling to make online deployment sane.
"""
import base64
import hashlib
import hmac
import os
import secrets
import threading
import time
from collections import defaultdict

COOKIE_NAME = "gaokao_session"
SESSION_TTL = 7 * 24 * 3600
MAX_FAILURES = 8
WINDOW_SEC = 300
PBKDF2_ITER = 200000


def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), PBKDF2_ITER)
    return "pbkdf2$%s$%s" % (salt, dk.hex())


def verify_password(password, stored):
    try:
        scheme, salt, digest = stored.split("$", 2)
        if scheme != "pbkdf2":
            return False
        calc = hash_password(password, salt).split("$", 2)[2]
        return hmac.compare_digest(calc, digest)
    except Exception:
        return False


class Auth:
    def __init__(self, store, env_password=None):
        self.store = store
        self.lock = threading.Lock()
        self.failures = defaultdict(list)
        cfg = store.load_admin()
        changed = False
        if not cfg.get("secret"):
            cfg["secret"] = secrets.token_hex(32)
            changed = True
        if env_password:
            if not verify_password(env_password, cfg.get("password_hash", "")):
                cfg["password_hash"] = hash_password(env_password)
                changed = True
        elif not cfg.get("password_hash"):
            generated = secrets.token_urlsafe(12)
            cfg["password_hash"] = hash_password(generated)
            changed = True
            print("=" * 60, flush=True)
            print("[auth] 首次启动已生成管理员密码: %s" % generated, flush=True)
            print("[auth] 也可设置环境变量 GAOKAO_ADMIN_PASSWORD 指定密码", flush=True)
            print("=" * 60, flush=True)
        if changed:
            store.save_admin(cfg)
        self.cfg = cfg

    def _reload(self):
        self.cfg = self.store.load_admin()

    def _sign(self, payload):
        return base64.urlsafe_b64encode(
            hmac.new(self.cfg["secret"].encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).digest()
        ).decode("ascii").rstrip("=")

    def make_token(self):
        exp = str(int(time.time()) + SESSION_TTL)
        payload = "v1." + exp
        return payload + "." + self._sign(payload)

    def verify_token(self, token):
        if not token:
            return False
        try:
            payload, sig = token.rsplit(".", 1)
            if not hmac.compare_digest(sig, self._sign(payload)):
                return False
            ver, exp = payload.split(".", 1)
            return ver == "v1" and int(exp) > time.time()
        except Exception:
            return False

    def login(self, password, ip):
        if self.rate_limited(ip):
            return False, "尝试次数过多，请 5 分钟后再试"
        ok = verify_password(str(password or ""), self.cfg.get("password_hash", ""))
        if ok:
            with self.lock:
                self.failures.pop(ip, None)
            return True, self.make_token()
        with self.lock:
            self.failures[ip].append(time.time())
            self.failures[ip] = [t for t in self.failures[ip] if time.time() - t < WINDOW_SEC]
        return False, "密码错误"

    def rate_limited(self, ip):
        with self.lock:
            return len([t for t in self.failures.get(ip, []) if time.time() - t < WINDOW_SEC]) >= MAX_FAILURES

    def change_password(self, new_password):
        if len(str(new_password or "")) < 6:
            raise ValueError("新密码至少 6 位")
        cfg = self.store.load_admin()
        cfg["password_hash"] = hash_password(str(new_password))
        cfg["secret"] = secrets.token_hex(32)   # revoke all active sessions
        self.store.save_admin(cfg)
        self.cfg = cfg

    @staticmethod
    def parse_cookie(header):
        if not header:
            return {}
        out = {}
        for part in header.split(";"):
            k, _, v = part.strip().partition("=")
            if k:
                out[k] = v
        return out
