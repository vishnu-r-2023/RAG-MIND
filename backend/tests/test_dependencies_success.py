from __future__ import annotations

from fastapi.security import HTTPAuthorizationCredentials

from app.api.dependencies import get_current_user
from app.models.user import User


def test_get_current_user_success(db_session, auth_headers):
    user = db_session.query(User).filter_by(username="alice").one()

    token = auth_headers["Authorization"].split(" ", 1)[1]
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
    current_user = get_current_user(credentials=credentials, db=db_session)

    assert current_user.email == user.email
