import os
import tempfile

import pytest

# A throwaway database and key, set before the app is imported
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["JWT_SECRET"] = "test-secret-that-is-at-least-32-characters"

from fastapi.testclient import TestClient  # noqa: E402

from app import scheduler  # noqa: E402
from app.checker import is_public_url  # noqa: E402
from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)
SITE = {"name": "My site", "url": "http://8.8.8.8"}


@pytest.fixture(autouse=True)
def empty_database():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)


def login(email="a@example.com"):
    res = client.post("/auth/register", json={"email": email, "password": "Secret123!"})
    return {"Authorization": "Bearer " + res.json()["token"]}


@pytest.mark.parametrize("url", ["http://127.0.0.1", "http://192.168.1.1", "http://10.0.0.5"])
def test_private_addresses_are_blocked(url):
    assert not is_public_url(url)


def test_duplicate_email_and_wrong_password():
    login()
    body = {"email": "a@example.com", "password": "Secret123!"}
    assert client.post("/auth/register", json=body).status_code == 409
    body["password"] = "WrongPass1!"
    assert client.post("/auth/login", json=body).status_code == 401


def test_token_is_required():
    assert client.get("/monitors").status_code in (401, 403)


def test_users_cannot_see_each_others_websites():
    owner, stranger = login(), login("b@example.com")
    site = client.post("/monitors", json=SITE, headers=owner).json()
    assert client.get(f"/monitors/{site['id']}/report", headers=stranger).status_code == 404
    assert client.get("/monitors", headers=stranger).json() == []


def test_incident_opens_after_two_failures_and_resolves(monkeypatch):
    result = {"is_up": False, "status_code": 500, "response_ms": 20, "error": None}
    monkeypatch.setattr(scheduler, "check_url", lambda url: dict(result))  # no real network
    user = login()
    site = client.post("/monitors", json=SITE, headers=user).json()
    check = f"/monitors/{site['id']}/check"

    client.post(check, headers=user)
    assert client.get("/incidents", headers=user).json() == []
    client.post(check, headers=user)
    assert client.get("/incidents", headers=user).json()[0]["resolved_at"] is None

    result.update(is_up=True, status_code=200)
    client.post(check, headers=user)
    assert client.get("/incidents", headers=user).json()[0]["resolved_at"] is not None
