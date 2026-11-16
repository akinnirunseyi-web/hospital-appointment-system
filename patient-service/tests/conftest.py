
import pytest
import database


@pytest.fixture
def client(tmp_path, monkeypatch):
    test_db = tmp_path / "test_patients.db"

    monkeypatch.setattr(database, "DATABASE", test_db)

    from app import app

    database.init_db()
    app.config.update(TESTING=True)

    with app.test_client() as test_client:
        yield test_client
