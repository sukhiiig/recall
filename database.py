import os
import sqlite3
from pathlib import Path
from contextlib import closing

# Keep the database beside this file unless a different path is configured.
db_path = Path(os.environ.get("RECALL_DB_PATH", Path(__file__).with_name("recall.db")))


def init_db():
    with closing(sqlite3.connect(db_path)) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                content TEXT NOT NULL,
                source TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS imported_messages (
                fingerprint TEXT PRIMARY KEY,
                memory_id INTEGER NOT NULL
            )
        """)
        conn.commit()


def store_import(records):
    added = 0
    with closing(sqlite3.connect(db_path)) as conn:
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            for content, source, fingerprint in records:
                existing = conn.execute(
                    "SELECT memory_id FROM imported_messages WHERE fingerprint = ?",
                    (fingerprint,)
                ).fetchone()
                if existing:
                    continue
                cursor = conn.execute(
                    "INSERT INTO memories (content, source) VALUES (?, ?)",
                    (content, source)
                )
                conn.execute(
                    "INSERT INTO imported_messages (fingerprint, memory_id) VALUES (?, ?)",
                    (fingerprint, cursor.lastrowid)
                )
                added += 1
    return {"added": added, "skipped": len(records) - added}


def add_memory(content, source):
    content = content.strip()
    source = source.strip()
    if not content or not source:
        raise ValueError("Content and source cannot be empty.")
    with closing(sqlite3.connect(db_path)) as conn:
        cursor = conn.execute(
            "INSERT INTO memories (content, source) VALUES (?, ?)",
            (content, source),
        )
        conn.commit()
        return cursor.lastrowid


def get_memories():
    with closing(sqlite3.connect(db_path)) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM memories ORDER BY id").fetchall()
        return [dict(row) for row in rows]


if __name__ == "__main__":
    init_db()
    print("Recall database working.")
