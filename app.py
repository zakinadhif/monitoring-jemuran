# app.py - Flask Web Server
# [REPORT] base + [EXTENDS] admin, stats, argparse
from flask import (Flask, request, jsonify, render_template,
                   session, redirect, url_for, flash)
from flask_socketio import SocketIO
from functools import wraps
import sqlite3, datetime, os

from dotenv import load_dotenv
load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'ganti_dengan_key_rahasia')
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")
DB_PATH = 'monitoring.db'


# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------

def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS sensor_readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            raw_value INTEGER NOT NULL,
            status_cuaca TEXT NOT NULL,
            kondisi_jemuran TEXT NOT NULL
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS devices (
            device_id    INTEGER PRIMARY KEY AUTOINCREMENT,
            device_name  TEXT    NOT NULL DEFAULT 'Arduino_1',
            location     TEXT,
            port_serial  TEXT    NOT NULL DEFAULT 'COM3',
            status_aktif INTEGER NOT NULL DEFAULT 1,
            created_at   DATETIME DEFAULT CURRENT_TIMESTAMP
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS configurations (
            config_id         INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id         INTEGER NOT NULL DEFAULT 1,
            threshold_hujan   INTEGER NOT NULL DEFAULT 400,
            threshold_gerimis INTEGER NOT NULL DEFAULT 700,
            interval_baca     INTEGER NOT NULL DEFAULT 2000,
            alarm_aktif       INTEGER NOT NULL DEFAULT 1,
            FOREIGN KEY (device_id) REFERENCES devices(device_id)
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS admin_users (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL
        )""")
        conn.execute("""
            INSERT INTO devices (device_name, port_serial)
            SELECT 'Arduino_1', 'COM3'
            WHERE NOT EXISTS (SELECT 1 FROM devices)
        """)
        conn.execute("""
            INSERT INTO configurations (device_id, threshold_hujan, threshold_gerimis)
            SELECT 1, 400, 700
            WHERE NOT EXISTS (SELECT 1 FROM configurations)
        """)
        conn.execute("""
            INSERT OR IGNORE INTO admin_users (username, password)
            VALUES ('admin','admin123')
        """)


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'admin' not in session:
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated


# ---------------------------------------------------------------------------
# [REPORT] Public API routes
# ---------------------------------------------------------------------------

@app.route('/api/sensor-data', methods=['POST'])
def receive_data():
    data = request.get_json()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO sensor_readings (raw_value, status_cuaca, kondisi_jemuran)"
            " VALUES (?,?,?)",
            (data['sensor_val'], data['status'], data['kondisi'])
        )
    socketio.emit('update', data)   # broadcast ke semua browser
    return jsonify({"status": "ok"}), 200


@app.route('/api/status')
def get_status():
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT * FROM sensor_readings ORDER BY id DESC LIMIT 1"
        ).fetchone()
    if row:
        return jsonify({
            "id": row[0], "timestamp": row[1],
            "raw_value": row[2], "status": row[3], "kondisi": row[4]
        })
    return jsonify({"status": "CERAH", "kondisi": "Belum ada data"})


@app.route('/api/history')
def get_history():
    limit  = int(request.args.get('limit', 50))
    offset = int(request.args.get('offset', 0))
    status_filter = request.args.get('status', '')
    with get_db() as conn:
        if status_filter:
            rows = conn.execute(
                "SELECT * FROM sensor_readings WHERE status_cuaca=?"
                " ORDER BY id DESC LIMIT ? OFFSET ?",
                (status_filter, limit, offset)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM sensor_readings ORDER BY id DESC LIMIT ? OFFSET ?",
                (limit, offset)
            ).fetchall()
    return jsonify([{
        "id": r[0], "timestamp": r[1], "raw_value": r[2],
        "status": r[3], "kondisi": r[4]
    } for r in rows])


@app.route('/')
def dashboard():
    return render_template('dashboard.html')


# ---------------------------------------------------------------------------
# [EXTENDS] Stats endpoint
# ---------------------------------------------------------------------------

@app.route('/api/stats')
def get_stats():
    since = datetime.datetime.utcnow() - datetime.timedelta(hours=24)
    with get_db() as conn:
        rows = conn.execute(
            "SELECT status_cuaca, COUNT(*) as cnt FROM sensor_readings"
            " WHERE timestamp >= ? GROUP BY status_cuaca",
            (since,)
        ).fetchall()
    counts = {r['status_cuaca']: r['cnt'] for r in rows}
    total = sum(counts.values())
    return jsonify({
        "period_hours": 24,
        "total": total,
        "by_status": {
            "CERAH":   counts.get("CERAH", 0),
            "GERIMIS": counts.get("GERIMIS", 0),
            "HUJAN":   counts.get("HUJAN", 0),
        },
        "hujan_percent": round(counts.get("HUJAN", 0) / total * 100, 1) if total else 0
    })


# ---------------------------------------------------------------------------
# [EXTENDS] Admin routes
# ---------------------------------------------------------------------------

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    error = None
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        with get_db() as conn:
            row = conn.execute(
                "SELECT * FROM admin_users WHERE username=? AND password=?",
                (username, password)
            ).fetchone()
        if row:
            session['admin'] = username
            return redirect(url_for('admin_index'))
        error = "Username atau password salah"
    return render_template('admin/login.html', error=error)


@app.route('/admin/logout')
def admin_logout():
    session.clear()
    return redirect(url_for('admin_login'))


@app.route('/admin')
@login_required
def admin_index():
    with get_db() as conn:
        total = conn.execute(
            "SELECT COUNT(*) FROM sensor_readings"
        ).fetchone()[0]
        today = datetime.date.today().isoformat()
        today_count = conn.execute(
            "SELECT COUNT(*) FROM sensor_readings WHERE DATE(timestamp) = ?", (today,)
        ).fetchone()[0]
        last5 = conn.execute(
            "SELECT * FROM sensor_readings ORDER BY id DESC LIMIT 5"
        ).fetchall()
        config = conn.execute(
            "SELECT * FROM configurations LIMIT 1"
        ).fetchone()
        device = conn.execute(
            "SELECT * FROM devices LIMIT 1"
        ).fetchone()
        latest = conn.execute(
            "SELECT * FROM sensor_readings ORDER BY id DESC LIMIT 1"
        ).fetchone()
    return render_template('admin/index.html',
                           total=total, today_count=today_count,
                           last5=last5, config=config, device=device, latest=latest)


@app.route('/admin/config', methods=['GET', 'POST'])
@login_required
def admin_config():
    with get_db() as conn:
        config = conn.execute("SELECT * FROM configurations LIMIT 1").fetchone()
    if request.method == 'POST':
        try:
            th = int(request.form['threshold_hujan'])
            tg = int(request.form['threshold_gerimis'])
            interval = int(request.form['interval_baca'])
            alarm = 1 if request.form.get('alarm_aktif') else 0
        except (ValueError, KeyError):
            flash("Input tidak valid", "error")
            return render_template('admin/config.html', config=config)
        if not (0 <= th < tg <= 1023):
            flash("threshold_hujan harus lebih kecil dari threshold_gerimis (0–1023)", "error")
        else:
            with get_db() as conn:
                conn.execute(
                    "UPDATE configurations SET threshold_hujan=?, threshold_gerimis=?,"
                    " interval_baca=?, alarm_aktif=?",
                    (th, tg, interval, alarm)
                )
            socketio.emit('config_update', {
                'threshold_hujan': th, 'threshold_gerimis': tg,
                'interval_baca': interval, 'alarm_aktif': alarm
            })
            flash("Konfigurasi berhasil disimpan", "success")
            return redirect(url_for('admin_config'))
    return render_template('admin/config.html', config=config)


@app.route('/admin/data')
@login_required
def admin_data():
    page = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 20))
    status_filter = request.args.get('status', '')
    offset = (page - 1) * per_page
    with get_db() as conn:
        if status_filter:
            total = conn.execute(
                "SELECT COUNT(*) FROM sensor_readings WHERE status_cuaca=?",
                (status_filter,)
            ).fetchone()[0]
            rows = conn.execute(
                "SELECT * FROM sensor_readings WHERE status_cuaca=?"
                " ORDER BY id DESC LIMIT ? OFFSET ?",
                (status_filter, per_page, offset)
            ).fetchall()
        else:
            total = conn.execute(
                "SELECT COUNT(*) FROM sensor_readings"
            ).fetchone()[0]
            rows = conn.execute(
                "SELECT * FROM sensor_readings ORDER BY id DESC LIMIT ? OFFSET ?",
                (per_page, offset)
            ).fetchall()
    total_pages = max(1, (total + per_page - 1) // per_page)
    return render_template('admin/data.html',
                           rows=rows, page=page, per_page=per_page,
                           total=total, total_pages=total_pages,
                           status_filter=status_filter)


@app.route('/admin/data/delete', methods=['POST'])
@login_required
def admin_data_delete():
    try:
        days = int(request.form.get('days', 30))
    except ValueError:
        days = 30
    cutoff = (datetime.datetime.utcnow() - datetime.timedelta(days=days)).isoformat()
    with get_db() as conn:
        deleted = conn.execute(
            "DELETE FROM sensor_readings WHERE timestamp < ?", (cutoff,)
        ).rowcount
    flash(f"{deleted} record berhasil dihapus", "success")
    return redirect(url_for('admin_data'))


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == '__main__':
    init_db()
    port = int(os.getenv('SERVER_PORT', 5000))
    print(f"Server running on http://0.0.0.0:{port}")
    socketio.run(app, host='0.0.0.0', port=port, debug=False)
