"""Lưu hồ sơ phong cách bền vững trong SQLite (trên máy). Chỉ lưu đường dẫn ảnh mẫu, dấu vân tay file,
đặc trưng số và thumbnail nhỏ – không lưu ảnh gốc vào database."""
from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

from .config import db_path, ensure_dirs
from .profile import StyleProfile

SCHEMA_VERSION = 1
_lock = threading.RLock()


class StorageError(Exception):
    pass


class ProfileStore:
    def __init__(self, path: str | Path | None = None):
        ensure_dirs()
        self.path = Path(path) if path else db_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as c:
            c.executescript("""
                CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);
                CREATE TABLE IF NOT EXISTS profiles(
                    id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    data TEXT NOT NULL, updated_at TEXT);
                CREATE TABLE IF NOT EXISTS samples(
                    id TEXT PRIMARY KEY, profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
                    position INTEGER, path TEXT, fingerprint TEXT, data TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS idx_samples_profile ON samples(profile_id);
            """)
            c.execute("INSERT OR IGNORE INTO meta VALUES('schema_version', ?)", (str(SCHEMA_VERSION),))

    @contextmanager
    def _conn(self):
        with _lock:
            c = sqlite3.connect(self.path, timeout=30)
            try:
                c.execute("PRAGMA foreign_keys=ON")
                c.execute("PRAGMA journal_mode=WAL")
                yield c
                c.commit()
            except Exception:
                c.rollback()
                raise
            finally:
                c.close()

    # ------------------------------------------------------------ đọc
    def list_profiles(self) -> list[dict]:
        """Tóm tắt nhanh (không tải đặc trưng từng ảnh)."""
        with self._conn() as c:
            rows = c.execute("SELECT p.id, p.name, p.data, (SELECT COUNT(*) FROM samples s WHERE s.profile_id=p.id) "
                             "FROM profiles p ORDER BY p.name COLLATE NOCASE").fetchall()
        out = []
        for pid, name, data, n in rows:
            d = json.loads(data)
            out.append({"id": pid, "name": name, "samples": n, "status": d.get("status"),
                        "updated_at": d.get("updated_at"), "confidence": (d.get("confidence") or {}).get("level")})
        return out

    def load(self, profile_id: str) -> StyleProfile:
        with self._conn() as c:
            row = c.execute("SELECT data FROM profiles WHERE id=?", (profile_id,)).fetchone()
            if row is None:
                raise StorageError(f"Không tìm thấy hồ sơ {profile_id}")
            srows = c.execute("SELECT data FROM samples WHERE profile_id=? ORDER BY position", (profile_id,)).fetchall()
        d = json.loads(row[0])
        d["samples"] = [json.loads(r[0]) for r in srows]
        return StyleProfile.from_dict(d)

    def find_by_name(self, name: str) -> StyleProfile | None:
        with self._conn() as c:
            row = c.execute("SELECT id FROM profiles WHERE name=? COLLATE NOCASE", (name.strip(),)).fetchone()
        return self.load(row[0]) if row else None

    # ------------------------------------------------------------ ghi
    def save(self, p: StyleProfile) -> None:
        d = p.to_dict()
        samples = d.pop("samples")
        with self._conn() as c:
            try:
                c.execute("INSERT INTO profiles(id, name, data, updated_at) VALUES(?,?,?,?) "
                          "ON CONFLICT(id) DO UPDATE SET name=excluded.name, data=excluded.data, "
                          "updated_at=excluded.updated_at", (p.id, p.name, json.dumps(d), p.updated_at))
            except sqlite3.IntegrityError as e:
                raise StorageError(f"Tên hồ sơ '{p.name}' đã tồn tại") from e
            c.execute("DELETE FROM samples WHERE profile_id=?", (p.id,))
            c.executemany("INSERT INTO samples(id, profile_id, position, path, fingerprint, data) VALUES(?,?,?,?,?,?)",
                          [(s["id"], p.id, i, s["path"], s["fingerprint"], json.dumps(s)) for i, s in enumerate(samples)])

    def delete(self, profile_id: str) -> None:
        with self._conn() as c:
            c.execute("DELETE FROM profiles WHERE id=?", (profile_id,))

    def name_exists(self, name: str, exclude_id: str | None = None) -> bool:
        with self._conn() as c:
            row = c.execute("SELECT id FROM profiles WHERE name=? COLLATE NOCASE", (name.strip(),)).fetchone()
        return row is not None and row[0] != exclude_id
