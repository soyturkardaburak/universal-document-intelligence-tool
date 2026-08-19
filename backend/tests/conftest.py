from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def isolated_env(tmp_path, monkeypatch):
    monkeypatch.setenv("API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("CORS_ORIGINS", "http://testserver")
    from app.config import get_settings

    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def client(isolated_env):
    from fastapi.testclient import TestClient
    from app.main import create_app

    app = create_app()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def auth_headers():
    return {"X-API-Key": "test-key"}


@pytest.fixture
def sample_invoice() -> bytes:
    return (ROOT.parent / "examples" / "sample_invoice.txt").read_bytes()


@pytest.fixture
def sample_contract() -> bytes:
    return (ROOT.parent / "examples" / "sample_contract.txt").read_bytes()


@pytest.fixture
def sample_csv() -> bytes:
    return (ROOT.parent / "examples" / "sample_employees.csv").read_bytes()
