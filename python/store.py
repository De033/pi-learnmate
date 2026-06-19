"""
LearnMate Storage Layer — SQLite via sqlite3.

All persistent data goes through this module. Thread-safe via WAL mode.
"""

import json
import os
import sqlite3
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional

_conn: Optional[sqlite3.Connection] = None


def _data_dir() -> Path:
    d = Path(os.environ.get("LEARNMATE_DATA", Path.home() / ".learnmate"))
    d.mkdir(parents=True, exist_ok=True)
    return d


def _db_path() -> Path:
    return _data_dir() / "knowledge.db"


def _db() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        _conn = sqlite3.connect(str(_db_path()), check_same_thread=False, timeout=10)
        _conn.row_factory = sqlite3.Row
        _conn.execute("PRAGMA journal_mode=WAL")
        _conn.execute("PRAGMA foreign_keys=ON")
        _init_db(_conn)
    return _conn


def _init_db(conn: sqlite3.Connection) -> None:
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS fsrs_state (
            card_id       TEXT PRIMARY KEY,
            card_json     TEXT NOT NULL,
            due           TEXT,
            stability     REAL DEFAULT 0,
            difficulty    REAL DEFAULT 0,
            review_count  INTEGER DEFAULT 0,
            last_review   TEXT
        );

        CREATE TABLE IF NOT EXISTS quiz_sessions (
            id          TEXT PRIMARY KEY,
            concept_id  TEXT NOT NULL DEFAULT '',
            questions_json TEXT NOT NULL DEFAULT '[]',
            total       INTEGER DEFAULT 0,
            correct     INTEGER DEFAULT 0,
            passed      INTEGER DEFAULT 0,
            difficulty  TEXT DEFAULT 'adaptive',
            created_at  TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS activity_log (
            id         TEXT PRIMARY KEY,
            action     TEXT NOT NULL,
            concept_id TEXT,
            details    TEXT DEFAULT '{}',
            timestamp  TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS cards (
            id                TEXT PRIMARY KEY,
            concept_id        TEXT NOT NULL DEFAULT '',
            question          TEXT NOT NULL DEFAULT '',
            answer            TEXT NOT NULL DEFAULT '',
            source_article_id TEXT DEFAULT '',
            source_block      TEXT DEFAULT '',
            created_at        TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS task_queue (
            id          TEXT PRIMARY KEY,
            type        TEXT NOT NULL,
            status      TEXT DEFAULT 'pending',
            concept_id  TEXT DEFAULT '',
            payload     TEXT DEFAULT '{}',
            result      TEXT DEFAULT '',
            created_at  TEXT NOT NULL,
            updated_at  TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS settings (
            key   TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
    """)
    conn.commit()

# Wiki markdown directory (agent writes .md files here)
WIKI_DIR = _data_dir() / "wiki"
WIKI_DIR.mkdir(parents=True, exist_ok=True)

# Materials HTML directory (agent/article-generator writes .html files here)
MATERIALS_DIR = _data_dir() / "materials"
MATERIALS_DIR.mkdir(parents=True, exist_ok=True)


def _now() -> str:
    return datetime.now().isoformat()


# ── Material CRUD ────────────────────────────────────────────

# Materials — folder-based, no DB table. Source of truth: ~/.learnmate/materials/*.html

def save_material(filename: str, html_content: str) -> Path:
    """Write an HTML material file."""
    path = MATERIALS_DIR / filename
    path.write_text(html_content, encoding="utf-8")
    return path

def list_materials() -> list[dict]:
    """List all HTML files in the materials directory."""
    results = []
    for p in sorted(MATERIALS_DIR.glob("*.html"), key=lambda p: p.stat().st_mtime, reverse=True):
        results.append({
            "filename": p.name,
            "title": p.stem.replace("-", " ").replace("_", " ").title(),
            "preview": p.read_text(encoding="utf-8")[:200],
            "size": p.stat().st_size,
            "modified": p.stat().st_mtime,
        })
    return results

def read_material_html(filename: str) -> Optional[str]:
    """Read a material HTML file by filename."""
    path = MATERIALS_DIR / filename
    return path.read_text(encoding="utf-8") if path.exists() else None

def count_materials() -> int:
    return len(list(MATERIALS_DIR.glob("*.html")))


# ── FSRS State ────────────────────────────────────────────────

def get_fsrs_card(card_id: str) -> Optional[dict]:
    row = _db().execute("SELECT * FROM fsrs_state WHERE card_id = ?", (card_id,)).fetchone()
    if not row: return None
    d = dict(row)
    if d.get("card_json") and isinstance(d["card_json"], str):
        d["card_json"] = json.loads(d["card_json"])
    return d

def save_fsrs_card(card_id: str, card_dict: dict) -> None:
    existing = _db().execute("SELECT card_id FROM fsrs_state WHERE card_id = ?", (card_id,)).fetchone()
    now = _now()
    if existing:
        _db().execute(
            """UPDATE fsrs_state SET card_json = ?, due = ?, stability = ?,
               difficulty = ?, review_count = review_count + 1, last_review = ? WHERE card_id = ?""",
            (json.dumps(card_dict), card_dict.get("due", now), card_dict.get("stability", 0),
             card_dict.get("difficulty", 0), now, card_id),
        )
    else:
        _db().execute(
            """INSERT INTO fsrs_state (card_id, card_json, due, stability, difficulty, review_count, last_review)
               VALUES (?, ?, ?, ?, ?, 1, ?)""",
            (card_id, json.dumps(card_dict), card_dict.get("due", now),
             card_dict.get("stability", 0), card_dict.get("difficulty", 0), now),
        )
    _db().commit()

def get_due_reviews(limit: int = 10) -> list[dict]:
    today = date.today().isoformat()
    rows = _db().execute(
        "SELECT * FROM fsrs_state WHERE date(due) <= ? ORDER BY due ASC LIMIT ?",
        (today, limit),
    ).fetchall()
    return [dict(r) for r in rows]


# ── Quiz Sessions ────────────────────────────────────────────

def create_quiz_session(concept_id: str, questions: list, difficulty: str = "adaptive") -> str:
    sid = str(uuid.uuid4())[:8]
    _db().execute(
        """INSERT INTO quiz_sessions (id, concept_id, questions_json, difficulty, created_at)
           VALUES (?, ?, ?, ?, ?)""",
        (sid, concept_id, json.dumps(questions, ensure_ascii=False), difficulty, _now()),
    )
    _db().commit()
    return sid


def get_quiz_session(session_id: str) -> Optional[dict]:
    row = _db().execute(
        "SELECT * FROM quiz_sessions WHERE id = ?", (session_id,)
    ).fetchone()
    if not row:
        return None
    d = dict(row)
    d["questions"] = json.loads(d.pop("questions_json", "[]"))
    return d


def complete_quiz_session(session_id: str, total: int, correct: int, passed: bool) -> None:
    _db().execute(
        "UPDATE quiz_sessions SET total = ?, correct = ?, passed = ? WHERE id = ?",
        (total, correct, int(passed), session_id),
    )
    _db().commit()


def get_quiz_history(concept_id: str) -> list[dict]:
    rows = _db().execute(
        "SELECT created_at as date, correct, total FROM quiz_sessions WHERE concept_id = ? AND total > 0 ORDER BY created_at DESC",
        (concept_id,),
    ).fetchall()
    return [{"date": r["date"][:10], "score": int(100 * r["correct"] / r["total"]) if r["total"] else 0} for r in rows]


# ── Activity Log ──────────────────────────────────────────────

def log_activity(action: str, concept_id: str = "", details: dict = None) -> None:
    _db().execute(
        "INSERT INTO activity_log (id, action, concept_id, details, timestamp) VALUES (?, ?, ?, ?, ?)",
        (str(uuid.uuid4())[:8], action, concept_id, json.dumps(details or {}, ensure_ascii=False), _now()),
    )
    _db().commit()


# ── Aggregation (Dashboard) ──────────────────────────────────

def get_stats() -> dict:
    db = _db()
    total_cards = db.execute("SELECT COUNT(*) FROM cards").fetchone()[0]
    due_reviews = db.execute("SELECT COUNT(*) FROM fsrs_state WHERE date(due) <= ?", (date.today().isoformat(),)).fetchone()[0]
    total_materials = len(list(MATERIALS_DIR.glob("*.html")))
    return {
        "total_cards": total_cards,
        "due_reviews": due_reviews,
        "total_materials": total_materials,
    }


def _compute_streak(db: sqlite3.Connection) -> int:
    rows = db.execute(
        "SELECT DISTINCT date(timestamp) as d FROM activity_log ORDER BY d DESC LIMIT 365"
    ).fetchall()
    if not rows:
        return 0
    streak = 0
    today = date.today()
    for i in range(365):
        check = today - timedelta(days=i)
        matched = any(r["d"] == check.isoformat() for r in rows)
        if matched:
            streak += 1
        elif i > 1:  # allow today to be 0
            break
    return streak


def get_weekly_activity() -> list[dict]:
    week_ago = (date.today() - timedelta(days=7)).isoformat()
    rows = _db().execute(
        "SELECT date(timestamp) as d, COUNT(*) as count FROM activity_log WHERE timestamp >= ? GROUP BY d ORDER BY d",
        (week_ago,),
    ).fetchall()
    return [{"date": r["d"], "count": r["count"]} for r in rows]


# ── Cards ────────────────────────────────────────────────────

def create_card(concept_id: str, question: str, answer: str,
                source_article_id: str = "", source_block: str = "") -> str:
    cid = str(uuid.uuid4())[:8]
    _db().execute(
        "INSERT INTO cards (id, concept_id, question, answer, source_article_id, source_block, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (cid, concept_id, question, answer, source_article_id, source_block, _now()),
    )
    _db().commit()
    return cid

def get_card(card_id: str) -> Optional[dict]:
    row = _db().execute("SELECT * FROM cards WHERE id = ?", (card_id,)).fetchone()
    return dict(row) if row else None

def list_cards(concept_id: str = "", limit: int = 50) -> list[dict]:
    if concept_id:
        rows = _db().execute("SELECT * FROM cards WHERE concept_id = ? ORDER BY created_at DESC LIMIT ?", (concept_id, limit)).fetchall()
    else:
        rows = _db().execute("SELECT * FROM cards ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]

def count_cards() -> int:
    return _db().execute("SELECT COUNT(*) FROM cards").fetchone()[0]

# ── Task Queue ────────────────────────────────────────────────

def create_task(task_type: str, concept_id: str = "", payload: dict = None) -> str:
    tid = str(uuid.uuid4())[:8]
    now = _now()
    _db().execute(
        "INSERT INTO task_queue (id, type, status, concept_id, payload, created_at, updated_at) VALUES (?, ?, 'pending', ?, ?, ?, ?)",
        (tid, task_type, concept_id, json.dumps(payload or {}, ensure_ascii=False), now, now),
    )
    _db().commit()
    return tid

def get_pending_tasks(limit: int = 5) -> list[dict]:
    rows = _db().execute(
        "SELECT * FROM task_queue WHERE status = 'pending' ORDER BY created_at ASC LIMIT ?", (limit,)
    ).fetchall()
    return [dict(r) for r in rows]

def update_task(task_id: str, status: str, result: str = "") -> None:
    _db().execute(
        "UPDATE task_queue SET status = ?, result = ?, updated_at = ? WHERE id = ?",
        (status, result, _now(), task_id),
    )
    _db().commit()

def get_task(task_id: str) -> Optional[dict]:
    row = _db().execute("SELECT * FROM task_queue WHERE id = ?", (task_id,)).fetchone()
    return dict(row) if row else None

# ── Settings ──────────────────────────────────────────────────

def get_setting(key: str, default: str = "") -> str:
    row = _db().execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(key: str, value: str) -> None:
    _db().execute(
        "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value)
    )
    _db().commit()
