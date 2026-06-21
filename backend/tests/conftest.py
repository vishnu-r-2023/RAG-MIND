from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

TEST_TMP_ROOT = Path("C:/Users/vishn/.gemini/antigravity-ide/scratch/pytest_temp_root")
TEST_TMP_ROOT.mkdir(parents=True, exist_ok=True)
tempfile.tempdir = str(TEST_TMP_ROOT)
os.environ["TMP"] = str(TEST_TMP_ROOT)
os.environ["TEMP"] = str(TEST_TMP_ROOT)
os.environ["TMPDIR"] = str(TEST_TMP_ROOT)
os.environ.setdefault("DATABASE_URL", "sqlite:///./test_app.db")
os.environ.setdefault("SECRET_KEY", "test-secret")
os.environ.setdefault("LLM_PROVIDER", "mock")
os.environ.setdefault("ACCESS_TOKEN_EXPIRE_MINUTES", "60")
os.environ.setdefault("CHROMA_PERSIST_DIR", "./vector_db_test")
os.environ.setdefault("UPLOAD_DIR", "./storage/uploads_test")
os.environ.setdefault("EMBEDDING_MODEL_NAME", "sentence-transformers/all-MiniLM-L6-v2")
os.environ.setdefault("OLLAMA_MODEL", "llama3.1")
os.environ.setdefault("OPENAI_MODEL", "gpt-4o-mini")
os.environ.setdefault("NEMOTRON_MODEL", "nvidia/llama-3.3-nemotron-super-49b-v1")
os.environ.setdefault("MIN_CHUNK_TOKENS", "1")

from app.database.session import Base, SessionLocal, engine, init_db  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def clean_database() -> None:
    """Reset the test database before every test."""

    Base.metadata.drop_all(bind=engine)
    init_db()
    yield


@pytest.fixture()
def client() -> TestClient:
    """Create a test client."""

    return TestClient(app)


@pytest.fixture()
def db_session():
    """Create a database session for direct ORM tests."""

    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def auth_headers(client: TestClient) -> dict[str, str]:
    """Register and authenticate a default user."""

    client.post(
        "/api/auth/register",
        json={"username": "alice", "email": "alice@example.com", "password": "supersecret1"},
    )
    response = client.post(
        "/api/auth/login",
        json={"username_or_email": "alice", "password": "supersecret1"},
    )
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
