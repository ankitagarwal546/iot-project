"""Initialize SQLite DB with schema and default admin user.

Run: python3 init_db.py
"""

from __future__ import annotations

from .utils import load_config, Logger, hash_password
from .database import Database


def main() -> None:
    cfg = load_config()
    logger = Logger(cfg.logs_dir)
    db = Database(cfg.db_path, logger)
    if not cfg.admin_password_hash:
        # Create default admin from config username and a default PIN in config.yaml (plain) is not stored.
        # For security, require user to input a PIN/password now.
        print("No ADMIN_PASSWORD_HASH in config. Set an admin password now.")
        pw = input("Enter new admin password/PIN: ").strip()
        db.upsert_admin(cfg.admin_username, hash_password(pw))
        logger.info(f"Admin '{cfg.admin_username}' created/updated.")
    else:
        db.upsert_admin(cfg.admin_username, cfg.admin_password_hash)
        logger.info(f"Admin '{cfg.admin_username}' ensured in DB.")
    print("Database initialized at", cfg.db_path)


if __name__ == "__main__":
    main()
