"""Shared pytest fixtures — uses flat app.py with a temp-file SQLite DB."""

import os
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


@pytest.fixture
def app():
    import app as application

    db_fd, db_path = tempfile.mkstemp(suffix=".db")
    application.DB_PATH = db_path
    application.app.config["TESTING"] = True
    application.app.config["SECRET_KEY"] = "test-secret"
    application.app.config["DB_PATH"] = db_path
    application.init_db()
    yield application.app
    # Windows may keep the file locked briefly; best-effort cleanup only.
    try:
        os.close(db_fd)
    except OSError:
        pass
    try:
        os.unlink(db_path)
    except OSError:
        pass


@pytest.fixture
def client(app):
    return app.test_client()
