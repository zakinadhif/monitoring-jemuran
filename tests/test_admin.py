"""Admin route tests."""

import sqlite3


def _login(client, password="admin123"):
    return client.post(
        "/admin/login",
        data={"username": "admin", "password": password},
        follow_redirects=True,
    )


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

def test_admin_redirects_to_login(client):
    r = client.get("/admin")
    assert r.status_code == 302
    assert "/admin/login" in r.headers["Location"]


def test_admin_login_wrong_password(client):
    r = client.post(
        "/admin/login",
        data={"username": "admin", "password": "wrong"},
        follow_redirects=True,
    )
    assert r.status_code == 200
    assert "salah" in r.data.decode("utf-8").lower()


def test_admin_login_correct(client):
    r = _login(client)
    assert r.status_code == 200


def test_admin_logout_clears_session(client):
    _login(client)
    r = client.get("/admin/logout", follow_redirects=True)
    assert r.status_code == 200
    # After logout, /admin should redirect again
    r2 = client.get("/admin")
    assert r2.status_code == 302


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

def test_admin_config_requires_login(client):
    r = client.get("/admin/config")
    assert r.status_code == 302


def test_admin_config_page_loads(client):
    _login(client)
    r = client.get("/admin/config")
    assert r.status_code == 200


def test_admin_config_save(client):
    _login(client)
    r = client.post(
        "/admin/config",
        data={
            "threshold_hujan": "300",
            "threshold_gerimis": "650",
            "interval_baca": "3000",
            "alarm_aktif": "on",
        },
        follow_redirects=True,
    )
    assert r.status_code == 200
    # Verify the value was persisted to the configurations table
    db_path = client.application.config.get("DB_PATH", "monitoring.db")
    conn = sqlite3.connect(db_path)
    row = conn.execute("SELECT threshold_hujan FROM configurations").fetchone()
    conn.close()
    assert row[0] == 300


def test_admin_config_invalid_thresholds(client):
    _login(client)
    r = client.post(
        "/admin/config",
        data={
            "threshold_hujan": "700",
            "threshold_gerimis": "400",   # hujan > gerimis → invalid
            "interval_baca": "2000",
        },
        follow_redirects=True,
    )
    assert r.status_code == 200
    # Should stay on config page and show an error, not redirect to index


# ---------------------------------------------------------------------------
# Data management
# ---------------------------------------------------------------------------

def test_admin_data_requires_login(client):
    r = client.get("/admin/data")
    assert r.status_code == 302


def test_admin_data_page_loads(client):
    _login(client)
    r = client.get("/admin/data")
    assert r.status_code == 200


def test_admin_delete_data(client):
    # Seed a reading first
    client.post(
        "/api/sensor-data",
        json={"sensor_val": 800, "status": "CERAH", "kondisi": "Aman Menjemur"},
    )
    _login(client)
    r = client.post(
        "/admin/data/delete",
        data={"days": "0"},
        follow_redirects=True,
    )
    assert r.status_code == 200
