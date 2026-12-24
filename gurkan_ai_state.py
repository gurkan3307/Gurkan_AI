"""GURKAN AI Persistent State v7.5.2
SQLite-backed shared memory, task checkpoints and app settings.
"""
from __future__ import annotations
import sqlite3
from pathlib import Path
from datetime import datetime
from typing import Optional

DB_PATH = Path(__file__).resolve().parent / "gurkan_ai_data" / "gurkan_ai_state.db"

def _connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS shared_memory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT NOT NULL DEFAULT 'Genel',
            content TEXT NOT NULL,
            source TEXT NOT NULL DEFAULT 'Kullanıcı',
            created_at TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS task_checkpoints (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id TEXT NOT NULL,
            title TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'devam_ediyor',
            checkpoint TEXT NOT NULL,
            next_step TEXT NOT NULL DEFAULT '',
            provider TEXT NOT NULL DEFAULT '',
            model TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS app_settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)
    conn.commit()
    return conn

def add_memory(content: str, category: str = "Genel", source: str = "Kullanıcı") -> int:
    content = str(content).strip()
    if not content:
        raise ValueError("Hafıza kaydı boş olamaz.")
    with _connect() as conn:
        cur = conn.execute(
            "INSERT INTO shared_memory(category,content,source,created_at) VALUES(?,?,?,?)",
            (category.strip() or "Genel", content, source, datetime.now().isoformat(timespec="seconds"))
        )
        return int(cur.lastrowid)

def list_memories(limit: int = 50, category: Optional[str] = None):
    with _connect() as conn:
        if category and category != "Tümü":
            rows = conn.execute(
                "SELECT * FROM shared_memory WHERE category=? ORDER BY id DESC LIMIT ?",
                (category, int(limit))
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM shared_memory ORDER BY id DESC LIMIT ?", (int(limit),)
            ).fetchall()
        return [dict(r) for r in rows]

def save_checkpoint(task_id: str, title: str, checkpoint: str, next_step: str = "",
                    status: str = "devam_ediyor", provider: str = "", model: str = "") -> int:
    if not task_id.strip() or not title.strip() or not checkpoint.strip():
        raise ValueError("Görev kimliği, başlık ve kontrol noktası zorunludur.")
    now = datetime.now().isoformat(timespec="seconds")
    with _connect() as conn:
        cur = conn.execute(
            """INSERT INTO task_checkpoints
            (task_id,title,status,checkpoint,next_step,provider,model,updated_at)
            VALUES(?,?,?,?,?,?,?,?)""",
            (task_id.strip(), title.strip(), status, checkpoint.strip(),
             next_step.strip(), provider.strip(), model.strip(), now)
        )
        return int(cur.lastrowid)

def list_checkpoints(limit: int = 30):
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM task_checkpoints ORDER BY id DESC LIMIT ?", (int(limit),)
        ).fetchall()
        return [dict(r) for r in rows]

def set_setting(key: str, value: str):
    now = datetime.now().isoformat(timespec="seconds")
    with _connect() as conn:
        conn.execute(
            """INSERT INTO app_settings(key,value,updated_at) VALUES(?,?,?)
            ON CONFLICT(key) DO UPDATE SET value=excluded.value,updated_at=excluded.updated_at""",
            (key, str(value), now)
        )

def get_setting(key: str, default: str = "") -> str:
    with _connect() as conn:
        row = conn.execute("SELECT value FROM app_settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default

def get_state_summary():
    with _connect() as conn:
        memories = conn.execute("SELECT COUNT(*) FROM shared_memory").fetchone()[0]
        tasks = conn.execute("SELECT COUNT(DISTINCT task_id) FROM task_checkpoints").fetchone()[0]
        checkpoints = conn.execute("SELECT COUNT(*) FROM task_checkpoints").fetchone()[0]
    return {"memory_count": memories, "task_count": tasks, "checkpoint_count": checkpoints, "db_path": str(DB_PATH)}
