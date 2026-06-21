from __future__ import annotations

from app.schemas.shared import MessageResponse


def test_message_response_model():
    model = MessageResponse(detail="ok")
    assert model.detail == "ok"
