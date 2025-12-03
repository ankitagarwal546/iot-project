# Automated Student Attendance Monitoring & Analytics System

Production-ready Raspberry Pi 5 project using RFID (RC522), Fingerprint (UART), 16×2 LCD, optional buzzer/LED. Supports Attendance mode (RFID + Fingerprint) and Management mode (admin CRUD). Robust SQLite storage, autosave to CSV/JSON, simulated mode when hardware not available.

## Prerequisites
- Raspberry Pi OS (Debian-based) on Raspberry Pi 5
- Python 3.11+
- `pip` and `virtualenv` recommended
- SPI and I2C enabled (for RC522 and I2C LCD) via `raspi-config`

## Wiring (Pi 5)
- RC522 (MFRC522 SPI):
  - SDA -> `GPIO 8 (CE0)`
  - SCK -> `GPIO 11 (SCLK)`
  - MOSI -> `GPIO 10 (MOSI)`
  - MISO -> `GPIO 9 (MISO)`
  - IRQ -> (not used)
  - GND -> GND
  - RST -> `GPIO 25` (configurable in library)
  - 3.3V -> 3.3V
- Fingerprint Sensor (UART):
  - TX -> `GPIO 15 (RXD)`
  - RX -> `GPIO 14 (TXD)`
  - VCC -> 3.3V/5V (per module spec)
  - GND -> GND
- 16×2 LCD (I2C backpack PCF8574):
  - SDA -> `GPIO 2 (SDA)`
  - SCL -> `GPIO 3 (SCL)`
  - VCC -> 5V
  - GND -> GND
- Optional buzzer/LED: connect via GPIO through resistor/transistor per your design.

## Installation
```bash
cd "IOTIC MINDS/attendance_system"
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

If hardware libraries fail to install on non-Pi, set simulated mode in `config.yaml` by disabling `lcd_enabled`, `rfid_enabled`, `fingerprint_enabled`.

## Configuration
Edit `config.yaml`:
- `db_path`, `logs_dir`, `exports_dir`
- `admin_username`, `admin_password_hash` (leave empty to be prompted on first run)
- `duplicate_window_minutes`, `autosave_every_n_records`, `autosave_every_n_minutes`
- `lcd_enabled`, `rfid_enabled`, `fingerprint_enabled`, `enable_buzzer`, `enable_led`

## Initialize Database
```bash
python3 -m attendance_system.init_db
```
You will be prompted to set the admin password/PIN if none is configured.

## Usage
- Attendance Mode:
```bash
python3 -m attendance_system.main --mode attendance
```
Select course and branch; then students tap RFID and scan fingerprint.

- Management Mode:
```bash
python3 -m attendance_system.main --mode management
```
Login as admin, then add/update/remove students, assign RFID, enroll fingerprints, view/export attendance and logs.

## File Outputs
- CSV and JSON saved under `exports/` with pattern `attendance_<course>_<branch>_<YYYYMMDD_HHMMSS>.csv/.json`
- System log TXT under `logs/events_<YYYYMMDD>.txt`

## Troubleshooting
- Hardware not detected: set `*_enabled: false` in `config.yaml` to use simulated mode.
- DB corrupted: the app attempts a backup; check `backups/` and restore.
- Fingerprint mismatch: re-enroll fingerprints via Management.
- RC522 permissions: ensure SPI enabled and correct wiring.

## Tests
Run unit tests:
```bash
pytest -q
```

## Optional Web UI
A simple Flask UI can be added later; enable by installing Flask and creating routes to query `attendance` and `audit_logs`.

## Reset Admin
If locked out, run `python3 -m attendance_system.init_db` and set a new password/PIN when prompted.

## License
MIT
