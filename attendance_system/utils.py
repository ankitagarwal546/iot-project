"""Utility helpers: config loading, logging, time, hashing.

This module provides:
- Config loader from YAML and environment (.env)
- Structured logging to console and file
- Time helpers for ISO 8601 timestamps
- Bcrypt hashing and verification for admin PIN/password
- Safe file operations (autosave, backups)
"""

from __future__ import annotations

import os
import sys
import json
import uuid
import shutil
import signal
import pathlib
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional

import yaml
from dotenv import load_dotenv
import bcrypt


APP_NAME = "attendance_system"


def iso_now() -> str:
    """Return current time in ISO 8601 with UTC timezone."""
    return datetime.now(timezone.utc).isoformat()


def ensure_dir(path: str) -> None:
    pathlib.Path(path).mkdir(parents=True, exist_ok=True)


@dataclass
class Config:
    db_path: str
    logs_dir: str
    exports_dir: str
    admin_username: str
    admin_password_hash: str
    duplicate_window_minutes: int
    autosave_every_n_records: int
    autosave_every_n_minutes: int
    enable_buzzer: bool
    enable_led: bool
    lcd_enabled: bool
    rfid_enabled: bool
    fingerprint_enabled: bool


def load_config(config_path: str = "config.yaml") -> Config:
    """Load configuration from YAML and environment variables."""
    load_dotenv()
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"Config file not found: {config_path}")
    with open(config_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}

    db_path = os.getenv("DB_PATH", data.get("db_path", "attendance.db"))
    logs_dir = os.getenv("LOGS_DIR", data.get("logs_dir", "logs"))
    exports_dir = os.getenv("EXPORTS_DIR", data.get("exports_dir", "exports"))
    admin_username = os.getenv("ADMIN_USERNAME", data.get("admin_username", "admin"))
    admin_password_hash = os.getenv("ADMIN_PASSWORD_HASH", data.get("admin_password_hash", ""))
    duplicate_window_minutes = int(os.getenv("DUPLICATE_WINDOW_MINUTES", data.get("duplicate_window_minutes", 5)))
    autosave_every_n_records = int(os.getenv("AUTOSAVE_EVERY_N_RECORDS", data.get("autosave_every_n_records", 10)))
    autosave_every_n_minutes = int(os.getenv("AUTOSAVE_EVERY_N_MINUTES", data.get("autosave_every_n_minutes", 5)))
    enable_buzzer = str(os.getenv("ENABLE_BUZZER", data.get("enable_buzzer", True))).lower() == "true"
    enable_led = str(os.getenv("ENABLE_LED", data.get("enable_led", True))).lower() == "true"
    lcd_enabled = str(os.getenv("LCD_ENABLED", data.get("lcd_enabled", True))).lower() == "true"
    rfid_enabled = str(os.getenv("RFID_ENABLED", data.get("rfid_enabled", True))).lower() == "true"
    fingerprint_enabled = str(os.getenv("FINGERPRINT_ENABLED", data.get("fingerprint_enabled", True))).lower() == "true"

    ensure_dir(logs_dir)
    ensure_dir(exports_dir)

    return Config(
        db_path=db_path,
        logs_dir=logs_dir,
        exports_dir=exports_dir,
        admin_username=admin_username,
        admin_password_hash=admin_password_hash,
        duplicate_window_minutes=duplicate_window_minutes,
        autosave_every_n_records=autosave_every_n_records,
        autosave_every_n_minutes=autosave_every_n_minutes,
        enable_buzzer=enable_buzzer,
        enable_led=enable_led,
        lcd_enabled=lcd_enabled,
        rfid_enabled=rfid_enabled,
        fingerprint_enabled=fingerprint_enabled,
    )


class Logger:
    """Simple logger that writes to console and rotating TXT log file."""

    def __init__(self, logs_dir: str) -> None:
        self.logs_dir = logs_dir
        ensure_dir(self.logs_dir)
        self.log_file = os.path.join(self.logs_dir, f"events_{datetime.now().strftime('%Y%m%d')}.txt")

    def _write_file(self, level: str, msg: str) -> None:
        line = f"[{iso_now()}] {level}: {msg}\n"
        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(line)

    def info(self, msg: str) -> None:
        print(f"INFO: {msg}")
        self._write_file("INFO", msg)

    def warn(self, msg: str) -> None:
        print(f"WARN: {msg}")
        self._write_file("WARN", msg)

    def error(self, msg: str) -> None:
        print(f"ERROR: {msg}")
        self._write_file("ERROR", msg)


def hash_password(plain: str) -> str:
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(plain.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


def safe_backup_db(db_path: str, logger: Optional[Logger] = None) -> Optional[str]:
    """Create a timestamped backup of the DB if possible."""
    if not os.path.exists(db_path):
        return None
    backup_dir = os.path.join(os.path.dirname(db_path) or ".", "backups")
    ensure_dir(backup_dir)
    backup_path = os.path.join(backup_dir, f"attendance_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db")
    try:
        shutil.copy2(db_path, backup_path)
        if logger:
            logger.info(f"Database backup created at {backup_path}")
        return backup_path
    except Exception as e:
        if logger:
            logger.error(f"Failed to backup DB: {e}")
        return None


def generate_session_id() -> str:
    return str(uuid.uuid4())


def write_json(path: str, data: Any) -> None:
    ensure_dir(os.path.dirname(path) or ".")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


class GracefulKiller:
    """Graceful shutdown handler for Ctrl+C."""

    kill_now = False

    def __init__(self):
        signal.signal(signal.SIGINT, self.exit_gracefully)
        signal.signal(signal.SIGTERM, self.exit_gracefully)

    def exit_gracefully(self, *_):
        self.kill_now = True
