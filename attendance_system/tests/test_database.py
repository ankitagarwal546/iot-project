"""Basic unit tests for database operations using a temporary SQLite DB."""

from __future__ import annotations

import os
import tempfile

from attendance_system.database import Database
from attendance_system.utils import Logger


def test_create_and_student_crud():
    with tempfile.TemporaryDirectory() as tmp:
        db_path = os.path.join(tmp, "test.db")
        logger = Logger(os.path.join(tmp, "logs"))
        db = Database(db_path, logger)

        sid = db.add_student("Alice", "R001", "CSE")
        assert isinstance(sid, int)
        stu = db.get_student_by_id(sid)
        assert stu["name"] == "Alice"

        db.update_student(sid, name="Alice B", roll_no=None, branch=None)
        stu2 = db.get_student_by_id(sid)
        assert stu2["name"] == "Alice B"

        db.assign_rfid(sid, "uid123")
        stu_by_uid = db.get_student_by_uid("uid123")
        assert stu_by_uid["id"] == sid

        db.add_fingerprint(sid, "tmpl1", "left_index")
        fps = db.get_fingerprints_for_student(sid)
        assert len(fps) == 1

        db.soft_delete_student(sid)
        stu3 = db.get_student_by_id(sid)
        assert int(stu3["active"]) == 0
