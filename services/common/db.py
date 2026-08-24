import sqlite3
import os
import time

DB_PATH = os.environ.get("NEXUS_DB_PATH", os.path.join(os.path.dirname(__file__), "../../db/nexus.db"))
SCHEMA_PATH = os.path.join(os.path.dirname(__file__), "../../db/schema.sql")


def get_conn():
    conn = sqlite3.connect(DB_PATH, timeout=10, isolation_level=None)  # autocommit
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")  # allow concurrent readers/writers across services
    return conn


def init_db(reset: bool = False):
    if reset and os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    conn = get_conn()
    with open(SCHEMA_PATH) as f:
        conn.executescript(f.read())
    conn.close()


def now():
    return time.time()


if __name__ == "__main__":
    init_db(reset=True)
    print(f"Initialized DB at {DB_PATH}")
