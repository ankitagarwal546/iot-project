"""Fingerprint sensor abstraction layer.

Uses pyfingerprint when available. Otherwise, provides simulated enrollment and matching via CLI.
"""

from __future__ import annotations

from typing import Optional, List

from .utils import Logger


class FingerprintReader:
    """Fingerprint reader wrapper with simple template management.

    In production, interacts with UART fingerprint modules. In simulation,
    stores simple tokens and matches by equality.
    """

    def __init__(self, enabled: bool, logger: Optional[Logger] = None) -> None:
        self.enabled = enabled
        self.logger = logger
        self.hw = None
        if self.enabled:
            try:
                # Attempt to import pyfingerprint
                from pyfingerprint.pyfingerprint import PyFingerprint  # type: ignore

                # NOTE: Device path/baud may need config; using defaults
                # This will likely fail on non-Pi dev environments; fallback to sim.
                try:
                    self.hw = PyFingerprint('/dev/ttyUSB0', 57600, 0xFFFFFFFF, 0x00000000)
                    if self.logger:
                        self.logger.info("Fingerprint: Using pyfingerprint driver on /dev/ttyUSB0")
                except Exception as e:
                    if self.logger:
                        self.logger.warn(f"Fingerprint init failed: {e}. Simulated mode.")
                    self.enabled = False
            except Exception:
                if self.logger:
                    self.logger.warn("Fingerprint: pyfingerprint unavailable. Simulated mode.")
                self.enabled = False

        # Simulation storage: map of fp_template_id to a simple token string
        self._sim_templates: dict[str, str] = {}

    def enroll(self, student_id: int, finger_name: str) -> Optional[str]:
        """Enroll a fingerprint and return a template id (string)."""
        if not self.enabled or self.hw is None:
            token = input(f"[SIM-FP] {finger_name}: Type a token for student's fingerprint: ").strip()
            if not token:
                return None
            template_id = f"sim-{student_id}-{finger_name}"
            self._sim_templates[template_id] = token
            return template_id
        # Hardware enrollment flow (simplified)
        try:
            # Real sensors need multiple captures; placeholders here
            if self.logger:
                self.logger.info("Fingerprint: Place finger...")
            # ... actual capture steps omitted for brevity
            template_id = f"fp-{student_id}-{finger_name}"
            return template_id
        except Exception as e:
            if self.logger:
                self.logger.error(f"Fingerprint enroll error: {e}")
            return None

    def match(self, expected_template_ids: List[str]) -> bool:
        """Capture a fingerprint and check against expected template IDs."""
        if not self.enabled or self.hw is None:
            token = input("[SIM-FP] Scan: Type token to match: ").strip()
            for tid in expected_template_ids:
                if self._sim_templates.get(tid) == token:
                    return True
            return False
        try:
            # Real matching: capture image, convert, search template database
            # Here we return True as placeholder; in production, implement actual matching
            return True
        except Exception as e:
            if self.logger:
                self.logger.error(f"Fingerprint match error: {e}")
            return False
