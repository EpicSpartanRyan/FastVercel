import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from dependencies.database import get_session
from main import app

test_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
SQLModel.metadata.create_all(test_engine)


def get_test_session():
    with Session(test_engine) as session:
        yield session


app.dependency_overrides[get_session] = get_test_session


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_root(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "FastVercel" in response.text
    assert "GSAP" in response.text
    assert "FastAPI" in response.text


def test_create_user(client):
    response = client.post(
        "/users/",
        json={"username": "ada", "email": "ada@example.com", "password": "secret"},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["username"] == "ada"
    assert body["email"] == "ada@example.com"
    assert "id" in body
    assert "password" not in body


def test_read_users(client):
    response = client.get("/users/")
    assert response.status_code == 200
    assert any(u["username"] == "ada" for u in response.json())


def test_read_user_not_found(client):
    response = client.get("/users/9999")
    assert response.status_code == 404


def test_update_user(client):
    created = client.post(
        "/users/",
        json={"username": "grace", "email": "grace@example.com", "password": "secret"},
    ).json()
    response = client.patch(
        f"/users/{created['id']}", json={"username": "gracehopper"}
    )
    assert response.status_code == 200
    assert response.json()["username"] == "gracehopper"


def test_delete_user(client):
    created = client.post(
        "/users/",
        json={"username": "alan", "email": "alan@example.com", "password": "secret"},
    ).json()
    response = client.delete(f"/users/{created['id']}")
    assert response.status_code == 204
    assert client.get(f"/users/{created['id']}").status_code == 404
