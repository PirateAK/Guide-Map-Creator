import json
import os
import sqlite3
import sys
import threading


def default_db_path():
    """Portable mode: packaged .exe keeps its database next to the executable (thumb-drive friendly);
    falls back to the user's home folder if that location isn't writable."""
    if getattr(sys, "frozen", False):
        exe_dir = os.path.dirname(sys.executable)
        try:
            probe = os.path.join(exe_dir, ".write_test")
            with open(probe, "w") as f:
                f.write("x")
            os.remove(probe)
            return os.path.join(exe_dir, "guide_map_creator.db")
        except OSError:
            pass
    return os.path.join(os.path.expanduser("~"), "guide_map_creator.db")


class LocalCursor:
    def __init__(self, docs):
        self.docs = docs

    def sort(self, key, direction=1):
        self.docs.sort(key=lambda d: d.get(key) or "", reverse=direction == -1)
        return self

    def limit(self, n):
        self.docs = self.docs[:n]
        return self

    def __iter__(self):
        return iter(self.docs)


class LocalCollection:
    def __init__(self, conn, lock, name):
        self.conn, self.lock, self.name = conn, lock, name
        with lock:
            conn.execute(f'CREATE TABLE IF NOT EXISTS "{name}" (id TEXT PRIMARY KEY, doc TEXT)')
            conn.commit()

    def _to_doc(self, row):
        d = json.loads(row[1])
        d["_id"] = row[0]
        return d

    def find_one(self, q=None, *args, **kwargs):
        q = q or {}
        with self.lock:
            if "_id" in q:
                r = self.conn.execute(f'SELECT id, doc FROM "{self.name}" WHERE id=?', (q["_id"],)).fetchone()
            else:
                r = self.conn.execute(f'SELECT id, doc FROM "{self.name}" LIMIT 1').fetchone()
        return self._to_doc(r) if r else None

    def replace_one(self, q, doc, upsert=False):
        _id = q.get("_id") or doc.get("_id")
        body = json.dumps({k: v for k, v in doc.items() if k != "_id"})
        with self.lock:
            self.conn.execute(
                f'INSERT INTO "{self.name}" (id, doc) VALUES (?, ?) '
                f'ON CONFLICT(id) DO UPDATE SET doc=excluded.doc', (_id, body))
            self.conn.commit()

    def insert_one(self, doc):
        self.replace_one({"_id": doc["_id"]}, doc, upsert=True)

    def update_one(self, q, update):
        class Res:
            matched_count = 0
        res = Res()
        d = self.find_one(q)
        if d:
            d.update(update.get("$set", {}))
            self.replace_one({"_id": d["_id"]}, d, True)
            res.matched_count = 1
        return res

    def delete_one(self, q):
        with self.lock:
            self.conn.execute(f'DELETE FROM "{self.name}" WHERE id=?', (q.get("_id"),))
            self.conn.commit()

    def find(self, q=None, *args, **kwargs):
        with self.lock:
            rows = self.conn.execute(f'SELECT id, doc FROM "{self.name}"').fetchall()
        return LocalCursor([self._to_doc(r) for r in rows])


class LocalDB:
    def __init__(self, path):
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._lock = threading.Lock()
        self._cols = {}

    def __getitem__(self, name):
        if name not in self._cols:
            self._cols[name] = LocalCollection(self._conn, self._lock, name)
        return self._cols[name]

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        return self[name]


class LocalClient:
    def __init__(self, path):
        self._db = LocalDB(path)

    def __getitem__(self, name):
        return self._db

    def close(self):
        self._db._conn.close()
