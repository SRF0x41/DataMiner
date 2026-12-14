"""HTTP-level tests for /users: creating an account and logging in."""

import jwt
import pytest

from app.services.user_service import ALGORITHM, SECRET_KEY, password_hash


def create_user(client, username="sergio", password="hunter2"):
    return client.post("/users", json={"username": username, "password": password})


# ===== POST /users =====


def test_create_user_returns_201(client):
    res = create_user(client)

    assert res.status_code == 201
    body = res.json()
    assert isinstance(body["id"], int)
    assert body["username"] == "sergio"


def test_password_is_stored_hashed(client):
    body = create_user(client, password="hunter2").json()

    assert body["hashed_password"] != "hunter2"
    assert password_hash.verify("hunter2", body["hashed_password"])


def test_create_user_missing_password_returns_422(client):
    assert client.post("/users", json={"username": "sergio"}).status_code == 422


@pytest.mark.xfail(
    strict=True,
    reason="the unique constraint on username raises IntegrityError, which is "
    "not caught, so the client gets a 500 instead of a 409",
)
def test_create_duplicate_username_returns_409(client):
    create_user(client)
    assert create_user(client).status_code == 409


# ===== POST /users/token =====


def test_login_returns_a_token_for_the_user(client):
    create_user(client, username="sergio", password="hunter2")

    res = client.post(
        "/users/token", json={"username": "sergio", "password": "hunter2"}
    )

    assert res.status_code == 200
    body = res.json()
    assert body["token_type"] == "bearer"
    claims = jwt.decode(body["access_token"], SECRET_KEY, algorithms=[ALGORITHM])
    assert claims["sub"] == "sergio"
    assert "exp" in claims


@pytest.mark.parametrize(
    "username, password",
    [
        ("sergio", "wrong-password"),
        ("nobody", "hunter2"),
    ],
)
def test_login_with_bad_credentials_returns_401(client, username, password):
    create_user(client, username="sergio", password="hunter2")

    res = client.post("/users/token", json={"username": username, "password": password})

    assert res.status_code == 401
    assert res.json() == {"detail": "Incorrect username or password"}
    assert res.headers["www-authenticate"] == "Bearer"
