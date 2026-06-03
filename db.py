from __future__ import annotations

import sqlite3
from dataclasses import dataclass


@dataclass(slots=True)
class Application:
    id: int
    user_id: int
    tg_username: str | None
    tg_full_name: str
    brawl_nick: str
    bank_nick: str
    payment_photo_file_id: str
    status: str
    created_at: str


class Database:
    def __init__(self, path: str) -> None:
        self.path = path
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS applications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    tg_username TEXT,
                    tg_full_name TEXT NOT NULL,
                    brawl_nick TEXT NOT NULL,
                    bank_nick TEXT NOT NULL,
                    payment_photo_file_id TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

    def get_active_application(self, user_id: int) -> Application | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT *
                FROM applications
                WHERE user_id = ? AND status = 'pending'
                ORDER BY id DESC
                LIMIT 1
                """,
                (user_id,),
            ).fetchone()
        return self._row_to_application(row) if row else None

    def create_application(
        self,
        user_id: int,
        tg_username: str | None,
        tg_full_name: str,
        brawl_nick: str,
        bank_nick: str,
        payment_photo_file_id: str,
    ) -> int:
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO applications (
                    user_id,
                    tg_username,
                    tg_full_name,
                    brawl_nick,
                    bank_nick,
                    payment_photo_file_id
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    tg_username,
                    tg_full_name,
                    brawl_nick,
                    bank_nick,
                    payment_photo_file_id,
                ),
            )
            return int(cursor.lastrowid)

    def get_application(self, application_id: int) -> Application | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM applications WHERE id = ?",
                (application_id,),
            ).fetchone()
        return self._row_to_application(row) if row else None

    def update_status(self, application_id: int, status: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE applications SET status = ? WHERE id = ?",
                (status, application_id),
            )

    @staticmethod
    def _row_to_application(row: sqlite3.Row) -> Application:
        return Application(
            id=row["id"],
            user_id=row["user_id"],
            tg_username=row["tg_username"],
            tg_full_name=row["tg_full_name"],
            brawl_nick=row["brawl_nick"],
            bank_nick=row["bank_nick"],
            payment_photo_file_id=row["payment_photo_file_id"],
            status=row["status"],
            created_at=row["created_at"],
        )
