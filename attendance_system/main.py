"""Main entrypoint for Attendance Monitoring & Analytics System.

Usage examples:
- python3 main.py --mode attendance
- python3 main.py --mode management
"""

from __future__ import annotations

import argparse

from .utils import load_config, Logger
from .database import Database
from .lcd_display import LCDDisplay
from .rfid_reader import RFIDReader
from .fingerprint_reader import FingerprintReader
from .attendance_session import AttendanceSession
from .management import Management


def run_attendance(db: Database, logger: Logger, lcd: LCDDisplay, rfid: RFIDReader, fp: FingerprintReader, cfg) -> None:
    course = input("Select course: ").strip()
    branch = input("Select branch: ").strip()
    session = AttendanceSession(
        db=db,
        logger=logger,
        lcd=lcd,
        rfid=rfid,
        fp=fp,
        exports_dir=cfg.exports_dir,
        duplicate_window_minutes=cfg.duplicate_window_minutes,
        autosave_every_n_records=cfg.autosave_every_n_records,
        autosave_every_n_minutes=cfg.autosave_every_n_minutes,
    )
    session.run(course, branch)


def run_management(db: Database, logger: Logger, lcd: LCDDisplay, rfid: RFIDReader, fp: FingerprintReader, cfg) -> None:
    mgmt = Management(db, logger, lcd, rfid, fp)
    username = input("Admin username: ").strip()
    password = input("Admin password/PIN: ").strip()
    if not mgmt.authenticate(username, password):
        print("Authentication failed.")
        return

    while True:
        print("\nManagement Menu:")
        print("1) Add student")
        print("2) Update student")
        print("3) Remove student (soft-delete)")
        print("4) Export/Review attendance")
        print("5) View logs")
        print("0) Exit management")
        choice = input("Choose: ").strip()
        if choice == "1":
            mgmt.add_student_flow(username)
        elif choice == "2":
            mgmt.update_student_flow(username)
        elif choice == "3":
            mgmt.remove_student_flow(username)
        elif choice == "4":
            mgmt.export_attendance_flow(username)
        elif choice == "5":
            mgmt.view_logs_flow(username)
        elif choice == "0":
            break
        else:
            print("Invalid choice.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Attendance System")
    parser.add_argument("--mode", choices=["attendance", "management"], help="Operational mode")
    args = parser.parse_args()

    cfg = load_config()
    logger = Logger(cfg.logs_dir)
    db = Database(cfg.db_path, logger)
    lcd = LCDDisplay(cfg.lcd_enabled, logger)
    rfid = RFIDReader(cfg.rfid_enabled, logger)
    fp = FingerprintReader(cfg.fingerprint_enabled, logger)

    print("Menu: Attendance / Management / Shutdown")
    if args.mode == "attendance":
        run_attendance(db, logger, lcd, rfid, fp, cfg)
    elif args.mode == "management":
        run_management(db, logger, lcd, rfid, fp, cfg)


if __name__ == "__main__":
    main()
