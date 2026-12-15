"""Local, single-owner SQLite persistence. No credentials are stored here."""

import json
import re
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path
from uuid import uuid4

from .sky import ZONE, date_range


def stamp() -> str:
    return datetime.now(ZONE).isoformat(timespec="microseconds")


def encode(item) -> str:
    return json.dumps(item, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def search_date(query: str) -> tuple[str, date | None]:
    """Use the same local calendar for typed dates as for creating reports."""
    match = re.fullmatch(r"(\d{4})[-./年](\d{1,2})(?:[-./月](\d{1,2})日?|月)?", query)
    if match:
        year, month, day = match.groups()
        try:
            d = date(int(year), int(month), int(day or 1))
            return (d.isoformat(), d) if day else (d.isoformat()[:7], None)
        except ValueError:
            pass
    return query.replace(".", "-").replace("/", "-"), None


class Store:
    def __init__(self, path: Path):
        self.path = Path(path)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def init(self):
        self.path.parent.mkdir(exist_ok=True, parents=True, mode=0o700)
        self.path.touch(mode=0o600, exist_ok=True)
        with self.connect() as db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS readings (
                    id TEXT PRIMARY KEY, spec TEXT NOT NULL UNIQUE, kind TEXT NOT NULL,
                    title TEXT NOT NULL, subtitle TEXT NOT NULL, headline TEXT NOT NULL,
                    content TEXT NOT NULL, favorite INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL, updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS recent ON readings(updated_at DESC);
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY, reading_id TEXT NOT NULL REFERENCES readings(id) ON DELETE CASCADE,
                    role TEXT NOT NULL CHECK(role IN ('insight','user','assistant')),
                    text TEXT NOT NULL, provider TEXT NOT NULL, model TEXT NOT NULL, created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS thread ON messages(reading_id, id);
                CREATE UNIQUE INDEX IF NOT EXISTS single_insight ON messages(reading_id,provider,model)
                    WHERE role='insight';
                CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT NOT NULL);
            """)

    def preferences(self):
        with self.connect() as db:
            return {
                r["name"]: json.loads(r["value"])
                for r in db.execute("SELECT * FROM settings")
            }

    def update_preferences(self, items):
        with self.connect() as db:
            db.executemany(
                "INSERT OR REPLACE INTO settings VALUES (?, ?)",
                [(k, encode(v)) for k, v in items.items()],
            )

    @staticmethod
    def _row(row):
        item = dict(row)
        item["spec"] = json.loads(item["spec"])
        item["favorite"] = bool(item["favorite"])
        if "content" in item:
            item["content"] = json.loads(item["content"])
        return item

    def create_or_recall(self, spec: dict, make_content):
        fingerprint = encode(spec)
        with self.connect() as db:
            prior = db.execute(
                "SELECT id FROM readings WHERE spec=?", (fingerprint,)
            ).fetchone()
            if prior:
                db.execute(
                    "UPDATE readings SET updated_at=? WHERE id=?",
                    (stamp(), prior["id"]),
                )
            else:
                result = make_content(spec)
                now = stamp()
                db.execute(
                    """INSERT INTO readings(id,spec,kind,title,subtitle,headline,content,created_at,updated_at)
                           VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(spec) DO UPDATE SET updated_at=excluded.updated_at""",
                    (
                        uuid4().hex,
                        fingerprint,
                        spec["kind"],
                        result["title"],
                        result["subtitle"],
                        result["headline"],
                        encode(result),
                        now,
                        now,
                    ),
                )
            row = db.execute(
                "SELECT id FROM readings WHERE spec=?", (fingerprint,)
            ).fetchone()
            return self._read(db, row["id"]) if row else None

    def _read(self, db, key):
        row = db.execute("SELECT * FROM readings WHERE id=?", (key,)).fetchone()
        if row is None:
            return None
        item = self._row(row)
        item["messages"] = [
            dict(m)
            for m in db.execute(
                "SELECT id,role,text,provider,model,created_at FROM messages WHERE reading_id=? ORDER BY id",
                (key,),
            )
        ]
        return item

    def read(self, key):
        with self.connect() as db:
            db.execute("BEGIN")
            return self._read(db, key)

    def history(self, kind, query, favorite, offset, limit):
        where, params = ["1=1"], []
        if kind:
            where.append("r.kind=?")
            params.append(kind)
        if query:
            stamp_query, selected = search_date(query)
            matches = [
                "instr(lower(r.title||r.subtitle||r.headline||r.spec), lower(?))>0",
                "instr(substr(r.updated_at,1,10),?)>0",
                "instr(substr(r.created_at,1,10),?)>0",
                "instr(json_extract(r.spec, '$.date'),?)>0",
                """EXISTS (SELECT 1 FROM messages m WHERE m.reading_id=r.id
                        AND instr(lower(m.text),lower(?))>0)""",
            ]
            params.extend([query, stamp_query, stamp_query, stamp_query, query])
            if selected and 2000 <= selected.year <= 2099:
                # A query for a Wednesday should also find that week's report.
                matches.append("""json_extract(r.spec,'$.date')=CASE json_extract(r.spec,'$.period')
                                  WHEN 'week' THEN ? WHEN 'month' THEN ? END""")
                params.extend(
                    max(date_range(period, selected)[0], date(2000, 1, 1)).isoformat()
                    for period in ("week", "month")
                )
            where.append("(" + " OR ".join(matches) + ")")
        if favorite:
            where.append("r.favorite=1")
        clause = " AND ".join(where)
        with self.connect() as db:
            db.execute("BEGIN")
            total = db.execute(
                "SELECT COUNT(*) FROM readings r WHERE " + clause, params
            ).fetchone()[0]
            records = db.execute(
                """SELECT id,spec,kind,title,subtitle,headline,updated_at,created_at,favorite,
                           (SELECT COUNT(*) FROM messages WHERE reading_id=r.id AND role='user') AS questions,
                           EXISTS(SELECT 1 FROM messages WHERE reading_id=r.id AND role='insight') AS has_insight
                           FROM readings r WHERE """
                + clause
                + " ORDER BY updated_at DESC LIMIT ? OFFSET ?",
                params + [limit, offset],
            )
            return {"items": [self._row(r) for r in records], "total": total}

    def add_turn(self, key, question, answer, provider, model, expected_last_id):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = self._read(db, key)
            if row is None:
                return None
            prev = row["messages"]
            if question is None and any(
                m["role"] == "insight"
                and m["provider"] == provider
                and m["model"] == model
                for m in prev
            ):
                return row
            if (prev[-1]["id"] if prev else 0) != expected_last_id:
                raise Conflict
            now = stamp()
            turns = (
                [("user", question), ("assistant", answer)]
                if question
                else [("insight", answer)]
            )
            db.executemany(
                "INSERT INTO messages(reading_id,role,text,provider,model,created_at) VALUES(?,?,?,?,?,?)",
                [(key, role, txt, provider, model, now) for role, txt in turns],
            )
            db.execute("UPDATE readings SET updated_at=? WHERE id=?", (now, key))
            return self._read(db, key)

    def star(self, key, active):
        with self.connect() as db:
            return (
                db.execute(
                    "UPDATE readings SET favorite=? WHERE id=?", (active, key)
                ).rowcount
                == 1
            )

    def delete(self, key):
        with self.connect() as db:
            return db.execute("DELETE FROM readings WHERE id=?", (key,)).rowcount == 1


class Conflict(Exception):
    """Another tab has added to this conversation."""
