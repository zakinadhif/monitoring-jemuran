"""Seed 500 fake readings into monitoring.db for demo/testing."""

import datetime
import os
import random
import sqlite3
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

DB_PATH = "monitoring.db"
N = 500
WEIGHTS = [
    ("CERAH",   0.65, 750, 1000),
    ("GERIMIS", 0.25, 400,  700),
    ("HUJAN",   0.10,  50,  399),
]
KONDISI = {
    "CERAH":   "Aman Menjemur",
    "GERIMIS": "Waspadai Cuaca",
    "HUJAN":   "Segera Angkat Pakaian",
}

rows = []
now = datetime.datetime.utcnow()
for i in range(N):
    ts = now - datetime.timedelta(seconds=i * 172)   # spread over ~48 h
    r = random.random()
    cumulative = 0.0
    for status, w, lo, hi in WEIGHTS:
        cumulative += w
        if r < cumulative:
            val = random.randint(lo, hi)
            rows.append((ts.isoformat(), val, status, KONDISI[status]))
            break

with sqlite3.connect(DB_PATH) as conn:
    conn.executemany(
        "INSERT INTO sensor_readings"
        " (timestamp, raw_value, status_cuaca, kondisi_jemuran)"
        " VALUES (?,?,?,?)",
        rows,
    )
print(f"Seeded {N} records.")
