"""Saves chats, opt-outs and the event timeline in one SQLite file."""
import hashlib, json, sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY, ndr_id TEXT, awb TEXT, state TEXT, api_key TEXT, data TEXT);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY, conversation_id TEXT, awb TEXT, at TEXT, who TEXT, text TEXT);
CREATE TABLE IF NOT EXISTS opt_outs (
    phone_hash TEXT PRIMARY KEY, ndr_id TEXT, awb TEXT, api_key TEXT, synced INTEGER);
"""

def _hash(phone):
    return hashlib.sha256(phone.encode()).hexdigest()

class SqliteStore:
    def __init__(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with closing(sqlite3.connect(path)) as db:
            db.executescript(SCHEMA)

    def _run(self, sql, args=()):
        with closing(sqlite3.connect(self.path)) as db, db:     # "db" commits, closing() closes
            return db.execute(sql, args).fetchall()

    def save(self, conversation_id, api_key, snapshot):
        ndr = snapshot["ndr"]
        with closing(sqlite3.connect(self.path)) as db, db:     # chat and events are saved together
            db.execute("INSERT OR REPLACE INTO conversations VALUES (?,?,?,?,?,?)",
                       (conversation_id, ndr["ndr_id"], ndr["awb"], snapshot["state"], api_key,
                        json.dumps(snapshot, ensure_ascii=False)))
            saved = db.execute("SELECT COUNT(*) FROM events WHERE conversation_id=?",
                               (conversation_id,)).fetchone()[0]
            now = datetime.now(timezone.utc).isoformat(timespec="seconds")
            for who, text in snapshot["timeline"][saved:]:
                db.execute("INSERT INTO events (conversation_id, awb, at, who, text) VALUES (?,?,?,?,?)",
                           (conversation_id, ndr["awb"], now, who, text))

    def load(self, conversation_id):
        """Returns (api_key, snapshot), or None."""
        rows = self._run("SELECT api_key, data FROM conversations WHERE id=?", (conversation_id,))
        return (rows[0][0], json.loads(rows[0][1])) if rows else None

    def active_chat(self, ndr_id):
        rows = self._run("SELECT id FROM conversations WHERE ndr_id=? AND state IN ('open','confirm','human')", (ndr_id,))
        return rows[0][0] if rows else None

    def all_chats(self):
        rows = self._run("SELECT id, api_key, data FROM conversations ORDER BY rowid DESC")
        return [(cid, key, json.loads(data)) for cid, key, data in rows]

    def events(self, conversation_id):
        return self._run("SELECT at, who, text FROM events WHERE conversation_id=? ORDER BY id", (conversation_id,))

    def timeline(self, awb):
        rows = self._run("SELECT at, who, text FROM events WHERE awb=? ORDER BY id", (awb,))
        return [{"at": at, "who": who, "text": text} for at, who, text in rows]

    def opt_out(self, phone, ndr, api_key, synced):
        self._run("INSERT OR REPLACE INTO opt_outs VALUES (?,?,?,?,?)",
                  (_hash(phone), ndr["ndr_id"], ndr["awb"], api_key, int(synced)))

    def is_opted_out(self, phone):
        return bool(self._run("SELECT 1 FROM opt_outs WHERE phone_hash=?", (_hash(phone),)))

    def unsynced_opt_outs(self):
        return self._run("SELECT ndr_id, awb, api_key FROM opt_outs WHERE synced=0")

    def mark_synced(self, ndr_id):
        self._run("UPDATE opt_outs SET synced=1 WHERE ndr_id=?", (ndr_id,))