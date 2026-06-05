# Sistem Monitoring Jemuran

Real-time laundry monitoring system using an Arduino rain sensor, Python/Flask backend, and a live web dashboard.

---

## Quick Start

1. **Install dependencies**
   ```bash
   cd jemuran-monitor
   pip install -r requirements.txt
   ```

2. **Copy the env file**
   ```bash
   cp .env.example .env
   ```

3. **Start the server** (Terminal 1)
   ```bash
   python app.py
   # → Server running on http://0.0.0.0:5000
   ```

4. **Start the bridge** (Terminal 2)
   ```bash
   # With real Arduino:
   python -m bridge.serial_bridge --port COM3

   # Without Arduino (mock mode):
   python -m bridge.serial_bridge --mock
   ```

5. **Open the dashboard** → http://localhost:5000

---

## Running without Arduino

```bash
python -m bridge.serial_bridge --mock
# [INFO] Mock mode active. Generating fake data...
# [DATA] {'sensor_val': 823, 'status': 'CERAH', ...} -> Status: 200
```

---

## Admin Panel

Navigate to http://localhost:5000/admin (redirects to login).

**Default credentials:** `admin` / `admin123`

| Page | URL | Description |
|---|---|---|
| Login | `/admin/login` | Admin authentication |
| Dashboard | `/admin` | Stats overview + last 5 readings |
| Configuration | `/admin/config` | Adjust thresholds, interval, alarm |
| Data Management | `/admin/data` | Browse, filter, and delete records |

---

## Hardware Wiring

| Component            | Arduino Pin | Direction |
|----------------------|-------------|-----------|
| Rain sensor AO       | A0          | INPUT     |
| LED Merah (HUJAN)    | D5          | OUTPUT    |
| LED Kuning (GERIMIS) | D6          | OUTPUT    |
| LED Hijau (CERAH)    | D3          | OUTPUT    |
| Buzzer (aktif)       | D8          | OUTPUT    |

Sensor module: FC-37 / YL-83. Connect VCC→5V, GND→GND, AO→A0.

---

## Thresholds

```
ADC value < 400  → HUJAN   (Segera Angkat Pakaian)
ADC value < 700  → GERIMIS (Waspadai Cuaca)
ADC value ≥ 700  → CERAH   (Aman Menjemur)
```

Thresholds can be changed live from the admin config page without redeploying.

---

## Environment Variables

| Variable       | Default                   | Description           |
|----------------|---------------------------|-----------------------|
| `SECRET_KEY`   | `ganti_dengan_key_rahasia`| Flask session secret  |
| `ARDUINO_PORT` | `COM3`                    | Default serial port   |
| `SERVER_PORT`  | `5000`                    | Flask server port     |

---

## API Reference

| Method   | Endpoint           | Description                                    |
|----------|--------------------|------------------------------------------------|
| `POST`   | `/api/sensor-data` | Ingest a reading from the bridge               |
| `GET`    | `/api/status`      | Latest sensor reading                          |
| `GET`    | `/api/history`     | Readings (`?limit=&offset=&status=`)           |
| `GET`    | `/api/stats`       | Count breakdown for last 24 h                 |

---

## Project Structure

```
jemuran-monitor/
├── app.py                      Flask server (flat, raw sqlite3)
├── requirements.txt
├── .env.example
│
├── firmware/
│   └── firmware.ino            Arduino sketch
│
├── bridge/
│   └── serial_bridge.py        Serial → API bridge
│
├── static/
│   ├── css/
│   │   ├── dashboard.css
│   │   └── admin.css
│   └── js/
│       ├── dashboard.js        SocketIO client + alarm logic
│       └── admin.js
│
├── templates/
│   ├── base.html
│   ├── dashboard.html          Public dashboard
│   └── admin/
│       ├── login.html
│       ├── index.html
│       ├── config.html
│       └── data.html
│
├── tests/
│   ├── conftest.py
│   ├── test_api.py
│   ├── test_admin.py
│   └── test_bridge.py
│
└── scripts/
    ├── run_server.sh
    ├── run_bridge.sh
    └── seed_fake_data.py       Seed 500 fake readings for demo
```

---

## Running Tests

```bash
pytest tests/ -v
# → 30 passed
```

All tests use a temporary SQLite database and do not require real hardware.

---

## Seeding Demo Data

```bash
python scripts/seed_fake_data.py
# → Seeded 500 records.
```
