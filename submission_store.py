"""SQLite persistence for the local submission and review workflow."""

from __future__ import annotations

import datetime as dt
import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterable, Mapping


ROOT = Path(__file__).resolve().parent
SCHEMA_FILE = ROOT / "db" / "schema.sql"
DB_PATH = ROOT / os.environ.get("SUBMISSIONS_DB", "submissions.db")


def default_db_path() -> Path:
    """Read SUBMISSIONS_DB on every call, so a later environment change is honoured."""
    return ROOT / os.environ.get("SUBMISSIONS_DB", "submissions.db")


def now_utc() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def connect(db_path: Path | str | None = None) -> sqlite3.Connection:
    connection = sqlite3.connect(db_path if db_path is not None else default_db_path(), timeout=15)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 15000")
    return connection


@contextmanager
def database(db_path: Path | str | None = None):
    connection = connect(db_path)
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_database(db_path: Path | str | None = None) -> None:
    schema = SCHEMA_FILE.read_text(encoding="utf-8")
    with database(db_path) as connection:
        connection.executescript(schema)
        connection.execute("PRAGMA optimize")


def sync_catalog(items: Iterable[Mapping[str, object]], db_path: Path | str | None = None) -> None:
    """Mirror the currently published JSON catalog as approved records."""
    synced_at = now_utc()
    rows = [
        (
            int(item["id"]),
            str(item["public_id"]),
            str(item.get("title", "")),
            str(item.get("composer", "")),
            str(item.get("category", "")),
            str(item.get("filename", "")),
            synced_at,
        )
        for item in items
    ]
    with database(db_path) as connection:
        connection.execute("UPDATE catalog_items SET is_current = 0")
        connection.executemany(
            """
            INSERT INTO catalog_items (
                item_id, public_id, title, composer, category, filename,
                status, is_current, synced_at
            ) VALUES (?, ?, ?, ?, ?, ?, 'approved', 1, ?)
            ON CONFLICT(item_id) DO UPDATE SET
                public_id = excluded.public_id,
                title = excluded.title,
                composer = excluded.composer,
                category = excluded.category,
                filename = excluded.filename,
                status = 'approved',
                is_current = 1,
                synced_at = excluded.synced_at
            """,
            rows,
        )
        connection.execute("DELETE FROM catalog_items WHERE is_current = 0")
        connection.execute("PRAGMA optimize")


def create_submission(values: Mapping[str, object], db_path: Path | str | None = None, *, cloud_id: str | None = None) -> int:
    columns = (
        "public_id", "status", "submitter_name", "submitter_email", "title",
        "composer", "work", "language", "category", "sub_category",
        "voice_count", "voice_types", "tonality", "description",
        "lyrics_original", "lyrics_translation", "copyright_confirmed",
        "original_filename", "stored_filename", "sha256", "file_size",
        "submitted_at",
    )
    placeholders = ", ".join("?" for _ in columns)
    with database(db_path) as connection:
        cursor = connection.execute(
            f"INSERT INTO submissions ({', '.join(columns)}) VALUES ({placeholders})",
            tuple(values[column] for column in columns),
        )
        submission_id = int(cursor.lastrowid)
        if cloud_id:
            connection.execute('INSERT INTO cloud_submission_links(submission_id,cloud_id) VALUES(?,?)', (submission_id, cloud_id))
        return submission_id


def get_submission_by_public_id(public_id: str, db_path: Path | str | None = None) -> dict | None:
    with database(db_path) as connection:
        row = connection.execute('SELECT * FROM submissions WHERE public_id=?', (public_id,)).fetchone()
    return dict(row) if row else None


def get_cloud_link(submission_id: int, db_path: Path | str | None = None) -> dict | None:
    with database(db_path) as connection:
        row = connection.execute('SELECT * FROM cloud_submission_links WHERE submission_id=?', (submission_id,)).fetchone()
    return dict(row) if row else None


def cloud_sync_queue(db_path: Path | str | None = None) -> list[dict]:
    with database(db_path) as connection:
        rows = connection.execute('''SELECT l.*,s.status,s.review_note FROM cloud_submission_links l
            JOIN submissions s ON s.id=l.submission_id
            WHERE l.acknowledged=0 OR l.synced_status<>s.status OR l.synced_note<>s.review_note
            ORDER BY l.submission_id''').fetchall()
    return [dict(row) for row in rows]


def update_cloud_link(submission_id: int, *, acknowledged: bool | None = None,
                      status: str | None = None, note: str = '', error: str = '',
                      db_path: Path | str | None = None) -> None:
    with database(db_path) as connection:
        connection.execute('UPDATE cloud_submission_links SET sync_error=? WHERE submission_id=?', (error, submission_id))
        if acknowledged is not None:
            connection.execute('UPDATE cloud_submission_links SET acknowledged=? WHERE submission_id=?', (int(acknowledged), submission_id))
        if status is not None:
            connection.execute('UPDATE cloud_submission_links SET synced_status=?,synced_note=? WHERE submission_id=?', (status, note, submission_id))


def update_pending_submission(submission_id: int, values: Mapping[str, object], db_path: Path | str | None = None) -> None:
    columns = ('title','composer','work','language','category','sub_category','voice_count','voice_types','tonality','description')
    with database(db_path) as connection:
        cursor = connection.execute('UPDATE submissions SET ' + ','.join(f'{key}=?' for key in columns)
                                    + " WHERE id=? AND status='pending'", tuple(values[key] for key in columns) + (submission_id,))
        if cursor.rowcount != 1:
            raise ValueError('只有待审核的投稿可以修改资料')


def get_submission(submission_id: int, db_path: Path | str | None = None) -> dict | None:
    with database(db_path) as connection:
        row = connection.execute(
            "SELECT * FROM submissions WHERE id = ?",
            (submission_id,),
        ).fetchone()
    return dict(row) if row else None


def pending_pre_review_ids(limit: int = 20, db_path: Path | str | None = None) -> list[int]:
    with database(db_path) as connection:
        rows = connection.execute('''
            SELECT s.id FROM submissions s
            LEFT JOIN submission_pre_reviews r ON r.submission_id = s.id AND r.sha256 = s.sha256
            WHERE s.status = 'pending' AND r.submission_id IS NULL
            ORDER BY s.id DESC LIMIT ?
        ''', (limit,)).fetchall()
    return [row['id'] for row in rows]


def get_submission_pre_review(submission_id: int, db_path: Path | str | None = None) -> dict | None:
    with database(db_path) as connection:
        row = connection.execute('''
            SELECT r.result_json FROM submission_pre_reviews r
            JOIN submissions s ON s.id = r.submission_id AND s.sha256 = r.sha256
            WHERE s.id = ? AND s.status = 'pending'
        ''', (submission_id,)).fetchone()
    return json.loads(row['result_json']) if row else None


def save_submission_pre_review(submission_id: int, sha256: str, result: dict,
                               db_path: Path | str | None = None) -> None:
    with database(db_path) as connection:
        connection.execute('''
            INSERT INTO submission_pre_reviews (submission_id, sha256, result_json)
            SELECT id, sha256, ? FROM submissions WHERE id = ? AND sha256 = ? AND status = 'pending'
            ON CONFLICT(submission_id) DO UPDATE SET sha256 = excluded.sha256, result_json = excluded.result_json
        ''', (json.dumps(result, ensure_ascii=False), submission_id, sha256))


def find_active_duplicate(sha256: str, db_path: Path | str | None = None) -> dict | None:
    with database(db_path) as connection:
        row = connection.execute(
            """
            SELECT id, public_id, status, title
            FROM submissions
            WHERE sha256 = ? AND status IN ('pending', 'approved')
            ORDER BY id DESC
            LIMIT 1
            """,
            (sha256,),
        ).fetchone()
    return dict(row) if row else None


def list_submissions(status: str = "pending", db_path: Path | str | None = None) -> list[dict]:
    query = "SELECT * FROM submissions"
    params: tuple[object, ...] = ()
    if status in {"pending", "approved", "rejected"}:
        query += " WHERE status = ?"
        params = (status,)
    query += " ORDER BY submitted_at DESC, id DESC"
    with database(db_path) as connection:
        rows = connection.execute(query, params).fetchall()
    return [dict(row) for row in rows]


def submission_counts(db_path: Path | str | None = None) -> dict[str, int]:
    counts = {"pending": 0, "approved": 0, "rejected": 0}
    with database(db_path) as connection:
        rows = connection.execute(
            "SELECT status, COUNT(*) AS total FROM submissions GROUP BY status"
        ).fetchall()
    for row in rows:
        counts[str(row["status"])] = int(row["total"])
    return counts


def mark_approved(
    submission_id: int,
    item_id: int,
    filename: str,
    review_note: str,
    db_path: Path | str | None = None,
) -> None:
    reviewed_at = now_utc()
    with database(db_path) as connection:
        cursor = connection.execute(
            """
            UPDATE submissions
            SET status = 'approved', reviewed_at = ?, review_note = ?,
                published_item_id = ?, published_filename = ?
            WHERE id = ? AND status = 'pending'
            """,
            (reviewed_at, review_note, item_id, filename, submission_id),
        )
        if cursor.rowcount != 1:
            raise ValueError("投稿状态已变化，请刷新后重试")
        catalog_cursor = connection.execute(
            """
            UPDATE catalog_items
            SET source_submission_id = ?, filename = ?, synced_at = ?
            WHERE item_id = ?
            """,
            (submission_id, filename, reviewed_at, item_id),
        )
        if catalog_cursor.rowcount != 1:
            connection.execute(
                """
                INSERT INTO catalog_items (
                    item_id, public_id, title, composer, category, filename,
                    status, source_submission_id, is_current, synced_at
                )
                SELECT ?, public_id, title, composer, category, ?,
                       'approved', id, 1, ?
                FROM submissions WHERE id = ?
                """,
                (item_id, filename, reviewed_at, submission_id),
            )


def mark_rejected(
    submission_id: int,
    review_note: str,
    db_path: Path | str | None = None,
) -> None:
    with database(db_path) as connection:
        cursor = connection.execute(
            """
            UPDATE submissions
            SET status = 'rejected', reviewed_at = ?, review_note = ?
            WHERE id = ? AND status = 'pending'
            """,
            (now_utc(), review_note, submission_id),
        )
        if cursor.rowcount != 1:
            raise ValueError("投稿状态已变化，请刷新后重试")


def restore_pending(submission_id: int, db_path: Path | str | None = None) -> None:
    with database(db_path) as connection:
        cursor = connection.execute(
            """
            UPDATE submissions
            SET status = 'pending', reviewed_at = NULL, review_note = ''
            WHERE id = ? AND status = 'rejected'
            """,
            (submission_id,),
        )
        if cursor.rowcount != 1:
            raise ValueError("只有已驳回的投稿可以恢复为待审核")
