from __future__ import annotations


def test_protected_route_rejects_missing_token(client):
    response = client.post("/api/search", json={"query": "leave policy"})
    assert response.status_code == 401


def test_protected_route_rejects_invalid_token(client):
    response = client.post(
        "/api/search",
        headers={"Authorization": "Bearer not-a-real-token"},
        json={"query": "leave policy"},
    )
    assert response.status_code == 401
