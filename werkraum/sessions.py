"""SQLite-Sitzungen mit serialisierten Änderungen pro Sitzung."""

import json
import sqlite3
import threading
from contextlib import closing, contextmanager


class SessionStore:
    def __init__(self, database):
        self.database = database
        # Eine feste Zahl von Locks begrenzt den Speicher unabhängig von der Anzahl Sitzungen.
        self._locks = [threading.Lock() for _ in range(127)]

    def initialize(self):
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, data TEXT NOT NULL)")

    @contextmanager
    def edit(self, session_id, namespace=None):
        key = f"{namespace}:{session_id}" if namespace else session_id
        lock = self._locks[hash(key) % len(self._locks)]
        with lock, closing(sqlite3.connect(self.database)) as db, db:
            row = db.execute("SELECT data FROM sessions WHERE id=?", (key,)).fetchone()
            state = json.loads(row[0]) if row else {"messages": [], "cart": [], "orders": []}
            yield state
            db.execute("INSERT OR REPLACE INTO sessions VALUES (?,?)", (key, json.dumps(state)))
