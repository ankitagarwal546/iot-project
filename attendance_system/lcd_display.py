"""16x2 LCD display wrapper.

Supports RPLCD or Adafruit_CharLCD; falls back to console printing in simulation.
"""

from __future__ import annotations

from typing import Optional

from .utils import Logger


class LCDDisplay:
    def __init__(self, enabled: bool, logger: Optional[Logger] = None) -> None:
        self.enabled = enabled
        self.logger = logger
        self.hw = None
        if self.enabled:
            try:
                from RPLCD.i2c import CharLCD  # type: ignore

                # Default I2C address/pins may vary; this may fail off Pi.
                try:
                    self.hw = CharLCD('PCF8574', 0x27)
                    if self.logger:
                        self.logger.info("LCD: Using RPLCD i2c CharLCD at 0x27")
                except Exception as e:
                    if self.logger:
                        self.logger.warn(f"LCD init failed: {e}. Simulated mode.")
                    self.enabled = False
            except Exception:
                try:
                    from Adafruit_CharLCD import Adafruit_CharLCD  # type: ignore
                    # Not initializing here due to platform variance
                    if self.logger:
                        self.logger.warn("LCD: Adafruit_CharLCD available but not initialized. Simulated mode.")
                    self.enabled = False
                except Exception:
                    if self.logger:
                        self.logger.warn("LCD: No library available. Simulated mode.")
                    self.enabled = False

    def clear(self) -> None:
        if not self.enabled or self.hw is None:
            return
        try:
            self.hw.clear()
        except Exception:
            pass

    def display_line(self, text: str, line: int = 0) -> None:
        """Display short text on the given LCD line (0 or 1)."""
        if not self.enabled or self.hw is None:
            # Simulated: print with prefix
            print(f"[LCD line {line}] {text}")
            return
        try:
            self.hw.cursor_pos = (line, 0)
            self.hw.write_string(text[:16])
        except Exception as e:
            if self.logger:
                self.logger.warn(f"LCD display error: {e}")
