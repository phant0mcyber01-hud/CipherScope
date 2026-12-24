"""SQLite storage for CipherScope experiments and saved recipes."""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def default_db_path() -> Path:
    env = os.environ.get("CIPHERSCOPE_DB_PATH")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[3] / "data" / "cipherscope.db"


class StorageDB:
    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or default_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS experiments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    input_text TEXT NOT NULL DEFAULT '',
                    input_base64 TEXT NOT NULL DEFAULT '',
                    recipe_json TEXT NOT NULL,
                    output_preview TEXT NOT NULL DEFAULT '',
                    notes TEXT NOT NULL DEFAULT '',
                    tags TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS recipes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    recipe_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat(timespec="seconds")

    @staticmethod
    def _row_to_experiment(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "title": row["title"],
            "input_text": row["input_text"],
            "input_base64": row["input_base64"],
            "recipe": json.loads(row["recipe_json"]),
            "output_preview": row["output_preview"],
            "notes": row["notes"],
            "tags": row["tags"],
            "created_at": row["created_at"],
        }

    @staticmethod
    def _row_to_recipe(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "name": row["name"],
            "description": row["description"],
            "recipe": json.loads(row["recipe_json"]),
            "created_at": row["created_at"],
        }

    # --- Experiments ---

    def create_experiment(
        self,
        title: str,
        recipe: list[dict[str, Any]],
        input_text: str = "",
        input_base64: str = "",
        output_preview: str = "",
        notes: str = "",
        tags: str = "",
    ) -> dict[str, Any]:
        now = self._now()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO experiments (title, input_text, input_base64, recipe_json, output_preview, notes, tags, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (title, input_text, input_base64, json.dumps(recipe, ensure_ascii=False), output_preview[:2000], notes, tags, now),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM experiments WHERE id = ?", (cur.lastrowid,)).fetchone()
        return self._row_to_experiment(row)

    def list_experiments(self, search: str = "", limit: int = 100) -> list[dict[str, Any]]:
        q = f"%{search.strip()}%"
        with self._connect() as conn:
            if search.strip():
                rows = conn.execute(
                    """
                    SELECT * FROM experiments
                    WHERE title LIKE ? OR notes LIKE ? OR tags LIKE ? OR input_text LIKE ? OR output_preview LIKE ?
                    ORDER BY id DESC LIMIT ?
                    """,
                    (q, q, q, q, q, limit),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM experiments ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [self._row_to_experiment(r) for r in rows]

    def update_experiment(self, exp_id: int, title: str | None = None, notes: str | None = None, tags: str | None = None) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM experiments WHERE id = ?", (exp_id,)).fetchone()
            if not row:
                return None
            conn.execute(
                "UPDATE experiments SET title = ?, notes = ?, tags = ? WHERE id = ?",
                (
                    row["title"] if title is None else title,
                    row["notes"] if notes is None else notes,
                    row["tags"] if tags is None else tags,
                    exp_id,
                ),
            )
            conn.commit()
            updated = conn.execute("SELECT * FROM experiments WHERE id = ?", (exp_id,)).fetchone()
        return self._row_to_experiment(updated)

    def delete_experiment(self, exp_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM experiments WHERE id = ?", (exp_id,))
            conn.commit()
            return cur.rowcount > 0

    # --- Recipes ---

    def create_recipe(self, name: str, recipe: list[dict[str, Any]], description: str = "") -> dict[str, Any]:
        now = self._now()
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO recipes (name, description, recipe_json, created_at) VALUES (?, ?, ?, ?)",
                (name, description, json.dumps(recipe, ensure_ascii=False), now),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM recipes WHERE id = ?", (cur.lastrowid,)).fetchone()
        return self._row_to_recipe(row)

    def list_recipes(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM recipes ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [self._row_to_recipe(r) for r in rows]

    def delete_recipe(self, recipe_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM recipes WHERE id = ?", (recipe_id,))
            conn.commit()
            return cur.rowcount > 0
