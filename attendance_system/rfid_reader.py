"""RC522 RFID reader abstraction.

Uses MFRC522 library when available; otherwise falls back to a CLI mock.
"""

from __future__ import annotations

from typing import Optional

from .utils import Logger


class RFIDReader:
    """RFID reader wrapper.

    In production, integrates with RC522 (MFRC522 or pi-rc522). In simulated mode,
    read_uid() prompts from console.
    """

    def __init__(self, enabled: bool, logger: Optional[Logger] = None) -> None:
        self.enabled = enabled
        self.logger = logger
        self.hw = None
        if self.enabled:
            try:
                # Try common libraries
                from mfrc522 import SimpleMFRC522  # type: ignore

                self.hw = SimpleMFRC522()
                if self.logger:
                    self.logger.info("RFID: Using mfrc522 SimpleMFRC522 driver")
            except Exception:
                try:
                    # Alternative library
                    import RPi.GPIO as GPIO  # noqa: F401
                    if self.logger:
                        self.logger.warn("RFID: mfrc522 unavailable. Falling back to simulated mode.")
                    self.enabled = False
                except Exception:
                    if self.logger:
                        self.logger.warn("RFID: No GPIO available. Simulated mode.")
                    self.enabled = False

    def read_uid(self) -> Optional[str]:
        """Block until a card is read; return UID as hex string.

        In simulated mode, prompts user to type UID.
        """
        if not self.enabled or self.hw is None:
            try:
                val = input("[SIM-RFID] Enter UID (hex or string), or blank to cancel: ").strip()
                return val or None
            except KeyboardInterrupt:
                return None
        try:
            uid, _ = self.hw.read()  # Some drivers return (id, text)
            return str(uid)
        except Exception as e:
            if self.logger:
                self.logger.error(f"RFID read error: {e}. Switching to simulated mode...")
            self.enabled = False
            return self.read_uid()
