"""The job list: one SQLite file, jobs.db."""
import json
import re
import sqlite3
from datetime import date

from .config import HOME, UserError
from .net import clean

# New = fetched but not judged yet.
STAGES = ["New", "Saved", "Applied", "Interview", "Offer", "Rejected", "Not pursuing"]
EDITABLE = {"company", "title", "url", "location", "salary", "description", "fit", "reason", "track", "stage",
            "min_years", "skills_have", "skills_missing", "note", "cv", "applied", "notion_id"}
SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs(
  id INTEGER PRIMARY KEY, key TEXT UNIQUE NOT NULL, url TEXT NOT NULL DEFAULT '',
  company TEXT NOT NULL, title TEXT NOT NULL, location TEXT DEFAULT '', source TEXT DEFAULT '', salary TEXT DEFAULT '',
  posted TEXT DEFAULT '', description TEXT DEFAULT '', stage TEXT NOT NULL, fit INTEGER, reason TEXT DEFAULT '',
  track TEXT DEFAULT '', min_years REAL, skills_have TEXT DEFAULT '[]', skills_missing TEXT DEFAULT '[]',
  note TEXT DEFAULT '', cv TEXT DEFAULT '', found TEXT NOT NULL, applied TEXT DEFAULT '',
  notion_id TEXT DEFAULT '', notion_dirty INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS state(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS outbox(id INTEGER PRIMARY KEY, message TEXT NOT NULL);
"""


def connect():
    db = sqlite3.connect(HOME / "jobs.db", timeout=30)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db


def key(j):
    # shortcut: a role the same company posts again later counts as already seen; add a date if that bites.
    return "|".join(re.sub(r"\W+", " ", j[f].lower()).strip() for f in ("company", "title"))


def seen(db, j):
    return db.execute("SELECT id FROM jobs WHERE key=? OR (url<>'' AND url=?)", (key(j), j["url"])).fetchone() is not None


def add(db, j):
    """Store a posting as New and return its number."""
    row = {k: clean(v) if isinstance(v, str) else v for k, v in j.items() if k in EDITABLE | {"source", "posted"}}
    row |= {"key": key(j), "stage": "New", "found": date.today().isoformat()}
    marks = ",".join("?" * len(row))
    with db:
        return db.execute(f"INSERT INTO jobs({','.join(row)}) VALUES({marks})", list(row.values())).lastrowid


def update(db, job_id, **changes):
    if not changes.keys() <= EDITABLE:
        raise UserError("Cannot change: " + ", ".join(changes.keys() - EDITABLE))
    if "stage" in changes:
        stage = {s.lower(): s for s in STAGES}.get(changes["stage"].lower())
        if not stage:
            raise UserError(f"Stage must be one of: {', '.join(STAGES)}")
        changes["stage"] = stage
        if stage == "Applied":
            changes.setdefault("applied", date.today().isoformat())
    get(db, job_id)
    changes = {k: json.dumps(v) if isinstance(v, list) else clean(v) if isinstance(v, str) else v for k, v in changes.items()}
    with db:
        db.execute(f"UPDATE jobs SET {','.join(f'{k}=?' for k in changes)}, notion_dirty=1 WHERE id=?",
                   [*changes.values(), job_id])


def get(db, job_id):
    row = db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    if not row:
        raise UserError(f"There is no job number {job_id}")
    return dict(row)


def rows(db, stage=None):
    where, args = ("WHERE stage=? COLLATE NOCASE", [stage]) if stage else ("", [])
    return [dict(r) for r in db.execute(f"SELECT * FROM jobs {where} ORDER BY fit DESC, id DESC", args)]


def state(db, name, value=None):
    """Read a stored value, or write it when one is given."""
    if value is not None:
        with db:
            db.execute("INSERT OR REPLACE INTO state VALUES(?,?)", (name, str(value)))
        return value
    row = db.execute("SELECT value FROM state WHERE key=?", (name,)).fetchone()
    return row["value"] if row else None
