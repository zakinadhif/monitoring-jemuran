"""API endpoint tests."""


def _post(client, sensor_val=800, status="CERAH", kondisi="Aman Menjemur"):
    return client.post(
        "/api/sensor-data",
        json={"sensor_val": sensor_val, "status": status, "kondisi": kondisi},
    )


# ---------------------------------------------------------------------------
# POST /api/sensor-data
# ---------------------------------------------------------------------------

def test_post_sensor_data_valid(client):
    r = _post(client, sensor_val=350, status="HUJAN", kondisi="Segera Angkat Pakaian")
    assert r.status_code == 200
    assert r.get_json()["status"] == "ok"


def test_post_sensor_data_persisted(client):
    _post(client, sensor_val=800, status="CERAH", kondisi="Aman Menjemur")
    r = client.get("/api/status")
    assert r.get_json()["raw_value"] == 800


# ---------------------------------------------------------------------------
# GET /api/status
# ---------------------------------------------------------------------------

def test_get_status_no_data(client):
    r = client.get("/api/status")
    assert r.status_code == 200
    assert r.get_json()["status"] == "CERAH"


def test_get_status_with_data(client):
    _post(client, sensor_val=800, status="CERAH", kondisi="Aman Menjemur")
    r = client.get("/api/status")
    assert r.get_json()["raw_value"] == 800


def test_get_status_returns_latest(client):
    _post(client, sensor_val=100, status="HUJAN", kondisi="Segera Angkat Pakaian")
    _post(client, sensor_val=900, status="CERAH", kondisi="Aman Menjemur")
    r = client.get("/api/status")
    assert r.get_json()["raw_value"] == 900


# ---------------------------------------------------------------------------
# GET /api/history
# ---------------------------------------------------------------------------

def test_get_history_returns_array(client):
    for i in range(5):
        _post(client, sensor_val=i * 100, status="CERAH", kondisi="Aman Menjemur")
    r = client.get("/api/history?limit=3")
    assert r.status_code == 200
    assert len(r.get_json()) == 3


def test_get_history_newest_first(client):
    for i in range(3):
        _post(client, sensor_val=i * 100, status="CERAH", kondisi="Aman Menjemur")
    rows = client.get("/api/history?limit=3").get_json()
    assert rows[0]["raw_value"] > rows[-1]["raw_value"]


def test_get_history_filter_by_status(client):
    _post(client, sensor_val=100, status="HUJAN", kondisi="Segera Angkat Pakaian")
    _post(client, sensor_val=800, status="CERAH", kondisi="Aman Menjemur")
    rows = client.get("/api/history?status=HUJAN").get_json()
    assert all(r["status"] == "HUJAN" for r in rows)
    assert len(rows) == 1


# ---------------------------------------------------------------------------
# GET /api/stats
# ---------------------------------------------------------------------------

def test_get_stats_breakdown(client):
    for _ in range(3):
        _post(client, sensor_val=800, status="CERAH", kondisi="Aman Menjemur")
    _post(client, sensor_val=100, status="HUJAN", kondisi="Segera Angkat Pakaian")
    r = client.get("/api/stats")
    assert r.status_code == 200
    data = r.get_json()
    assert data["by_status"]["CERAH"] == 3
    assert data["by_status"]["HUJAN"] == 1
    assert data["total"] == 4
