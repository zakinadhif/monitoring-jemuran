"""Serial bridge unit tests (no real hardware required)."""

from unittest.mock import MagicMock, patch

import requests as req_lib

from bridge.serial_bridge import parse_line, process_line, post_reading
from collections import deque


# ---------------------------------------------------------------------------
# parse_line
# ---------------------------------------------------------------------------

def test_parse_valid_json():
    result = parse_line('{"sensor_val":350,"status":"HUJAN","kondisi":"Segera Angkat Pakaian"}')
    assert result is not None
    assert result["sensor_val"] == 350
    assert result["status"] == "HUJAN"


def test_parse_valid_pipe():
    result = parse_line("CERAH|1023|Aman Menjemur")
    assert result is not None
    assert result["status"] == "CERAH"
    assert result["sensor_val"] == 1023


def test_parse_verbose_line_returns_none():
    assert parse_line("Nilai Sensor: 1023 | Status: CERAH") is None


def test_parse_malformed_returns_none():
    assert parse_line("not json at all") is None
    assert parse_line("") is None


# ---------------------------------------------------------------------------
# process_line  (spec-required testable wrapper)
# ---------------------------------------------------------------------------

def test_valid_json_posts_to_api():
    with patch("bridge.serial_bridge.requests.post") as mock_post:
        mock_post.return_value.status_code = 200
        process_line(
            '{"sensor_val":350,"status":"HUJAN","kondisi":"Segera Angkat Pakaian"}',
            "http://localhost:5000",
        )
        mock_post.assert_called_once()


def test_malformed_json_does_not_post():
    with patch("bridge.serial_bridge.requests.post") as mock_post:
        process_line("not json", "http://localhost:5000")
        mock_post.assert_not_called()


def test_verbose_line_does_not_post():
    with patch("bridge.serial_bridge.requests.post") as mock_post:
        process_line("Nilai Sensor: 800 | Status: CERAH", "http://localhost:5000")
        mock_post.assert_not_called()


# ---------------------------------------------------------------------------
# post_reading — buffer / retry logic
# ---------------------------------------------------------------------------

def test_post_reading_calls_api():
    buffer = deque()
    payload = {"sensor_val": 800, "status": "CERAH", "kondisi": "Aman Menjemur"}
    mock_resp = MagicMock()
    mock_resp.status_code = 200

    with patch("bridge.serial_bridge.requests.post", return_value=mock_resp) as mock_post:
        post_reading("http://localhost:5000", payload, buffer)
        mock_post.assert_called_once()
    assert len(buffer) == 0


def test_post_reading_buffers_on_failure():
    buffer = deque()
    payload = {"sensor_val": 100, "status": "HUJAN", "kondisi": "x"}

    with patch("bridge.serial_bridge.requests.post",
               side_effect=req_lib.ConnectionError("down")):
        post_reading("http://localhost:5000", payload, buffer)

    assert len(buffer) == 1


def test_post_reading_flushes_buffer_on_recovery():
    buffer = deque()
    payload1 = {"sensor_val": 100, "status": "HUJAN", "kondisi": "x"}
    payload2 = {"sensor_val": 800, "status": "CERAH", "kondisi": "y"}

    with patch("bridge.serial_bridge.requests.post",
               side_effect=req_lib.ConnectionError):
        post_reading("http://localhost:5000", payload1, buffer)

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    with patch("bridge.serial_bridge.requests.post", return_value=mock_resp):
        post_reading("http://localhost:5000", payload2, buffer)

    assert len(buffer) == 0
