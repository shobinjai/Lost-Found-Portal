from datetime import date, datetime
import os
import re
import sqlite3

from flask import g, current_app

try:
    import pymysql
    import pymysql.cursors
except ImportError:
    pymysql = None


SQLITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  user_id     INTEGER PRIMARY KEY AUTOINCREMENT,
  name        TEXT NOT NULL,
  email       TEXT NOT NULL UNIQUE,
  password    TEXT NOT NULL,
  phone       TEXT,
  address     TEXT,
  status      TEXT DEFAULT 'Active',
  created_at  DATETIME DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS admin (
  admin_id    INTEGER PRIMARY KEY AUTOINCREMENT,
  name        TEXT NOT NULL,
  email       TEXT NOT NULL UNIQUE,
  password    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS lost_items (
  lost_id           INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id           INTEGER NOT NULL,
  item_name         TEXT NOT NULL,
  category          TEXT NOT NULL,
  description       TEXT NOT NULL,
  location          TEXT NOT NULL,
  lost_date         DATE NOT NULL,
  image_path        TEXT DEFAULT NULL,
  status            TEXT DEFAULT 'Lost',
  matched_found_id  INTEGER DEFAULT NULL,
  created_at        DATETIME DEFAULT (datetime('now', 'localtime')),
  FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS found_items (
  found_id        INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id         INTEGER NOT NULL,
  item_name       TEXT NOT NULL,
  category        TEXT NOT NULL,
  description     TEXT NOT NULL,
  location        TEXT NOT NULL,
  found_date      DATE NOT NULL,
  image_path      TEXT DEFAULT NULL,
  status          TEXT DEFAULT 'Found',
  matched_lost_id INTEGER DEFAULT NULL,
  created_at      DATETIME DEFAULT (datetime('now', 'localtime')),
  FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS chats (
  chat_id      INTEGER PRIMARY KEY AUTOINCREMENT,
  sender_id    INTEGER NOT NULL,
  receiver_id  INTEGER NOT NULL,
  lost_id      INTEGER NOT NULL,
  found_id     INTEGER NOT NULL,
  message      TEXT NOT NULL,
  sent_at      DATETIME DEFAULT (datetime('now', 'localtime')),
  FOREIGN KEY (sender_id)   REFERENCES users(user_id)      ON DELETE CASCADE,
  FOREIGN KEY (receiver_id) REFERENCES users(user_id)      ON DELETE CASCADE,
  FOREIGN KEY (lost_id)     REFERENCES lost_items(lost_id)  ON DELETE CASCADE,
  FOREIGN KEY (found_id)    REFERENCES found_items(found_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS complaints (
  complaint_id  INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id       INTEGER NOT NULL,
  lost_id       INTEGER DEFAULT NULL,
  found_id      INTEGER DEFAULT NULL,
  description   TEXT NOT NULL,
  status        TEXT DEFAULT 'Pending',
  created_at    DATETIME DEFAULT (datetime('now', 'localtime')),
  FOREIGN KEY (user_id)  REFERENCES users(user_id)       ON DELETE CASCADE,
  FOREIGN KEY (lost_id)  REFERENCES lost_items(lost_id)  ON DELETE CASCADE,
  FOREIGN KEY (found_id) REFERENCES found_items(found_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS reviews (
  review_id    INTEGER PRIMARY KEY AUTOINCREMENT,
  reviewer_id  INTEGER NOT NULL,
  lost_id      INTEGER DEFAULT NULL,
  found_id     INTEGER DEFAULT NULL,
  rating       INTEGER NOT NULL,
  comment      TEXT,
  created_at   DATETIME DEFAULT (datetime('now', 'localtime')),
  FOREIGN KEY (reviewer_id) REFERENCES users(user_id)       ON DELETE CASCADE,
  FOREIGN KEY (lost_id)     REFERENCES lost_items(lost_id)  ON DELETE CASCADE,
  FOREIGN KEY (found_id)    REFERENCES found_items(found_id) ON DELETE CASCADE
);
"""

_DATE_COLS = {"lost_date", "found_date"}
_DT_COLS = {"created_at", "sent_at"}
_PLACEHOLDER_RE = re.compile(r"%s")


def _parse_sqlite_row(row):
    if row is None:
        return None
    out = dict(row)
    for k in _DATE_COLS:
        val = out.get(k)
        if isinstance(val, str) and val:
            try:
                out[k] = datetime.strptime(val[:10], "%Y-%m-%d").date()
            except ValueError:
                pass
    for k in _DT_COLS:
        val = out.get(k)
        if isinstance(val, str) and val:
            for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
                try:
                    out[k] = datetime.strptime(val[:19], fmt)
                    break
                except ValueError:
                    continue
    return out


def _open_sqlite():
    db_path = current_app.config.get(
        "SQLITE_PATH",
        os.path.join(current_app.root_path, "lost_found_portal.db"),
    )
    conn = sqlite3.connect(db_path, detect_types=sqlite3.PARSE_DECLTYPES)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SQLITE_SCHEMA)
    conn.commit()
    return conn


def get_db():
    """Open a MySQL connection, or fall back to local SQLite if MySQL is unavailable."""
    if "db" not in g:
        use_sqlite = current_app.extensions.get("db_backend") == "sqlite"
        if not use_sqlite and pymysql is not None:
            try:
                g.db = pymysql.connect(
                    host=current_app.config["MYSQL_HOST"],
                    user=current_app.config["MYSQL_USER"],
                    password=current_app.config["MYSQL_PASSWORD"],
                    db=current_app.config["MYSQL_DB"],
                    port=current_app.config["MYSQL_PORT"],
                    cursorclass=pymysql.cursors.DictCursor,
                    autocommit=True,
                    connect_timeout=3,
                )
                g.db_backend = "mysql"
                return g.db
            except Exception as exc:
                if not current_app.extensions.get("sqlite_notice_logged"):
                    print(f"[db] MySQL unavailable ({exc}); using local SQLite database.")
                    current_app.extensions["sqlite_notice_logged"] = True
                current_app.extensions["db_backend"] = "sqlite"

        g.db = _open_sqlite()
        g.db_backend = "sqlite"
    return g.db


def is_sqlite():
    get_db()
    return getattr(g, "db_backend", "mysql") == "sqlite"


def close_db(e=None):
    db_conn = g.pop("db", None)
    g.pop("db_backend", None)
    if db_conn is not None:
        db_conn.close()


def query(sql, params=None, fetchone=False):
    """Run a SELECT and return rows as a list of dicts (or a single dict)."""
    conn = get_db()
    if getattr(g, "db_backend", "mysql") == "sqlite":
        sql_sqlite = _PLACEHOLDER_RE.sub("?", sql)
        cur = conn.execute(sql_sqlite, params or ())
        if fetchone:
            return _parse_sqlite_row(cur.fetchone())
        return [_parse_sqlite_row(r) for r in cur.fetchall()]

    with conn.cursor() as cur:
        cur.execute(sql, params or ())
        return cur.fetchone() if fetchone else cur.fetchall()


def execute(sql, params=None):
    """Run an INSERT/UPDATE/DELETE and return the new row id (if any)."""
    conn = get_db()
    if getattr(g, "db_backend", "mysql") == "sqlite":
        sql_sqlite = _PLACEHOLDER_RE.sub("?", sql)
        cur = conn.execute(sql_sqlite, params or ())
        conn.commit()
        return cur.lastrowid

    with conn.cursor() as cur:
        cur.execute(sql, params or ())
        return cur.lastrowid


def init_app(app):
    app.teardown_appcontext(close_db)
