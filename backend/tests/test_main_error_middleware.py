from __future__ import annotations

from fastapi import FastAPI

from app.main import app


def test_request_middleware_returns_500_on_exception(client):
    async def boom():
        raise RuntimeError("boom")

    app.add_api_route("/boom", boom, methods=["GET"])
    response = client.get("/boom")
    assert response.status_code == 500
    assert response.json()["detail"] == "Internal server error"
