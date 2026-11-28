import os
import tempfile

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["IP_ALLOWLIST_ENABLED"] = "false"
os.environ["RECOGNITION_PROVIDER"] = "mock"
os.environ["RECOGNITION_DELAY_MS"] = "0"
os.environ["CHAT_PROVIDER"] = "mock"
os.environ["CHAT_CHECKPOINT_PATH"] = os.path.join(
    tempfile.mkdtemp(prefix="cuotimiao-chat-"), "checkpoints.sqlite"
)
os.environ["APP_TIMEZONE"] = "Asia/Shanghai"
os.environ["DEEPSEEK_API_KEY"] = ""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models
from app.core.db import Base, get_db
from app.main import app
from app.seed import seed

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

Base.metadata.create_all(engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(autouse=True)
def reset_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with TestingSessionLocal() as db:
        seed(db)
    yield


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def db():
    with TestingSessionLocal() as session:
        yield session
