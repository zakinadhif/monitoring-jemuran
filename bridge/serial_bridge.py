"""Serial bridge — reads Arduino serial lines and POSTs to the Flask API.

Supports three line formats emitted by Arduino firmware variants:
  1. JSON:    {"sensor_val":350,"status":"HUJAN","kondisi":"...","ts":...}
  2. Pipe:    CERAH|1023|Jemuran Aman
  3. Verbose: Nilai Sensor: 1023 | Status: CERAH
"""

import argparse
import json
import logging
import os
import random
import re
import sys
import time
from collections import deque
from typing import Optional

import requests
import serial
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="[%(levelname)s %(asctime)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("bridge")

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

WINDOWS_PORTS = ["COM3", "COM4", "COM5", "COM6"]
UNIX_PORTS = ["/dev/ttyUSB0", "/dev/ttyUSB1", "/dev/ttyACM0", "/dev/ttyACM1"]
RECONNECT_DELAY = 5  # seconds
BUFFER_MAX = 100     # records to buffer when API is down
API_TIMEOUT = 3.0    # seconds per POST


# Mapping from status string to kondisi — matches firmware kondisiJemuran strings
_KONDISI_MAP = {
    "HUJAN":   "Segera Angkat Pakaian",
    "GERIMIS": "Waspadai Cuaca",
    "CERAH":   "Aman Menjemur",
}

# Normalise non-standard status labels to canonical values
_STATUS_ALIASES = {
    "AMAN":   "CERAH",
    "BAHAYA": "HUJAN",
    "WASPADA": "GERIMIS",
}

# Pipe format: STATUS|VALUE|Kondisi text
_RE_PIPE = re.compile(r'^([A-Z]+)\|(\d+)\|(.+)$')

# Verbose format: "Nilai Sensor: 1023 | Status: CERAH"
_RE_VERBOSE = re.compile(r'Nilai Sensor:\s*(\d+)\s*\|\s*Status:\s*([A-Z]+)', re.IGNORECASE)


def parse_line(raw: str) -> Optional[dict]:
    """Try to parse a serial line in any supported format.

    Returns a dict with sensor_val, status, kondisi on success, or None.
    """
    raw = raw.strip()
    if not raw:
        return None

    # 1. JSON
    if raw.startswith("{"):
        try:
            data = json.loads(raw)
            status = _normalise_status(data.get("status", ""))
            if not status:
                return None
            return {
                "sensor_val": int(data["sensor_val"]),
                "status": status,
                "kondisi": data.get("kondisi") or _KONDISI_MAP[status],
            }
        except (json.JSONDecodeError, KeyError, TypeError, ValueError):
            return None

    # 2. Pipe: STATUS|VALUE|Kondisi
    m = _RE_PIPE.match(raw)
    if m:
        status = _normalise_status(m.group(1))
        if status:
            return {
                "sensor_val": int(m.group(2)),
                "status": status,
                "kondisi": m.group(3).strip() or _KONDISI_MAP[status],
            }

    # 3. Verbose debug line: "Nilai Sensor: X | Status: Y"
    # The firmware emits this as a second debug line after every pipe-format line.
    # Treat it as a no-op (don't POST, don't warn).
    if _RE_VERBOSE.search(raw):
        return None

    return None


def process_line(raw: str, api_url: str) -> None:
    """Parse a single line and POST to the API if valid. Thin wrapper for testability."""
    payload = parse_line(raw)
    if payload is None:
        return
    try:
        requests.post(f"{api_url}/api/sensor-data", json=payload, timeout=API_TIMEOUT)
    except requests.RequestException:
        pass


def _normalise_status(raw: str) -> Optional[str]:
    """Return canonical status (HUJAN/GERIMIS/CERAH) or None if unrecognised."""
    s = raw.strip().upper()
    s = _STATUS_ALIASES.get(s, s)
    return s if s in _KONDISI_MAP else None


# ---------------------------------------------------------------------------
# Port auto-detection
# ---------------------------------------------------------------------------

def detect_port(baud: int) -> Optional[str]:
    """Try candidate ports in order; return first that sends valid JSON within 3 s."""
    override = os.getenv("ARDUINO_PORT")
    if override:
        return override

    candidates = WINDOWS_PORTS if sys.platform == "win32" else UNIX_PORTS
    for port in candidates:
        try:
            with serial.Serial(port, baud, timeout=3) as s:
                deadline = time.time() + 3
                while time.time() < deadline:
                    raw = s.readline().decode("utf-8", errors="ignore").strip()
                    if raw:
                        json.loads(raw)  # will raise if not valid JSON
                        log.info("Auto-detected port: %s", port)
                        return port
        except Exception:
            continue
    return None


# ---------------------------------------------------------------------------
# API poster
# ---------------------------------------------------------------------------

def post_reading(url: str, payload: dict, buffer: deque) -> None:
    """POST payload to API; buffer on failure; flush buffer on recovery."""
    buffer.append(payload)
    if len(buffer) > BUFFER_MAX:
        buffer.popleft()  # drop oldest

    flushed = 0
    while buffer:
        item = buffer[0]
        try:
            resp = requests.post(
                f"{url}/api/sensor-data",
                json=item,
                timeout=API_TIMEOUT,
            )
            log.info("[DATA] %s -> %s", item, resp.status_code)
            buffer.popleft()
            flushed += 1
        except requests.RequestException as exc:
            log.warning("API POST failed (%s). Buffered %d records.", exc, len(buffer))
            return
    if flushed > 1:
        log.info("Flushed %d buffered records.", flushed)


# ---------------------------------------------------------------------------
# Mock data generator
# ---------------------------------------------------------------------------

def _mock_reading() -> dict:
    """Generate a fake sensor reading weighted by realistic probability."""
    roll = random.random()
    if roll < 0.60:
        status, kondisi = "CERAH", "Aman Menjemur"
        val = random.randint(750, 1000)
    elif roll < 0.85:
        status, kondisi = "GERIMIS", "Waspadai Cuaca"
        val = random.randint(400, 700)
    else:
        status, kondisi = "HUJAN", "Segera Angkat Pakaian"
        val = random.randint(50, 399)

    return {
        "sensor_val": val,
        "status": status,
        "kondisi": kondisi,
        "ts": int(time.time() * 1000),
    }


def run_mock(url: str, interval: float) -> None:
    """Run indefinitely generating fake data and POSTing to the API."""
    log.info("Mock mode active. Generating fake data every %.1f s…", interval)
    buffer: deque = deque()
    while True:
        reading = _mock_reading()
        post_reading(url, reading, buffer)
        time.sleep(interval)


# ---------------------------------------------------------------------------
# Real serial reader
# ---------------------------------------------------------------------------

def run_serial(port: str, baud: int, url: str, interval: float) -> None:
    """Open serial port and stream readings to the API, reconnecting on error."""
    buffer: deque = deque()
    while True:
        try:
            log.info("Connecting to %s @ %d baud…", port, baud)
            with serial.Serial(port, baud, timeout=0.5) as ser:
                log.info("Connected.")
                ser.reset_input_buffer()
                while True:
                    raw = ser.readline().decode("utf-8", errors="ignore").strip()
                    if not raw:
                        continue
                    payload = parse_line(raw)
                    if payload is None:
                        log.debug("Skipping line: %r", raw)
                        continue
                    ser.reset_input_buffer()  # discard backlog, keep data fresh
                    post_reading(url, payload, buffer)

        except serial.SerialException as exc:
            log.warning("Serial error: %s. Reconnecting in %d s…", exc, RECONNECT_DELAY)
            time.sleep(RECONNECT_DELAY)
        except KeyboardInterrupt:
            log.info("Bridge stopped.")
            break


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def main() -> None:
    """Parse CLI args and start the bridge."""
    parser = argparse.ArgumentParser(description="Jemuran serial bridge")
    parser.add_argument("--port", default=None, help="Serial port (e.g. COM3)")
    parser.add_argument("--baud", type=int, default=9600, help="Baud rate")
    parser.add_argument(
        "--url", default="http://localhost:5000", help="Flask server base URL"
    )
    parser.add_argument(
        "--mock", action="store_true", help="Generate fake data instead of reading serial"
    )
    args = parser.parse_args()

    interval = int(os.getenv("READ_INTERVAL_MS", 2000)) / 1000.0

    if args.mock:
        run_mock(args.url, interval)
        return

    port = args.port or detect_port(args.baud)
    if not port:
        log.error("No Arduino found. Pass --port or set ARDUINO_PORT env var.")
        sys.exit(1)

    run_serial(port, args.baud, args.url, interval)


if __name__ == "__main__":
    main()
