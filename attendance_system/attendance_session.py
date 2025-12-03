"""Attendance session logic.

Handles student check-ins: RFID + Fingerprint, duplicate prevention, autosave CSV/JSON.
"""

from __future__ import annotations

import csv
import os
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from .utils import Logger, generate_session_id, iso_now, write_json
from .database import Database
from .rfid_reader import RFIDReader
from .fingerprint_reader import FingerprintReader
from .lcd_display import LCDDisplay


class AttendanceSession:
    def __init__(
        self,
        db: Database,
        logger: Logger,
        lcd: LCDDisplay,
        rfid: RFIDReader,
        fp: FingerprintReader,
        exports_dir: str,
        duplicate_window_minutes: int,
        autosave_every_n_records: int,
        autosave_every_n_minutes: int,
    ) -> None:
        self.db = db
        self.logger = logger
        self.lcd = lcd
        self.rfid = rfid
        self.fp = fp
        self.exports_dir = exports_dir
        self.session_id = generate_session_id()
        self.duplicate_window = timedelta(minutes=duplicate_window_minutes)
        self.autosave_n = autosave_every_n_records
        self.autosave_minutes = autosave_every_n_minutes
        self._records_buffer: List[Dict[str, str]] = []
        self._last_autosave = datetime.now()

    def _csv_path(self, course: str, branch: str) -> str:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        fname = f"attendance_{course}_{branch}_{ts}.csv"
        return os.path.join(self.exports_dir, fname)

    def _json_path(self, course: str, branch: str) -> str:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        fname = f"attendance_{course}_{branch}_{ts}.json"
        return os.path.join(self.exports_dir, fname)

    def _write_csv(self, path: str, rows: List[Dict[str, str]]) -> None:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        header = ["session_id", "timestamp_iso", "student_id", "name", "roll_no", "branch", "course", "method"]
        new_file = not os.path.exists(path)
        with open(path, "a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=header)
            if new_file:
                writer.writeheader()
            for r in rows:
                writer.writerow(r)

    def _should_autosave(self) -> bool:
        if len(self._records_buffer) >= self.autosave_n:
            return True
        if datetime.now() - self._last_autosave >= timedelta(minutes=self.autosave_minutes):
            return True
        return False

    def _flush_autosave(self, csv_path: str, json_path: str) -> None:
        if not self._records_buffer:
            return
        self._write_csv(csv_path, self._records_buffer)
        write_json(json_path, self._records_buffer)
        self._records_buffer.clear()
        self._last_autosave = datetime.now()
        self.logger.info("Autosaved attendance session records to CSV/JSON")

    def run(self, course: str, branch: str) -> None:
        self.logger.info(f"Starting attendance session {self.session_id} for {course}/{branch}")
        self.lcd.display_line("Attendance Mode", 0)
        self.lcd.display_line(f"{course}/{branch}", 1)

        csv_path = self._csv_path(course, branch)
        json_path = self._json_path(course, branch)

        # Cache for duplicate prevention: student_id -> last timestamp
        last_seen: Dict[int, datetime] = {}
        method = "RFID+FINGERPRINT"

        try:
            while True:
                self.lcd.display_line("Tap RFID card", 0)
                uid = self.rfid.read_uid()
                if uid is None or uid == "":
                    # Allow faculty to stop with blank or Ctrl+C
                    self.logger.info("Attendance session stop requested or no UID.")
                    break
                student = self.db.get_student_by_uid(uid)
                if not student:
                    self.logger.warn("Unknown RFID UID. Not registered.")
                    self.lcd.display_line("RFID unknown", 0)
                    self.lcd.display_line("Ask to register", 1)
                    time.sleep(1.0)
                    continue

                student_id = int(student["id"])  # type: ignore
                # Duplicate prevention
                now_dt = datetime.now()
                if student_id in last_seen:
                    if now_dt - last_seen[student_id] < self.duplicate_window:
                        self.logger.info("Duplicate check-in ignored by threshold")
                        self.lcd.display_line("Duplicate ignored", 0)
                        self.lcd.display_line("Wait threshold", 1)
                        time.sleep(0.8)
                        continue

                self.lcd.display_line("Scan fingerprint", 0)
                fps = self.db.get_fingerprints_for_student(student_id)
                expected_ids = [str(r["fp_template_id"]) for r in fps]
                if not expected_ids:
                    self.logger.warn("No fingerprints enrolled for student")
                    self.lcd.display_line("No fingerprint", 0)
                    self.lcd.display_line("See admin", 1)
                    time.sleep(0.8)
                    continue

                matched = self.fp.match(expected_ids)
                if not matched:
                    self.logger.warn("Fingerprint mismatch")
                    self.lcd.display_line("Fingerprint fail", 0)
                    self.lcd.display_line("Retry", 1)
                    time.sleep(0.8)
                    continue

                present_at = iso_now()
                self.db.log_attendance(
                    student_id=student_id,
                    name=str(student["name"]),
                    roll_no=str(student["roll_no"]),
                    branch=str(student.get("branch", "")),
                    course=course,
                    present_at=present_at,
                    method=method,
                    session_id=self.session_id,
                )
                last_seen[student_id] = now_dt

                rec = {
                    "session_id": self.session_id,
                    "timestamp_iso": present_at,
                    "student_id": str(student_id),
                    "name": str(student["name"]),
                    "roll_no": str(student["roll_no"]),
                    "branch": str(student.get("branch", "")),
                    "course": course,
                    "method": method,
                }
                self._records_buffer.append(rec)
                self.lcd.display_line("Marked PRESENT", 0)
                self.lcd.display_line(str(student["name"])[:16], 1)
                self.logger.info(f"Attendance marked: {student['name']} ({student['roll_no']})")

                if self._should_autosave():
                    self._flush_autosave(csv_path, json_path)

        except KeyboardInterrupt:
            self.logger.info("Attendance session interrupted by user.")
        finally:
            # Final flush
            self._flush_autosave(csv_path, json_path)
            self.logger.info(f"Session {self.session_id} ended. Files: {csv_path}, {json_path}")
