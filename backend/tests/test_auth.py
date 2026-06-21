from __future__ import annotations


def test_register_and_login(client):
    register = client.post(
        "/api/auth/register",
        json={"username": "bob", "email": "bob@example.com", "password": "securepass1"},
    )
    assert register.status_code == 201
    assert register.json()["username"] == "bob"

    login = client.post(
        "/api/auth/login",
        json={"username_or_email": "bob", "password": "securepass1"},
    )
    assert login.status_code == 200
    assert login.json()["token_type"] == "bearer"
    assert login.json()["access_token"]


def test_me_and_refresh(client, auth_headers):
    me = client.get("/api/auth/me", headers=auth_headers)
    assert me.status_code == 200
    assert me.json()["username"] == "alice"

    refreshed = client.post("/api/auth/refresh", headers=auth_headers)
    assert refreshed.status_code == 200
    assert refreshed.json()["token_type"] == "bearer"
    assert refreshed.json()["access_token"]
