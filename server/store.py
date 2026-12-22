#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Data layer for the Gaokao 2027 content + progress server.

All runtime state lives under DATA_DIR so the repository can stay read-only in
production (Docker / PaaS). Existing LAN deployments keep working: an old
server/progress.jsonl is migrated automatically on first start.
"""
import csv
import io
import json
import os
import re
import threading
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone

QUOTA = [
    ("english.json", 2),
    ("chinese.json", 1),
    ("geography.json", 1),
    ("math.json", 2),
    ("physics.json", 1),
    ("chemistry.json", 1),
]
FIELDS = ("id", "subject", "kind", "front", "phonetic", "meaning", "extra", "tip")
SUBJECTS = {
    "english.json": "英语", "chinese.json": "语文", "geography.json": "地理",
    "math.json": "数学", "physics.json": "物理", "chemistry.json": "化学",
}
TARGET = date(2027, 6, 7)
START = date(2026, 12, 22)
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ID_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,64}$")


def cstr(s):
    return json.dumps(s or "", ensure_ascii=False)


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def safe_date(s):
    if not isinstance(s, str) or not DATE_RE.match(s):
        return None
    try:
        return date.fromisoformat(s)
    except ValueError:
        return None


class Store:
    def __init__(self, root, data_dir, bank_dir=None, content_dir=None):
        self.root = root
        self.data_dir = os.path.abspath(data_dir)
        self.bank_dir = os.path.abspath(bank_dir or os.path.join(root, "bank"))
        self.content_dir = os.path.abspath(content_dir or os.path.join(root, "content"))
        self.firmware_main = os.path.join(root, "firmware", "main")
        os.makedirs(self.data_dir, exist_ok=True)
        os.makedirs(self.bank_dir, exist_ok=True)
        os.makedirs(self.content_dir, exist_ok=True)
        self.progress_file = os.path.join(self.data_dir, "progress.jsonl")
        self.admin_file = os.path.join(self.data_dir, "admin.json")
        self.audit_file = os.path.join(self.data_dir, "audit.jsonl")
        self.lock = threading.RLock()
        self._migrate_legacy_progress()

    def _migrate_legacy_progress(self):
        legacy = os.path.join(self.root, "server", "progress.jsonl")
        if os.path.abspath(legacy) == self.progress_file or not os.path.isfile(legacy):
            return
        with self.lock:
            if os.path.exists(self.progress_file):
                return
            with open(legacy, "rb") as src, open(self.progress_file, "wb") as dst:
                dst.write(src.read())
            print("[store] migrated legacy progress -> %s" % self.progress_file, flush=True)

    # ---------------- admin config ----------------

    def load_admin(self):
        with self.lock:
            if os.path.isfile(self.admin_file):
                with open(self.admin_file, encoding="utf-8") as f:
                    return json.load(f)
        return {}

    def save_admin(self, data):
        with self.lock:
            tmp = self.admin_file + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self.admin_file)

    # ---------------- device token ----------------

    def get_device_token(self, env_override=None):
        """Return the effective device token, or '' when validation is disabled."""
        if env_override is not None and env_override:
            return env_override
        cfg = self.load_admin()
        return str(cfg.get("device_token") or "")

    def set_device_token(self, value, env_override=None):
        if env_override:
            raise ValueError("device token is fixed by GAOKAO_DEVICE_TOKEN env var")
        token = str(value or "").strip()
        if not token:
            token = ""
        elif len(token) < 6 or len(token) > 128 or not all(32 <= ord(c) < 127 for c in token):
            raise ValueError("token must be 6..128 printable ASCII characters")
        cfg = self.load_admin()
        cfg["device_token"] = token
        self.save_admin(cfg)
        return token

    # ---------------- audit ----------------

    def audit(self, action, detail=""):
        row = {"ts": utc_now(), "action": action, "detail": detail}
        with self.lock:
            with open(self.audit_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        return row

    def read_audit(self, limit=100):
        with self.lock:
            if not os.path.isfile(self.audit_file):
                return []
            with open(self.audit_file, encoding="utf-8") as f:
                lines = f.readlines()
        out = []
        for line in reversed(lines[-limit:]):
            try:
                out.append(json.loads(line))
            except Exception:
                pass
        return out

    # ---------------- progress ----------------

    def read_progress(self):
        with self.lock:
            if not os.path.isfile(self.progress_file):
                return []
            with open(self.progress_file, encoding="utf-8") as f:
                lines = f.readlines()
        rows = []
        for line in lines:
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
        return rows

    def append_progress(self, row):
        with self.lock:
            with open(self.progress_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

    def clear_progress(self):
        with self.lock:
            open(self.progress_file, "w", encoding="utf-8").close()

    def export_progress_csv(self, day=None, device=None):
        rows = self.read_progress()
        if day:
            rows = [r for r in rows if r.get("date") == day]
        if device:
            rows = [r for r in rows if device in (str(r.get("device") or ""), str(r.get("client") or ""))]
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["date", "id", "device", "client", "received_at"])
        for r in rows:
            w.writerow([r.get("date", ""), r.get("id", ""), r.get("device", ""),
                        r.get("client", ""), r.get("received_at", "")])
        return buf.getvalue().encode("utf-8-sig")

    # ---------------- bank ----------------

    def bank_path(self, fname):
        if fname not in SUBJECTS:
            return None
        return os.path.join(self.bank_dir, fname)

    def load_bank(self):
        bank = {}
        for fname, _ in QUOTA:
            p = self.bank_path(fname)
            if not os.path.isfile(p):
                bank[fname] = []
                continue
            with open(p, encoding="utf-8") as f:
                rows = json.load(f)
            for r in rows:
                for k in FIELDS:
                    r.setdefault(k, "")
            bank[fname] = rows
        return bank

    def save_bank(self, bank, only=None):
        for fname, _ in QUOTA:
            if only and fname != only:
                continue
            p = self.bank_path(fname)
            tmp = p + ".tmp"
            rows = bank[fname]
            with open(tmp, "w", encoding="utf-8") as f:
                f.write("[\n")
                for i, r in enumerate(rows):
                    f.write("  " + json.dumps(r, ensure_ascii=False, separators=(",", ":")))
                    if i + 1 < len(rows):
                        f.write(",")
                    f.write("\n")
                f.write("]\n")
            os.replace(tmp, p)

    def all_cards(self):
        out = []
        for fname, _ in QUOTA:
            for r in self.load_bank().get(fname, []):
                item = dict(r)
                item["bank_file"] = fname
                item["subject"] = item.get("subject") or SUBJECTS[fname]
                out.append(item)
        return out

    def find_card(self, cid):
        bank = self.load_bank()
        for fname, rows in bank.items():
            for i, r in enumerate(rows):
                if r.get("id") == cid:
                    return bank, fname, i, r
        return None

    def upsert_card(self, card, existing_id=None):
        cid = str(card.get("id") or "").strip()
        if not ID_RE.match(cid):
            raise ValueError("卡片 id 只能包含字母/数字/下划线/连字符/点/冒号，最长 64 字符")
        bank = self.load_bank()
        target = None
        if existing_id and existing_id != cid:
            for fname, rows in bank.items():
                for i, r in enumerate(rows):
                    if r.get("id") == existing_id:
                        target = (fname, i)
                        break
        else:
            for fname, rows in bank.items():
                for i, r in enumerate(rows):
                    if r.get("id") == cid:
                        target = (fname, i)
                        break
        # Prevent duplicate id in another slot
        for fname, rows in bank.items():
            for i, r in enumerate(rows):
                if r.get("id") == cid and (target is None or (fname, i) != target):
                    raise ValueError("id 已存在: %s" % cid)
        clean = {k: str(card.get(k) or "") for k in FIELDS}
        clean["id"] = cid
        if target:
            fname, i = target
            bank[fname][i] = clean
        else:
            fname = next((f for f, s in SUBJECTS.items() if s == clean["subject"]), None) or "english.json"
            clean["subject"] = clean["subject"] or SUBJECTS[fname]
            bank[fname].append(clean)
        self.save_bank(bank, only=fname)
        return clean

    def delete_card(self, cid):
        bank = self.load_bank()
        for fname, rows in bank.items():
            for i, r in enumerate(rows):
                if r.get("id") == cid:
                    removed = rows.pop(i)
                    self.save_bank(bank, only=fname)
                    return removed
        return None

    def import_cards(self, cards, replace=False):
        if not isinstance(cards, list):
            raise ValueError("导入内容必须是卡片数组")
        bank = {} if replace else self.load_bank()
        for fname, _ in QUOTA:
            bank.setdefault(fname, [])
        for card in cards:
            if not isinstance(card, dict) or not card.get("id"):
                continue
            cid = str(card["id"]).strip()
            if not ID_RE.match(cid):
                continue
            clean = {k: str(card.get(k) or "") for k in FIELDS}
            clean["id"] = cid
            fname = next((f for f, s in SUBJECTS.items() if s == clean["subject"]), None)
            if fname is None:
                fname = next((f for f, rows in bank.items() if any(r.get("id") == cid for r in rows)), "english.json")
            clean["subject"] = clean["subject"] or SUBJECTS[fname]
            found = False
            for rows in bank.values():
                for i, r in enumerate(rows):
                    if r.get("id") == cid:
                        rows[i] = clean
                        found = True
                        break
                if found:
                    break
            if not found:
                bank[fname].append(clean)
        self.save_bank(bank)
        return sum(len(v) for v in bank.values())

    # ---------------- daily content ----------------

    def generate_daily(self, write_builtin=True):
        bank = self.load_bank()
        for fname, _ in QUOTA:
            if not bank[fname]:
                raise ValueError("题库 %s 为空，无法生成每日内容" % fname)
        # Overwrite in place; only remove stale dates outside the target window.
        # This avoids mass deletion and keeps the content directory intact if
        # generation fails midway.
        days = (TARGET - START).days + 1
        expected = {(START + timedelta(days=d)).isoformat() for d in range(days)}
        for fn in os.listdir(self.content_dir):
            if fn.endswith(".json") and fn != "index.json":
                ds = fn[:-5]
                if safe_date(ds) and ds not in expected:
                    os.remove(os.path.join(self.content_dir, fn))
        index = {
            "version": 1, "target": TARGET.isoformat(), "start": START.isoformat(),
            "days": days, "cards_per_day": sum(q for _, q in QUOTA), "files": [],
        }
        for d in range(days):
            cur = START + timedelta(days=d)
            cards = []
            for fname, quota in QUOTA:
                pool = bank[fname]
                for k in range(quota):
                    cards.append(dict(pool[(d * quota + k) % len(pool)]))
            out = {
                "date": cur.isoformat(), "version": 1, "day_index": d,
                "countdown_target": TARGET.isoformat(),
                "title": "今日精读 · 第 %d 天" % (d + 1), "cards": cards,
            }
            fn = cur.isoformat() + ".json"
            tmp = os.path.join(self.content_dir, fn + ".tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
            os.replace(tmp, os.path.join(self.content_dir, fn))
            index["files"].append(fn)
        with open(os.path.join(self.content_dir, "index.json"), "w", encoding="utf-8") as f:
            json.dump(index, f, ensure_ascii=False, indent=2)
        if write_builtin and os.path.isdir(self.firmware_main):
            lines = [
                "/* Auto-generated by content/generate.py -- do not edit by hand. */",
                "#pragma once", "#include <stddef.h>", "",
                "typedef struct {",
            ] + ["    const char *%s;" % k for k in FIELDS] + ["} study_card_t;", ""]
            for fname, _ in QUOTA:
                key = fname.replace(".json", "").upper()
                lines.append("static const study_card_t g_bank_%s[] = {" % key)
                for r in bank[fname]:
                    lines.append("    {%s}," % ", ".join(cstr(r[k]) for k in FIELDS))
                lines.append("};")
                lines.append("#define G_BANK_%s_N (%d)" % (key, len(bank[fname])))
                lines.append("")
            with open(os.path.join(self.firmware_main, "content_builtin.h"), "w", encoding="utf-8") as f:
                f.write("\n".join(lines))
        return {"days": days, "files": len(index["files"]),
                "cards": sum(len(v) for v in bank.values())}

    def daily_file(self, day=None):
        d = safe_date(day) if day else datetime.now().date()
        if d is None:
            return None
        if d < START or d > TARGET:
            return None
        p = os.path.join(self.content_dir, d.isoformat() + ".json")
        if not os.path.isfile(p):
            return None
        with open(p, encoding="utf-8") as f:
            return json.load(f)

    def index(self):
        p = os.path.join(self.content_dir, "index.json")
        if not os.path.isfile(p):
            return {}
        with open(p, encoding="utf-8") as f:
            return json.load(f)

    # ---------------- analytics ----------------

    def overview(self):
        progress = self.read_progress()
        cards = self.all_cards()
        card_ids = {c["id"] for c in cards}
        mastered_ids = {r.get("id") for r in progress if r.get("id")}
        today = datetime.now().date().isoformat()
        by_day = Counter(r.get("date") for r in progress if r.get("date"))
        by_subject_total = Counter(c["subject"] for c in cards)
        by_subject_mastered = Counter()
        for c in cards:
            if c["id"] in mastered_ids:
                by_subject_mastered[c["subject"]] += 1
        devices = {str(r.get("device") or r.get("client") or "unknown") for r in progress}
        trend = []
        base = datetime.now().date()
        for i in range(13, -1, -1):
            day = (base - timedelta(days=i)).isoformat()
            trend.append({"date": day, "count": by_day.get(day, 0)})
        today_payload = self.daily_file(today)
        today_count = len(today_payload["cards"]) if today_payload else 0
        today_mastered = sum(1 for c in (today_payload or {}).get("cards", [])
                             if c.get("id") in mastered_ids)
        return {
            "generated_at": utc_now(),
            "target": TARGET.isoformat(),
            "countdown_days": max(0, (TARGET - datetime.now().date()).days),
            "total_cards": len(cards),
            "total_files": len(self.index().get("files", [])),
            "mastered_events": len(progress),
            "mastered_unique_cards": len(mastered_ids & card_ids),
            "mastered_unknown_cards": len(mastered_ids - card_ids),
            "today_date": today,
            "today_cards": today_count,
            "today_mastered": today_mastered,
            "active_devices": len(devices),
            "trend_14d": trend,
            "subjects": [
                {"subject": s, "total": by_subject_total[s], "mastered": by_subject_mastered[s]}
                for s in ["英语", "语文", "地理", "数学", "物理", "化学"]
            ],
            "paths": {
                "data_dir": self.data_dir,
                "bank_dir": self.bank_dir,
                "content_dir": self.content_dir,
            },
        }

    def device_stats(self):
        agg = defaultdict(lambda: {"count": 0, "days": set(), "last_seen": "", "last_ip": ""})
        for r in self.read_progress():
            dev = str(r.get("device") or r.get("client") or "unknown")
            a = agg[dev]
            a["count"] += 1
            if r.get("date"):
                a["days"].add(r["date"])
            ts = str(r.get("received_at") or "")
            if ts > a["last_seen"]:
                a["last_seen"] = ts
            if r.get("client"):
                a["last_ip"] = str(r["client"])
        return [
            {"device": k, "mastered_events": v["count"], "active_days": len(v["days"]),
             "last_seen": v["last_seen"], "last_ip": v["last_ip"]}
            for k, v in sorted(agg.items(), key=lambda kv: kv[1]["last_seen"], reverse=True)
        ]
