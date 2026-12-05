"""Local knowledge base and experiment receipts."""
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3

from .evidence import records


@contextmanager
def connection():
    path = Path(os.environ.get("REAX_DB", ".reax/lab.sqlite3")).expanduser()
    path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    fd = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
    os.close(fd)
    db = sqlite3.connect(path)
    try:
        db.execute("CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, created TEXT NOT NULL, payload TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS notes (evidence TEXT PRIMARY KEY, body TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS approved (id TEXT PRIMARY KEY, inventory TEXT NOT NULL, source TEXT)")
        with db:
            yield db
    finally:
        db.close()


def save_run(receipt):
    with connection() as db:
        db.execute("INSERT OR IGNORE INTO runs VALUES (?, ?, ?)",
                   (receipt["id"], datetime.now(timezone.utc).isoformat(), json.dumps(receipt)))
        created, payload = db.execute("SELECT created, payload FROM runs WHERE id = ?", (receipt["id"],)).fetchone()
    return {**json.loads(payload), "created": created}


def runs():
    with connection() as db:
        return [{**json.loads(body), "created": created}
                for created, body in db.execute("SELECT created, payload FROM runs ORDER BY created DESC, id")]


def save_note(ident, body):
    if not isinstance(body, str) or len(body) > 2000 or not any(row["id"] == ident for row in records()):
        raise ValueError("Expected a known evidence ID and a note of at most 2,000 characters")
    with connection() as db:
        if body.strip():
            db.execute("INSERT OR REPLACE INTO notes VALUES (?, ?)", (ident, body))
        else:
            db.execute("DELETE FROM notes WHERE evidence = ?", (ident,))
    return {"id": ident, "note": body}


def knowledge():
    with connection() as db:
        notes = dict(db.execute("SELECT evidence, body FROM notes"))
    return [{**record, "note": notes.get(record["id"], "")} for record in records()]
