"""Management operations: admin auth, add/update/remove student, export/review, logs.

All actions log to audit_logs with actor and details.
"""

from __future__ import annotations

from typing import Optional, List

from .utils import Logger, verify_password
from .database import Database
from .rfid_reader import RFIDReader
from .fingerprint_reader import FingerprintReader
from .lcd_display import LCDDisplay


class Management:
    def __init__(self, db: Database, logger: Logger, lcd: LCDDisplay, rfid: RFIDReader, fp: FingerprintReader) -> None:
        self.db = db
        self.logger = logger
        self.lcd = lcd
        self.rfid = rfid
        self.fp = fp

    def authenticate(self, username: str, password: str) -> bool:
        admin = self.db.get_admin(username)
        if not admin:
            self.logger.warn("Admin not found")
            return False
        ok = verify_password(password, str(admin["password_hash"]))
        if ok:
            self.logger.info(f"Admin {username} authenticated")
        else:
            self.logger.warn("Admin authentication failed")
        return ok

    def add_student_flow(self, actor: str) -> None:
        self.lcd.display_line("Add Student", 0)
        name = input("Enter name: ").strip()
        roll = input("Enter roll_no (unique): ").strip()
        branch = input("Enter branch: ").strip()
        sid = self.db.add_student(name, roll, branch)
        self.db.log_audit(actor, "add_student", f"Added {name} ({roll}) id={sid}")
        self.logger.info(f"Student created with id={sid}")

        self.lcd.display_line("Scan RFID", 0)
        uid = self.rfid.read_uid()
        if uid:
            self.db.assign_rfid(sid, uid)
            self.db.log_audit(actor, "assign_rfid", f"student_id={sid} uid={uid}")
            self.logger.info("RFID assigned")
        else:
            self.logger.warn("RFID not assigned")

        for finger_name in ["left_index", "right_index"]:
            self.lcd.display_line(f"Enroll {finger_name}", 0)
            tid = self.fp.enroll(sid, finger_name)
            if tid:
                self.db.add_fingerprint(sid, tid, finger_name)
                self.db.log_audit(actor, "add_fingerprint", f"student_id={sid} finger={finger_name} tid={tid}")
                self.logger.info(f"Fingerprint enrolled: {finger_name}")
            else:
                self.logger.warn(f"Fingerprint {finger_name} not enrolled")

    def update_student_flow(self, actor: str) -> None:
        sid = int(input("Enter student id to update: ").strip())
        name = input("New name (blank to skip): ").strip() or None
        roll = input("New roll_no (blank to skip): ").strip() or None
        branch = input("New branch (blank to skip): ").strip() or None
        self.db.update_student(sid, name, roll, branch)
        self.db.log_audit(actor, "update_student", f"student_id={sid}")
        self.logger.info("Student updated")

        change_rfid = input("Reassign RFID? (y/N): ").strip().lower() == "y"
        if change_rfid:
            uid = self.rfid.read_uid()
            if uid:
                self.db.assign_rfid(sid, uid)
                self.db.log_audit(actor, "assign_rfid", f"student_id={sid} uid={uid}")
                self.logger.info("RFID reassigned")

        change_fp = input("Update fingerprints? (y/N): ").strip().lower() == "y"
        if change_fp:
            self.db.delete_fingerprints_for_student(sid)
            self.db.log_audit(actor, "delete_fingerprints", f"student_id={sid}")
            for finger_name in ["left_index", "right_index"]:
                tid = self.fp.enroll(sid, finger_name)
                if tid:
                    self.db.add_fingerprint(sid, tid, finger_name)
                    self.db.log_audit(actor, "add_fingerprint", f"student_id={sid} finger={finger_name} tid={tid}")

    def remove_student_flow(self, actor: str) -> None:
        sid = int(input("Enter student id to remove (soft-delete): ").strip())
        self.db.soft_delete_student(sid)
        self.db.log_audit(actor, "soft_delete_student", f"student_id={sid}")
        self.logger.info("Student soft-deleted")

    def export_attendance_flow(self, actor: str) -> None:
        date_prefix = input("Filter date prefix (YYYY-MM-DD, blank for all): ").strip() or None
        course = input("Course (blank for all): ").strip() or None
        branch = input("Branch (blank for all): ").strip() or None
        rows = self.db.get_attendance_filtered(date_prefix, course, branch)
        self.db.log_audit(actor, "export_attendance", f"filters date={date_prefix} course={course} branch={branch}")
        for r in rows:
            print(dict(r))

    def view_logs_flow(self, actor: str) -> None:
        print("Recent audit logs (last 20):")
        cur = self.db.conn.cursor()
        cur.execute("SELECT * FROM audit_logs ORDER BY created_at DESC LIMIT 20")
        for row in cur.fetchall():
            print(dict(row))
        self.db.log_audit(actor, "view_logs", "last 20 audit logs viewed")
