"""SQLite database operations for Attendance System.

Tables: students, rfid_map, fingerprints, attendance, admin_users, audit_logs
All queries use parameterized statements. Provides CRUD and query helpers.
"""

from __future__ import annotations

import os
import sqlite3
from typing import Any, Dict, List, Optional, Tuple

from .utils import iso_now, Logger, safe_backup_db


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS students (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    roll_no TEXT NOT NULL UNIQUE,
    branch TEXT,
    active BOOLEAN DEFAULT 1,
    created_at TEXT,
    updated_at TEXT
);

CREATE TABLE IF NOT EXISTS rfid_map (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER REFERENCES students(id),
    rfid_uid TEXT UNIQUE NOT NULL,
    assigned_at TEXT
);

CREATE TABLE IF NOT EXISTS fingerprints (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER REFERENCES students(id),
    fp_template_id TEXT,
    finger_name TEXT,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS attendance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER,
    name TEXT,
    roll_no TEXT,
    branch TEXT,
    course TEXT,
    present_at TEXT,
    method TEXT,
    session_id TEXT
);

CREATE TABLE IF NOT EXISTS admin_users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    actor TEXT,
    action TEXT,
    details TEXT,
    created_at TEXT
);
"""


class Database:
    """Database access layer. Manages connections and operations."""

    def __init__(self, db_path: str, logger: Optional[Logger] = None) -> None:
        self.db_path = db_path
        self.logger = logger
        self.conn = self._connect()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        try:
            conn = sqlite3.connect(self.db_path, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            return conn
        except sqlite3.Error as e:
            if self.logger:
                self.logger.error(f"DB connection error: {e}")
            # try backup then rethrow
            safe_backup_db(self.db_path, self.logger)
            raise

    def _init_schema(self) -> None:
        cur = self.conn.cursor()
        cur.executescript(SCHEMA_SQL)
        self.conn.commit()

    def close(self) -> None:
        try:
            self.conn.close()
        except Exception:
            pass

    # Admin
    def get_admin(self, username: str) -> Optional[sqlite3.Row]:
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM admin_users WHERE username = ?", (username,))
        return cur.fetchone()

    def upsert_admin(self, username: str, password_hash: str) -> None:
        cur = self.conn.cursor()
        now = iso_now()
        cur.execute(
            "INSERT INTO admin_users (username, password_hash, created_at) VALUES (?, ?, ?)"
            " ON CONFLICT(username) DO UPDATE SET password_hash = excluded.password_hash",
            (username, password_hash, now),
        )
        self.conn.commit()

    def log_audit(self, actor: str, action: str, details: str) -> None:
        cur = self.conn.cursor()
        cur.execute(
            "INSERT INTO audit_logs (actor, action, details, created_at) VALUES (?, ?, ?, ?)",
            (actor, action, details, iso_now()),
        )
        self.conn.commit()

    # Students
    def add_student(self, name: str, roll_no: str, branch: str) -> int:
        cur = self.conn.cursor()
        now = iso_now()
        cur.execute(
            "INSERT INTO students (name, roll_no, branch, active, created_at, updated_at) VALUES (?, ?, ?, 1, ?, ?)",
            (name, roll_no, branch, now, now),
        )
        self.conn.commit()
        return cur.lastrowid

    def update_student(self, student_id: int, name: Optional[str], roll_no: Optional[str], branch: Optional[str]) -> None:
        cur = self.conn.cursor()
        now = iso_now()
        # Build dynamic update
        fields = []
        params: List[Any] = []
        if name is not None:
            fields.append("name = ?")
            params.append(name)
        if roll_no is not None:
            fields.append("roll_no = ?")
            params.append(roll_no)
        if branch is not None:
            fields.append("branch = ?")
            params.append(branch)
        fields.append("updated_at = ?")
        params.append(now)
        params.append(student_id)
        cur.execute(f"UPDATE students SET {', '.join(fields)} WHERE id = ?", params)
        self.conn.commit()

    def soft_delete_student(self, student_id: int) -> None:
        cur = self.conn.cursor()
        cur.execute("UPDATE students SET active = 0, updated_at = ? WHERE id = ?", (iso_now(), student_id))
        self.conn.commit()

    def get_student_by_uid(self, rfid_uid: str) -> Optional[sqlite3.Row]:
        cur = self.conn.cursor()
        cur.execute(
            "SELECT s.* FROM students s JOIN rfid_map r ON s.id = r.student_id WHERE r.rfid_uid = ? AND s.active = 1",
            (rfid_uid,),
        )
        return cur.fetchone()

    def get_student_by_id(self, student_id: int) -> Optional[sqlite3.Row]:
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM students WHERE id = ?", (student_id,))
        return cur.fetchone()

    def assign_rfid(self, student_id: int, rfid_uid: str) -> None:
        cur = self.conn.cursor()
        cur.execute(
            "INSERT INTO rfid_map (student_id, rfid_uid, assigned_at) VALUES (?, ?, ?)"
            " ON CONFLICT(rfid_uid) DO UPDATE SET student_id = excluded.student_id, assigned_at = excluded.assigned_at",
            (student_id, rfid_uid, iso_now()),
        )
        self.conn.commit()

    def remove_rfid(self, rfid_uid: str) -> None:
        cur = self.conn.cursor()
        cur.execute("DELETE FROM rfid_map WHERE rfid_uid = ?", (rfid_uid,))
        self.conn.commit()

    # Fingerprints
    def add_fingerprint(self, student_id: int, fp_template_id: str, finger_name: str) -> int:
        cur = self.conn.cursor()
        cur.execute(
            "INSERT INTO fingerprints (student_id, fp_template_id, finger_name, created_at) VALUES (?, ?, ?, ?)",
            (student_id, fp_template_id, finger_name, iso_now()),
        )
        self.conn.commit()
        return cur.lastrowid

    def get_fingerprints_for_student(self, student_id: int) -> List[sqlite3.Row]:
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM fingerprints WHERE student_id = ?", (student_id,))
        return cur.fetchall()

    def delete_fingerprints_for_student(self, student_id: int) -> None:
        cur = self.conn.cursor()
        cur.execute("DELETE FROM fingerprints WHERE student_id = ?", (student_id,))
        self.conn.commit()

    # Attendance
    def log_attendance(
        self,
        student_id: int,
        name: str,
        roll_no: str,
        branch: str,
        course: str,
        present_at: str,
        method: str,
        session_id: str,
    ) -> int:
        cur = self.conn.cursor()
        cur.execute(
            "INSERT INTO attendance (student_id, name, roll_no, branch, course, present_at, method, session_id)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (student_id, name, roll_no, branch, course, present_at, method, session_id),
        )
        self.conn.commit()
        return cur.lastrowid

    def get_attendance_for_session(self, session_id: str) -> List[sqlite3.Row]:
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM attendance WHERE session_id = ? ORDER BY present_at ASC", (session_id,))
        return cur.fetchall()

    def get_attendance_filtered(self, date_prefix: Optional[str], course: Optional[str], branch: Optional[str]) -> List[sqlite3.Row]:
        sql = "SELECT * FROM attendance WHERE 1=1"
        params: List[Any] = []
        if date_prefix:
            sql += " AND present_at LIKE ?"
            params.append(f"{date_prefix}%")
        if course:
            sql += " AND course = ?"
            params.append(course)
        if branch:
            sql += " AND branch = ?"
            params.append(branch)
        sql += " ORDER BY present_at ASC"
        cur = self.conn.cursor()
        cur.execute(sql, params)
        return cur.fetchall()
