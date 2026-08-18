import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Dict, List

DB_PATH = Path(__file__).parent / "airline.db"

SESSION_TTL_SECONDS = 30 * 60
SWEEP_INTERVAL_SECONDS = 5 * 60


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db() -> None:
    with connect() as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS prices (city TEXT PRIMARY KEY, price REAL NOT NULL)"
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id  TEXT NOT NULL,
                payload     TEXT NOT NULL,
                created_at  REAL NOT NULL
            )
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, id)"
        )
        conn.commit()


# ---------------------------------------------------------------- prices ---


def get_price(city: str):
    with connect() as conn:
        row = conn.execute(
            "SELECT price FROM prices WHERE city = ?", (city.strip().lower(),)
        ).fetchone()
    return row[0] if row else None


def set_price(city: str, price: float) -> None:
    with connect() as conn:
        conn.execute(
            """
            INSERT INTO prices (city, price) VALUES (?, ?)
            ON CONFLICT(city) DO UPDATE SET price = excluded.price
            """,
            (city.strip().lower(), float(price)),
        )
        conn.commit()


def all_prices() -> List[tuple]:
    with connect() as conn:
        return conn.execute("SELECT city, price FROM prices ORDER BY city").fetchall()


# ------------------------------------------------------ chat history ---


def add_messages(session_id: str, messages: List[Dict[str, Any]]) -> None:
    """Store one or more raw API message dicts, in order."""
    if not messages:
        return
    now = time.time()
    rows = [(session_id, json.dumps(m), now) for m in messages]
    with connect() as conn:
        conn.executemany(
            "INSERT INTO messages (session_id, payload, created_at) VALUES (?, ?, ?)",
            rows,
        )
        conn.commit()


def add_message(session_id: str, message: Dict[str, Any]) -> None:
    add_messages(session_id, [message])


def load_history(session_id: str) -> List[Dict[str, Any]]:
    """Return the full history for this session, ready to send to the API."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT payload FROM messages WHERE session_id = ? ORDER BY id",
            (session_id,),
        ).fetchall()
    return [json.loads(r[0]) for r in rows]


def delete_session(session_id: str) -> int:
    with connect() as conn:
        cur = conn.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
        conn.commit()
        return cur.rowcount


def delete_all_sessions() -> int:
    with connect() as conn:
        cur = conn.execute("DELETE FROM messages")
        conn.commit()
        return cur.rowcount


def delete_stale_sessions(ttl_seconds: int = SESSION_TTL_SECONDS) -> int:
    cutoff = time.time() - ttl_seconds
    with connect() as conn:
        cur = conn.execute(
            """
            DELETE FROM messages
            WHERE session_id IN (
                SELECT session_id FROM messages
                GROUP BY session_id
                HAVING MAX(created_at) < ?
            )
            """,
            (cutoff,),
        )
        conn.commit()
        return cur.rowcount


def start_session_sweeper() -> None:
    """Background cleanup for sessions whose browser never said goodbye."""

    def loop():
        while True:
            time.sleep(SWEEP_INTERVAL_SECONDS)
            try:
                removed = delete_stale_sessions()
                if removed:
                    print(f"[sweeper] removed {removed} stale message rows", flush=True)
            except Exception as exc:  # never kill the thread
                print(f"[sweeper] error: {exc}", flush=True)

    threading.Thread(target=loop, daemon=True).start()
